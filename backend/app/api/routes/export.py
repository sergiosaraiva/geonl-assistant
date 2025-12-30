"""
Export API endpoint - Export query results to various formats.
"""
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.responses import Response
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import RateLimitedUser, require_scope, track_api_key_usage
from app.core.database import get_db
from app.core.tracing import get_correlation_id
from app.models.audit import AuditAction, AuditResourceType
from app.models.user import User
from app.schemas.export import (
    EXPORT_CONTENT_TYPES,
    EXPORT_EXTENSIONS,
    ExportFormat,
    ExportRequest,
)
from app.services.audit import get_audit_service
from app.services.gis.export import ExportError, get_export_service

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/export",
    responses={
        200: {
            "description": "Exported file",
            "content": {
                "application/geo+json": {},
                "text/csv": {},
                "application/zip": {},
                "application/vnd.google-earth.kml+xml": {},
            },
        },
        400: {"description": "Invalid request or export failed"},
        422: {"description": "Validation error"},
    },
)
async def export_data(
    http_request: Request,
    export_request: ExportRequest,
    background_tasks: BackgroundTasks,
    current_user: RateLimitedUser,  # Requires JWT or API key authentication with rate limiting
    scoped_user: User = Depends(require_scope("export")),  # Requires "export" scope for API keys
    db: AsyncSession = Depends(get_db),
) -> Response:
    """
    Export GeoJSON data to various formats.

    Supported formats:
    - **geojson**: GeoJSON format (default)
    - **csv**: CSV with properties and centroid coordinates
    - **shapefile**: ESRI Shapefile (zipped)
    - **kml**: Google Earth KML format

    The response is a file download with appropriate content-type.

    Args:
        request: Export request with GeoJSON and format

    Returns:
        File response with exported data
    """
    export_service = get_export_service()
    audit_service = get_audit_service()

    try:
        file_bytes, content_type, feature_count = export_service.export(
            geojson=export_request.geojson,
            export_format=export_request.format,
            filename=export_request.filename,
        )
    except ExportError as e:
        logger.warning(f"Export failed for user {current_user.id}: {e}")

        # Log failed export audit event
        await audit_service.log(
            db,
            action=AuditAction.EXPORT_CREATE,
            resource_type=AuditResourceType.EXPORT,
            user_id=current_user.id,
            details={
                "format": export_request.format.value,
                "filename": export_request.filename,
                "error": str(e),
            },
            ip_address=get_remote_address(http_request),
            user_agent=http_request.headers.get("user-agent"),
            request_id=get_correlation_id(),
            success=False,
            error_message=str(e),
            data_subject_id=current_user.id,
        )

        # Track failed export
        background_tasks.add_task(
            track_api_key_usage,
            db=db,
            user=current_user,
            endpoint="POST /api/v1/export",
            is_error=True,
        )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e

    # Build filename with extension
    extension = EXPORT_EXTENSIONS.get(export_request.format, "")
    full_filename = f"{export_request.filename}{extension}"

    logger.info(
        f"Export success: user={current_user.id}, format={export_request.format.value}, "
        f"features={feature_count}, size={len(file_bytes)} bytes"
    )

    # Log successful export audit event
    await audit_service.log(
        db,
        action=AuditAction.EXPORT_CREATE,
        resource_type=AuditResourceType.EXPORT,
        user_id=current_user.id,
        details={
            "format": export_request.format.value,
            "filename": export_request.filename,
            "feature_count": feature_count,
            "file_size_bytes": len(file_bytes),
        },
        ip_address=get_remote_address(http_request),
        user_agent=http_request.headers.get("user-agent"),
        request_id=get_correlation_id(),
        data_subject_id=current_user.id,
    )

    # Track successful export
    background_tasks.add_task(
        track_api_key_usage,
        db=db,
        user=current_user,
        endpoint="POST /api/v1/export",
        is_error=False,
    )

    return Response(
        content=file_bytes,
        media_type=content_type,
        headers={
            "Content-Disposition": f'attachment; filename="{full_filename}"',
            "X-Feature-Count": str(feature_count),
        },
    )


@router.get("/export/formats")
async def list_export_formats() -> dict:
    """
    List available export formats.

    Returns information about each supported format including
    content type and file extension.
    """
    formats = []
    for fmt in ExportFormat:
        formats.append(
            {
                "format": fmt.value,
                "content_type": EXPORT_CONTENT_TYPES[fmt],
                "extension": EXPORT_EXTENSIONS[fmt],
                "description": _get_format_description(fmt),
            }
        )
    return {"formats": formats}


def _get_format_description(fmt: ExportFormat) -> str:
    """Get human-readable description for format."""
    descriptions = {
        ExportFormat.GEOJSON: "GeoJSON - Standard format for web mapping",
        ExportFormat.CSV: "CSV - Tabular data with coordinates, opens in Excel",
        ExportFormat.SHAPEFILE: "Shapefile - Industry standard for GIS software (QGIS, ArcGIS)",
        ExportFormat.KML: "KML - Google Earth and Google Maps format",
    }
    return descriptions.get(fmt, "")
