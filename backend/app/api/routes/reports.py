"""
API routes for report generation and management.

Provides endpoints for:
- Creating and generating reports (async)
- Listing and retrieving reports
- Downloading report files
- Creating and managing share links
- Public report viewing
"""
import logging
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser
from app.core.database import get_db
from app.models.report import ReportFormat, ReportStatus
from app.schemas.report import (
    GenerateReportRequest,
    PublicReportResponse,
    ReportListResponse,
    ReportResponse,
    ReportSummary,
    ReportTemplateInfo,
    ReportType,
    REPORT_TEMPLATES,
    ShareLinkResponse,
    ShareReportRequest,
)
from app.services.reports import (
    ReportNotFoundError,
    ReportPermissionError,
    ReportQuotaError,
    get_report_service,
)
from app.services.reports.tasks import create_report_generation_task

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/reports")


# =============================================================================
# Static Routes (must be before /{report_id})
# =============================================================================


@router.get("/templates", response_model=list[ReportTemplateInfo])
async def list_templates() -> list[ReportTemplateInfo]:
    """
    List available report templates.

    Returns predefined templates for different report types.
    """
    return list(REPORT_TEMPLATES.values())


# =============================================================================
# Share Routes (must be before /{report_id})
# =============================================================================


@router.get("/share/{share_token}", response_model=PublicReportResponse)
async def get_public_report(
    share_token: str,
    db: AsyncSession = Depends(get_db),
) -> PublicReportResponse:
    """
    View a shared report (public access, no authentication required).

    This endpoint increments the view count each time it's accessed.
    """
    service = get_report_service()

    try:
        report = await service.get_public_report(db, share_token)
        await db.commit()  # Save view count increment

        return PublicReportResponse(
            id=report.id,
            title=report.title,
            report_type=report.report_type,
            format=report.format,
            created_at=report.created_at,
            content_html=report.generated_content
            if report.format == ReportFormat.HTML.value
            else None,
            download_available=report.file_path is not None,
        )

    except ReportNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found or link expired",
        ) from None


@router.get("/share/{share_token}/download")
async def download_public_report(
    share_token: str,
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    """
    Download a shared report (public access).

    Only available for reports with generated files.
    """
    service = get_report_service()

    try:
        report = await service.get_public_report(db, share_token)
        await db.commit()

        if not report.file_path:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Report file not found",
            )

        # Determine media type and extension
        # MIME type for PPTX files
        pptx_mime = (
            "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        )
        media_types = {
            ReportFormat.PDF.value: "application/pdf",
            ReportFormat.PPTX.value: pptx_mime,
            ReportFormat.HTML.value: "text/html",
        }
        media_type = media_types.get(report.format, "application/octet-stream")

        extensions = {
            ReportFormat.PDF.value: ".pdf",
            ReportFormat.PPTX.value: ".pptx",
            ReportFormat.HTML.value: ".html",
        }
        ext = extensions.get(report.format, "")

        return FileResponse(
            path=report.file_path,
            media_type=media_type,
            filename=f"{report.title}{ext}",
        )

    except ReportNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found or link expired",
        ) from None


# =============================================================================
# Authenticated Routes
# =============================================================================


@router.post("", response_model=ReportResponse, status_code=status.HTTP_202_ACCEPTED)
async def generate_report(
    request: GenerateReportRequest,
    background_tasks: BackgroundTasks,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> ReportResponse:
    """
    Create a new report (asynchronous generation).

    The report will be generated in the background. Use GET /reports/{id}
    to check status and retrieve the completed report.

    Report Types:
    - executive_summary: 1-2 page high-level summary (PDF)
    - detailed_analysis: 5-15 page comprehensive analysis (PDF)
    - presentation: PowerPoint deck (PPTX)
    - web_report: Interactive HTML report

    At least one of workflow_id, query_id, or geojson must be provided.
    """
    service = get_report_service()

    try:
        report = await service.create_report(db, current_user.id, request)
        await db.commit()

        # Start background generation
        task = create_report_generation_task(report.id, current_user.id)
        background_tasks.add_task(task)

        return ReportResponse.model_validate(report)

    except ReportQuotaError as e:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(e),
        ) from None
    except ReportPermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        ) from None


@router.get("", response_model=ReportListResponse)
async def list_reports(
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    report_type: ReportType | None = Query(None, description="Filter by report type"),
    status_filter: str | None = Query(None, alias="status", description="Filter by status"),
    search: str | None = Query(None, max_length=100, description="Search in title"),
    limit: int = Query(50, ge=1, le=100, description="Maximum results"),
    offset: int = Query(0, ge=0, description="Results to skip"),
) -> ReportListResponse:
    """
    List user's reports with optional filtering.

    Supports filtering by report type, status, and search by title.
    """
    service = get_report_service()

    # Parse status filter
    parsed_status = None
    if status_filter:
        try:
            from app.schemas.report import ReportStatus as SchemaStatus
            parsed_status = SchemaStatus(status_filter)
        except ValueError:
            pass  # Invalid status, ignore filter

    reports, total = await service.list_reports(
        db,
        current_user.id,
        report_type=report_type,
        status=parsed_status,
        search=search,
        limit=limit,
        offset=offset,
    )

    return ReportListResponse(
        reports=[ReportSummary.model_validate(r) for r in reports],
        total=total,
    )


@router.get("/{report_id}", response_model=ReportResponse)
async def get_report(
    report_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> ReportResponse:
    """
    Get a specific report.

    Returns full report details including status and download URL if completed.
    """
    service = get_report_service()

    try:
        report = await service.get_report(db, report_id, current_user.id)
        response = ReportResponse.model_validate(report)

        # Add URLs if completed
        if report.status == ReportStatus.COMPLETED.value and report.file_path:
            response.download_url = f"/api/v1/reports/{report_id}/download"

        if report.share_token:
            from app.core.config import settings
            frontend_url = getattr(settings, "frontend_url", "http://localhost:3000")
            response.share_url = f"{frontend_url}/reports/share/{report.share_token}"

        return response

    except ReportNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found",
        ) from None


@router.get("/{report_id}/download")
async def download_report(
    report_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    """
    Download the generated report file.

    Only available once the report status is 'completed'.
    """
    service = get_report_service()

    try:
        report = await service.get_report(db, report_id, current_user.id)

        if report.status != ReportStatus.COMPLETED.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Report is not ready for download (status: {report.status})",
            )

        if not report.file_path:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Report file not found",
            )

        # Determine media type
        pptx_mime = (
            "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        )
        media_types = {
            ReportFormat.PDF.value: "application/pdf",
            ReportFormat.PPTX.value: pptx_mime,
            ReportFormat.HTML.value: "text/html",
        }
        media_type = media_types.get(report.format, "application/octet-stream")

        # Determine file extension
        extensions = {
            ReportFormat.PDF.value: ".pdf",
            ReportFormat.PPTX.value: ".pptx",
            ReportFormat.HTML.value: ".html",
        }
        ext = extensions.get(report.format, "")

        return FileResponse(
            path=report.file_path,
            media_type=media_type,
            filename=f"{report.title}{ext}",
        )

    except ReportNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found",
        ) from None


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_report(
    report_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> None:
    """
    Delete a report.

    Also removes the generated file from storage.
    """
    service = get_report_service()

    try:
        await service.delete_report(db, report_id, current_user.id)
        await db.commit()
    except ReportNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found",
        ) from None


@router.post("/{report_id}/share", response_model=ShareLinkResponse)
async def share_report(
    report_id: UUID,
    request: ShareReportRequest,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> ShareLinkResponse:
    """
    Generate a share link for a report.

    Creates or reuses a unique share token. Optionally set an expiration date.
    """
    service = get_report_service()

    try:
        share_url, share_token, expires_at = await service.create_share_link(
            db, report_id, current_user.id, request
        )
        await db.commit()

        return ShareLinkResponse(
            share_url=share_url,
            share_token=share_token,
            expires_at=expires_at,
            is_public=request.is_public,
        )

    except ReportNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found",
        ) from None


@router.delete("/{report_id}/share", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_share_link(
    report_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> None:
    """
    Revoke a report's share link.

    After this, the share link will no longer be accessible.
    """
    service = get_report_service()

    try:
        await service.revoke_share_link(db, report_id, current_user.id)
        await db.commit()
    except ReportNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found",
        ) from None


@router.get("/{report_id}/html", response_class=HTMLResponse)
async def get_report_html(
    report_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> HTMLResponse:
    """
    Get report content as HTML (for web reports).

    Returns the generated HTML content directly for embedding or viewing.
    Only available for HTML format reports.
    """
    service = get_report_service()

    try:
        report = await service.get_report(db, report_id, current_user.id)

        if report.format != ReportFormat.HTML.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="HTML content only available for web reports",
            )

        if not report.generated_content:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Report content not yet generated",
            )

        return HTMLResponse(content=report.generated_content)

    except ReportNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found",
        ) from None
