"""
Audit Logging + Compliance API endpoints.

Provides endpoints for:
- Querying audit logs with filters
- Exporting logs as CSV/JSON
- Audit statistics and dashboards
- Retention policy management
- Integrity verification
- GDPR data subject requests
"""
import logging
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser
from app.core.database import get_db
from app.core.tracing import get_correlation_id
from app.models.audit import AuditAction, AuditResourceType
from app.models.collaboration import WorkspaceMember, WorkspaceRole
from app.schemas.audit import (
    AuditExportFormat,
    AuditExportRequest,
    AuditExportResponse,
    AuditLogListResponse,
    AuditLogQuery,
    AuditLogResponse,
    AuditStatsResponse,
    AuditUserActivityResponse,
    GDPRDataDeletionRequest,
    GDPRDataDeletionResponse,
    GDPRDataExportRequest,
    GDPRDataExportResponse,
    IntegrityCheckRequest,
    IntegrityCheckResponse,
    RetentionPolicyCreate,
    RetentionPolicyResponse,
    RetentionPolicyUpdate,
)
from app.services.audit import get_audit_service, get_retention_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/audit", tags=["Audit"])

# Rate limiter for audit endpoints
limiter = Limiter(key_func=get_remote_address)


# =============================================================================
# Helper Functions
# =============================================================================


async def _require_workspace_admin(
    db: AsyncSession,
    user_id: UUID,
    workspace_id: UUID,
) -> WorkspaceMember:
    """Require user to be workspace owner or admin."""
    from sqlalchemy import and_, select

    result = await db.execute(
        select(WorkspaceMember).where(
            and_(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.user_id == user_id,
            )
        )
    )
    member = result.scalar_one_or_none()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of this workspace",
        )

    if member.role not in [WorkspaceRole.OWNER.value, WorkspaceRole.ADMIN.value]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin or owner role required to access audit logs",
        )

    return member


async def _log_audit_action(
    db: AsyncSession,
    request: Request,
    action: AuditAction,
    resource_type: AuditResourceType,
    current_user: CurrentUser,
    workspace_id: UUID | None = None,
    resource_id: UUID | None = None,
    details: dict | None = None,
    success: bool = True,
    error_message: str | None = None,
    data_subject_id: UUID | None = None,
) -> None:
    """Helper to log an audit action."""
    audit_service = get_audit_service()
    await audit_service.log(
        db,
        action=action,
        resource_type=resource_type,
        workspace_id=workspace_id,
        user_id=current_user.id,
        resource_id=resource_id,
        details=details or {},
        ip_address=get_remote_address(request),
        user_agent=request.headers.get("user-agent"),
        request_id=get_correlation_id(),
        success=success,
        error_message=error_message,
        data_subject_id=data_subject_id,
    )


# =============================================================================
# Audit Log Query Endpoints
# =============================================================================


@router.get("/logs", response_model=AuditLogListResponse)
@limiter.limit("60/minute")
async def query_audit_logs(
    request: Request,
    workspace_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    # Filter parameters
    user_id: UUID | None = Query(default=None),
    action: str | None = Query(default=None, description="Action filter (exact or prefix like 'auth.')"),
    resource_type: str | None = Query(default=None),
    resource_id: UUID | None = Query(default=None),
    from_date: datetime | None = Query(default=None),
    to_date: datetime | None = Query(default=None),
    ip_address: str | None = Query(default=None),
    success: bool | None = Query(default=None),
    # Pagination
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=1000),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    include_user_email: bool = Query(default=False),
) -> AuditLogListResponse:
    """
    Query audit logs for a workspace.

    Requires workspace admin or owner role.

    Supports filtering by:
    - User ID
    - Action (exact match or prefix, e.g., "auth." for all auth actions)
    - Resource type and ID
    - Date range
    - IP address
    - Success/failure status
    """
    await _require_workspace_admin(db, current_user.id, workspace_id)

    audit_service = get_audit_service()

    query = AuditLogQuery(
        workspace_id=workspace_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        from_date=from_date,
        to_date=to_date,
        ip_address=ip_address,
        success=success,
        page=page,
        page_size=page_size,
        sort_order=sort_order,
        include_user_email=include_user_email,
    )

    logs, total = await audit_service.query(db, query)

    # Convert to response format
    log_responses = []
    for log in logs:
        user_email = log.user.email if log.user and include_user_email else None
        response = AuditLogResponse(
            id=log.id,
            workspace_id=log.workspace_id,
            user_id=log.user_id,
            action=log.action,
            resource_type=log.resource_type,
            resource_id=log.resource_id,
            details=log.details,
            ip_address=log.ip_address,
            user_agent=log.user_agent,
            request_id=log.request_id,
            timestamp=log.timestamp,
            success=log.success,
            error_message=log.error_message,
            checksum=log.checksum,
            sequence_number=log.sequence_number,
            user_email=user_email,
        )
        log_responses.append(response)

    return AuditLogListResponse(
        logs=log_responses,
        total=total,
        page=page,
        page_size=page_size,
        has_more=(page * page_size) < total,
    )


@router.get("/logs/{log_id}", response_model=AuditLogResponse)
async def get_audit_log(
    log_id: UUID,
    workspace_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> AuditLogResponse:
    """Get a single audit log entry by ID."""
    await _require_workspace_admin(db, current_user.id, workspace_id)

    audit_service = get_audit_service()
    log = await audit_service.get_by_id(db, log_id)

    if not log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audit log not found",
        )

    if log.workspace_id != workspace_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Audit log belongs to different workspace",
        )

    return AuditLogResponse(
        id=log.id,
        workspace_id=log.workspace_id,
        user_id=log.user_id,
        action=log.action,
        resource_type=log.resource_type,
        resource_id=log.resource_id,
        details=log.details,
        ip_address=log.ip_address,
        user_agent=log.user_agent,
        request_id=log.request_id,
        timestamp=log.timestamp,
        success=log.success,
        error_message=log.error_message,
        checksum=log.checksum,
        sequence_number=log.sequence_number,
    )


# =============================================================================
# Export Endpoints
# =============================================================================


@router.post("/logs/export", response_class=StreamingResponse)
@limiter.limit("10/minute")
async def export_audit_logs(
    request: Request,
    workspace_id: UUID,
    export_request: AuditExportRequest,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """
    Export audit logs as CSV or JSON.

    Creates a downloadable file with audit logs matching the provided filters.
    Export is logged for compliance tracking.
    """
    await _require_workspace_admin(db, current_user.id, workspace_id)

    audit_service = get_audit_service()

    content, content_type, export_record = await audit_service.export_logs(
        db,
        workspace_id=workspace_id,
        user_id=current_user.id,
        request=export_request,
    )

    # Determine filename
    timestamp = export_record.created_at.strftime("%Y%m%d_%H%M%S")
    ext = "csv" if export_request.format == AuditExportFormat.CSV else "json"
    filename = f"audit_logs_{workspace_id}_{timestamp}.{ext}"

    return StreamingResponse(
        iter([content]),
        media_type=content_type,
        headers={
            "Content-Disposition": f"attachment; filename={filename}",
            "X-Export-Id": str(export_record.id),
            "X-Export-Hash": export_record.file_hash or "",
            "X-Row-Count": str(export_record.row_count),
        },
    )


@router.get("/exports", response_model=list[AuditExportResponse])
async def list_exports(
    workspace_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=50, ge=1, le=100),
) -> list[AuditExportResponse]:
    """List recent audit log exports for a workspace."""
    await _require_workspace_admin(db, current_user.id, workspace_id)

    from sqlalchemy import desc, select

    from app.models.audit import AuditExport

    result = await db.execute(
        select(AuditExport)
        .where(AuditExport.workspace_id == workspace_id)
        .order_by(desc(AuditExport.created_at))
        .limit(limit)
    )
    exports = result.scalars().all()

    return [AuditExportResponse.model_validate(e) for e in exports]


# =============================================================================
# Statistics Endpoints
# =============================================================================


@router.get("/stats", response_model=AuditStatsResponse)
@limiter.limit("30/minute")
async def get_audit_statistics(
    request: Request,
    workspace_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    from_date: datetime | None = Query(default=None),
    to_date: datetime | None = Query(default=None),
) -> AuditStatsResponse:
    """
    Get audit statistics for a workspace.

    Returns aggregated metrics including:
    - Total events, success/failure counts
    - Unique users and IPs
    - Actions by category
    - Top actions
    - Events over time
    - Security metrics (failed logins, etc.)
    """
    await _require_workspace_admin(db, current_user.id, workspace_id)

    audit_service = get_audit_service()
    return await audit_service.get_statistics(
        db,
        workspace_id=workspace_id,
        from_date=from_date,
        to_date=to_date,
    )


@router.get("/user-activity", response_model=AuditUserActivityResponse)
async def get_user_activity(
    workspace_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    from_date: datetime | None = Query(default=None),
    to_date: datetime | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> AuditUserActivityResponse:
    """Get user activity summary for a workspace."""
    await _require_workspace_admin(db, current_user.id, workspace_id)

    from datetime import UTC, timedelta

    if not from_date:
        from_date = datetime.now(UTC) - timedelta(days=30)
    if not to_date:
        to_date = datetime.now(UTC)

    audit_service = get_audit_service()
    users = await audit_service.get_user_activity(
        db,
        workspace_id=workspace_id,
        from_date=from_date,
        to_date=to_date,
        limit=limit,
    )

    return AuditUserActivityResponse(
        workspace_id=workspace_id,
        from_date=from_date,
        to_date=to_date,
        users=users,
    )


# =============================================================================
# Retention Policy Endpoints
# =============================================================================


@router.get("/retention", response_model=RetentionPolicyResponse | None)
async def get_retention_policy(
    workspace_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> RetentionPolicyResponse | None:
    """Get retention policy for a workspace."""
    await _require_workspace_admin(db, current_user.id, workspace_id)

    retention_service = get_retention_service()
    policy = await retention_service.get_retention_policy(db, workspace_id)

    if not policy:
        return None

    return RetentionPolicyResponse.model_validate(policy)


@router.post("/retention", response_model=RetentionPolicyResponse, status_code=status.HTTP_201_CREATED)
async def create_retention_policy(
    request: Request,
    workspace_id: UUID,
    policy: RetentionPolicyCreate,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> RetentionPolicyResponse:
    """Create retention policy for a workspace."""
    await _require_workspace_admin(db, current_user.id, workspace_id)

    retention_service = get_retention_service()

    try:
        created = await retention_service.create_retention_policy(db, workspace_id, policy)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e),
        ) from None

    # Log the action
    await _log_audit_action(
        db,
        request,
        AuditAction.WORKSPACE_UPDATE,
        AuditResourceType.WORKSPACE,
        current_user,
        workspace_id=workspace_id,
        resource_id=workspace_id,
        details={
            "action": "create_retention_policy",
            "retention_days": policy.default_retention_days,
            "soc2_compliance": policy.soc2_compliance,
            "gdpr_compliance": policy.gdpr_compliance,
            "hipaa_compliance": policy.hipaa_compliance,
        },
    )

    return RetentionPolicyResponse.model_validate(created)


@router.put("/retention", response_model=RetentionPolicyResponse)
async def update_retention_policy(
    request: Request,
    workspace_id: UUID,
    policy: RetentionPolicyUpdate,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> RetentionPolicyResponse:
    """Update retention policy for a workspace."""
    await _require_workspace_admin(db, current_user.id, workspace_id)

    retention_service = get_retention_service()

    try:
        updated = await retention_service.update_retention_policy(db, workspace_id, policy)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from None

    # Recalculate expiration for existing logs
    await retention_service.recalculate_expiration(db, workspace_id)

    # Log the action
    await _log_audit_action(
        db,
        request,
        AuditAction.WORKSPACE_UPDATE,
        AuditResourceType.WORKSPACE,
        current_user,
        workspace_id=workspace_id,
        resource_id=workspace_id,
        details={
            "action": "update_retention_policy",
            "changes": policy.model_dump(exclude_none=True),
        },
    )

    return RetentionPolicyResponse.model_validate(updated)


# =============================================================================
# Integrity Verification Endpoints
# =============================================================================


@router.post("/integrity/verify", response_model=IntegrityCheckResponse)
@limiter.limit("5/minute")
async def verify_integrity(
    request: Request,
    check_request: IntegrityCheckRequest,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> IntegrityCheckResponse:
    """
    Verify integrity of audit log chain.

    Checks that checksums form a valid chain and haven't been tampered with.
    This is used for compliance audits to prove log integrity.
    """
    await _require_workspace_admin(db, current_user.id, check_request.workspace_id)

    audit_service = get_audit_service()
    result = await audit_service.verify_integrity(
        db,
        workspace_id=check_request.workspace_id,
        from_sequence=check_request.from_sequence,
        to_sequence=check_request.to_sequence,
        sample_size=check_request.sample_size,
    )

    # Log the verification
    await _log_audit_action(
        db,
        request,
        AuditAction.DATA_ACCESS,
        AuditResourceType.SYSTEM,
        current_user,
        workspace_id=check_request.workspace_id,
        details={
            "action": "verify_integrity",
            "checked_count": result.checked_count,
            "valid_count": result.valid_count,
            "is_chain_valid": result.is_chain_valid,
        },
    )

    return result


# =============================================================================
# GDPR Endpoints
# =============================================================================


@router.post("/gdpr/export", response_model=GDPRDataExportResponse)
@limiter.limit("5/minute")
async def gdpr_data_export(
    request: Request,
    workspace_id: UUID,
    export_request: GDPRDataExportRequest,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> GDPRDataExportResponse:
    """
    Create GDPR data subject access request (DSAR).

    Exports all data associated with a data subject for GDPR Article 15 compliance.
    """
    await _require_workspace_admin(db, current_user.id, workspace_id)

    retention_service = get_retention_service()
    result = await retention_service.create_gdpr_export(
        db,
        request=export_request,
        workspace_id=workspace_id,
        requested_by=current_user.id,
    )

    # Log the action
    await _log_audit_action(
        db,
        request,
        AuditAction.DATA_EXPORT,
        AuditResourceType.USER,
        current_user,
        workspace_id=workspace_id,
        resource_id=export_request.data_subject_id,
        details={
            "action": "gdpr_data_export",
            "data_subject_id": str(export_request.data_subject_id),
        },
        data_subject_id=export_request.data_subject_id,
    )

    return result


@router.post("/gdpr/delete", response_model=GDPRDataDeletionResponse)
@limiter.limit("2/minute")
async def gdpr_data_deletion(
    request: Request,
    workspace_id: UUID,
    deletion_request: GDPRDataDeletionRequest,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> GDPRDataDeletionResponse:
    """
    Process GDPR right to be forgotten request.

    Anonymizes/deletes data subject's data per GDPR Article 17.
    Note: Audit logs are anonymized (not deleted) to maintain compliance audit trail.
    """
    await _require_workspace_admin(db, current_user.id, workspace_id)

    # Log the action BEFORE deletion (in case user data is affected)
    audit_service = get_audit_service()
    await audit_service.log(
        db,
        action=AuditAction.DATA_DELETE,
        resource_type=AuditResourceType.USER,
        workspace_id=workspace_id,
        user_id=current_user.id,
        resource_id=deletion_request.data_subject_id,
        details={
            "action": "gdpr_data_deletion",
            "data_subject_id": str(deletion_request.data_subject_id),
            "anonymize_audit_logs": deletion_request.anonymize_audit_logs,
            "delete_queries": deletion_request.delete_queries,
            "delete_exports": deletion_request.delete_exports,
        },
        ip_address=get_remote_address(request),
        user_agent=request.headers.get("user-agent"),
        request_id=get_correlation_id(),
        data_subject_id=deletion_request.data_subject_id,
    )

    retention_service = get_retention_service()
    result = await retention_service.anonymize_data_subject(
        db,
        data_subject_id=deletion_request.data_subject_id,
        workspace_id=workspace_id,
        anonymize_audit_logs=deletion_request.anonymize_audit_logs,
        delete_queries=deletion_request.delete_queries,
        delete_exports=deletion_request.delete_exports,
    )

    return result


# =============================================================================
# Cleanup Endpoints (Admin)
# =============================================================================


@router.post("/cleanup/expired")
@limiter.limit("1/minute")
async def cleanup_expired_logs(
    request: Request,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    dry_run: bool = Query(default=True, description="If true, only count without deleting"),
) -> dict:
    """
    Clean up expired audit logs.

    This endpoint is typically called by a scheduled job, but can be
    triggered manually by system admins.

    Note: This is a system-level operation. In production, it should
    be restricted to system administrators only.
    """
    # TODO: Add system admin check
    # For now, any authenticated user can trigger cleanup (dry_run by default)

    retention_service = get_retention_service()
    result = await retention_service.cleanup_expired_logs(db, dry_run=dry_run)

    # Also clean up expired exports
    if not dry_run:
        exports_deleted = await retention_service.cleanup_expired_exports(db)
        result["exports_deleted"] = exports_deleted

    return result
