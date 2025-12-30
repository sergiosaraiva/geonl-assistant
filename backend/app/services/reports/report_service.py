"""
ReportService - Main service for report generation and management.

Handles:
- Report CRUD operations
- Generation orchestration
- Sharing and public access
- Quota management
"""
import logging
import os
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.report import Report, ReportStatus, generate_share_token
from app.models.workflow import Workflow
from app.schemas.report import (
    GenerateReportRequest,
    ReportStatus as SchemaReportStatus,
    ReportType,
    ShareReportRequest,
)

logger = logging.getLogger(__name__)

# Storage configuration
REPORT_STORAGE_DIR = os.getenv("REPORT_STORAGE_DIR", "/tmp/geonl_reports")
MAX_REPORT_SIZE_MB = 50
MAX_REPORTS_PER_USER = 100


class ReportServiceError(Exception):
    """Base exception for ReportService errors."""

    pass


class ReportNotFoundError(ReportServiceError):
    """Raised when a report is not found."""

    pass


class ReportPermissionError(ReportServiceError):
    """Raised when user doesn't have permission."""

    pass


class ReportGenerationError(ReportServiceError):
    """Raised when report generation fails."""

    pass


class ReportQuotaError(ReportServiceError):
    """Raised when user exceeds report quota."""

    pass


class ReportService:
    """
    Service for managing reports.

    Provides methods for:
    - Creating, reading, updating, deleting reports
    - Managing report generation status
    - Creating and revoking share links
    - Quota enforcement
    """

    @staticmethod
    def _escape_like_pattern(pattern: str) -> str:
        """Escape special characters in LIKE patterns."""
        return pattern.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    async def create_report(
        self,
        db: AsyncSession,
        user_id: UUID,
        request: GenerateReportRequest,
    ) -> Report:
        """
        Create a new report record (pending generation).

        Args:
            db: Database session
            user_id: User creating the report
            request: Report generation request

        Returns:
            Created Report (status=pending)

        Raises:
            ReportQuotaError: If user exceeds quota
            ReportPermissionError: If workflow/query not owned by user
        """
        # Check quota
        count_query = select(func.count()).select_from(
            select(Report).where(Report.user_id == user_id).subquery()
        )
        count = (await db.execute(count_query)).scalar() or 0

        if count >= MAX_REPORTS_PER_USER:
            raise ReportQuotaError(
                f"Maximum {MAX_REPORTS_PER_USER} reports allowed. "
                "Please delete old reports to create new ones."
            )

        # Validate workflow ownership if provided
        if request.workflow_id:
            workflow = await db.get(Workflow, request.workflow_id)
            if not workflow or workflow.user_id != user_id:
                raise ReportPermissionError("Workflow not found or access denied")

        # Build sections based on report type
        sections = self._build_default_sections(request)

        report = Report(
            user_id=user_id,
            workflow_id=request.workflow_id,
            query_id=request.query_id,
            title=request.title,
            report_type=request.report_type.value,
            format=request.format.value,
            template=request.template,
            sections=sections,
            status=ReportStatus.PENDING.value,
        )

        db.add(report)
        await db.flush()

        logger.info(f"User {user_id} created report {report.id} ({report.title})")
        return report

    def _build_default_sections(self, request: GenerateReportRequest) -> dict:
        """Build default sections based on report type."""
        base_sections = {
            "metadata": {
                "generated_at": datetime.now(UTC).isoformat(),
                "report_type": request.report_type.value,
                "include_map": request.include_map,
                "include_data_table": request.include_data_table,
            },
            "query_context": request.query_context or {},
            "geojson": request.geojson,
            "natural_language_prompt": request.natural_language_prompt,
        }

        if request.custom_sections:
            base_sections["custom_sections"] = [
                s.model_dump() for s in request.custom_sections
            ]

        return base_sections

    async def get_report(
        self,
        db: AsyncSession,
        report_id: UUID,
        user_id: UUID,
    ) -> Report:
        """
        Get a report by ID.

        Args:
            db: Database session
            report_id: Report UUID
            user_id: User requesting the report

        Returns:
            Report

        Raises:
            ReportNotFoundError: If report not found or access denied
        """
        report = await db.get(Report, report_id)

        if not report or report.user_id != user_id:
            raise ReportNotFoundError("Report not found")

        return report

    async def list_reports(
        self,
        db: AsyncSession,
        user_id: UUID,
        report_type: ReportType | None = None,
        status: SchemaReportStatus | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Report], int]:
        """
        List user's reports with filtering.

        Args:
            db: Database session
            user_id: User ID
            report_type: Optional filter by type
            status: Optional filter by status
            search: Optional search in title
            limit: Maximum results
            offset: Number to skip

        Returns:
            Tuple of (reports list, total count)
        """
        query = select(Report).where(Report.user_id == user_id)

        if report_type:
            query = query.where(Report.report_type == report_type.value)

        if status:
            query = query.where(Report.status == status.value)

        if search:
            escaped_search = self._escape_like_pattern(search.lower())
            search_pattern = f"%{escaped_search}%"
            query = query.where(
                func.lower(Report.title).like(search_pattern, escape="\\")
            )

        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar() or 0

        # Apply pagination
        query = query.order_by(Report.created_at.desc()).offset(offset).limit(limit)

        result = await db.execute(query)
        reports = list(result.scalars().all())

        return reports, total

    async def delete_report(
        self,
        db: AsyncSession,
        report_id: UUID,
        user_id: UUID,
    ) -> None:
        """
        Delete a report and its file.

        Args:
            db: Database session
            report_id: Report to delete
            user_id: User making the deletion

        Raises:
            ReportNotFoundError: If report not found
        """
        report = await self.get_report(db, report_id, user_id)

        # Delete file if exists
        if report.file_path:
            try:
                Path(report.file_path).unlink(missing_ok=True)
            except Exception as e:
                logger.warning(f"Failed to delete report file: {e}")

        await db.delete(report)
        await db.flush()

        logger.info(f"User {user_id} deleted report {report_id}")

    async def update_status(
        self,
        db: AsyncSession,
        report_id: UUID,
        status: ReportStatus,
        generated_content: str | None = None,
        file_path: str | None = None,
        file_size_bytes: int | None = None,
        error_message: str | None = None,
    ) -> Report:
        """
        Update report status (called by generation tasks).

        Args:
            db: Database session
            report_id: Report to update
            status: New status
            generated_content: Generated HTML content
            file_path: Path to generated file
            file_size_bytes: Size of generated file
            error_message: Error message if failed

        Returns:
            Updated Report
        """
        report = await db.get(Report, report_id)

        if not report:
            raise ReportNotFoundError(f"Report {report_id} not found")

        report.status = status.value

        if generated_content is not None:
            report.generated_content = generated_content
        if file_path is not None:
            report.file_path = file_path
        if file_size_bytes is not None:
            report.file_size_bytes = file_size_bytes
        if error_message is not None:
            report.error_message = error_message

        if status in (ReportStatus.COMPLETED, ReportStatus.FAILED):
            report.completed_at = datetime.now(UTC)

        await db.flush()

        logger.info(f"Report {report_id} status updated to {status.value}")
        return report

    async def create_share_link(
        self,
        db: AsyncSession,
        report_id: UUID,
        user_id: UUID,
        request: ShareReportRequest,
    ) -> tuple[str, str, datetime | None]:
        """
        Generate a share link for a report.

        Args:
            db: Database session
            report_id: Report to share
            user_id: User creating the share link
            request: Share configuration

        Returns:
            Tuple of (share_url, share_token, expires_at)

        Raises:
            ReportNotFoundError: If report not found
        """
        report = await self.get_report(db, report_id, user_id)

        # Generate or reuse token
        if not report.share_token:
            report.share_token = generate_share_token()

        report.is_public = request.is_public

        if request.expires_in_days:
            report.expires_at = datetime.now(UTC) + timedelta(days=request.expires_in_days)
        else:
            report.expires_at = None

        await db.flush()

        # Build share URL
        frontend_url = getattr(settings, "frontend_url", "http://localhost:3000")
        share_url = f"{frontend_url}/reports/share/{report.share_token}"

        logger.info(f"User {user_id} created share link for report {report_id}")
        return share_url, report.share_token, report.expires_at

    async def get_public_report(
        self,
        db: AsyncSession,
        share_token: str,
    ) -> Report:
        """
        Get a report by share token (public access).

        Args:
            db: Database session
            share_token: Share token

        Returns:
            Report

        Raises:
            ReportNotFoundError: If not found or expired
        """
        query = select(Report).where(
            Report.share_token == share_token,
            Report.is_public == True,  # noqa: E712
        )

        result = await db.execute(query)
        report = result.scalar_one_or_none()

        if not report:
            raise ReportNotFoundError("Report not found or link expired")

        # Check expiration
        if report.expires_at and report.expires_at < datetime.now(UTC):
            raise ReportNotFoundError("Share link has expired")

        # Increment view count
        report.view_count += 1
        await db.flush()

        return report

    async def revoke_share_link(
        self,
        db: AsyncSession,
        report_id: UUID,
        user_id: UUID,
    ) -> None:
        """
        Revoke a report's share link.

        Args:
            db: Database session
            report_id: Report to unshare
            user_id: User revoking access
        """
        report = await self.get_report(db, report_id, user_id)

        report.share_token = None
        report.is_public = False
        report.expires_at = None

        await db.flush()

        logger.info(f"User {user_id} revoked share link for report {report_id}")

    async def get_user_report_count(
        self,
        db: AsyncSession,
        user_id: UUID,
    ) -> int:
        """
        Get the number of reports for a user.

        Args:
            db: Database session
            user_id: User ID

        Returns:
            Number of reports
        """
        count_query = select(func.count()).select_from(
            select(Report).where(Report.user_id == user_id).subquery()
        )
        return (await db.execute(count_query)).scalar() or 0


@lru_cache(maxsize=1)
def get_report_service() -> ReportService:
    """Get or create the ReportService singleton."""
    return ReportService()
