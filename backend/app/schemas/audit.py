"""
Pydantic schemas for Audit Logging + Compliance API.

Defines request/response models for audit log queries, exports,
and compliance reporting.
"""
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

# =============================================================================
# Enums (mirror model enums for API)
# =============================================================================


class AuditAction(str, Enum):
    """Audit action types for categorizing events."""

    # Authentication events
    LOGIN = "auth.login"
    LOGIN_FAILED = "auth.login_failed"
    LOGOUT = "auth.logout"
    REGISTER = "auth.register"
    PASSWORD_CHANGE = "auth.password_change"
    PASSWORD_RESET = "auth.password_reset"
    SSO_LOGIN = "auth.sso_login"
    SSO_LOGIN_FAILED = "auth.sso_login_failed"
    TOKEN_REFRESH = "auth.token_refresh"

    # Query events
    QUERY_EXECUTE = "query.execute"
    QUERY_FAILED = "query.failed"

    # Layer events
    LAYER_CREATE = "layer.create"
    LAYER_UPDATE = "layer.update"
    LAYER_DELETE = "layer.delete"
    LAYER_UPLOAD = "layer.upload"

    # Export events
    EXPORT_CREATE = "export.create"
    EXPORT_DOWNLOAD = "export.download"

    # Workspace/Admin events
    WORKSPACE_CREATE = "workspace.create"
    WORKSPACE_UPDATE = "workspace.update"
    WORKSPACE_DELETE = "workspace.delete"
    MEMBER_INVITE = "workspace.member_invite"
    MEMBER_REMOVE = "workspace.member_remove"
    ROLE_CHANGE = "workspace.role_change"

    # SSO Config events
    SSO_CONFIG_CREATE = "sso.config_create"
    SSO_CONFIG_UPDATE = "sso.config_update"
    SSO_CONFIG_DELETE = "sso.config_delete"

    # API Key events
    API_KEY_CREATE = "api.key_create"
    API_KEY_REVOKE = "api.key_revoke"
    API_KEY_USE = "api.key_use"

    # Report events
    REPORT_CREATE = "report.create"
    REPORT_DOWNLOAD = "report.download"
    REPORT_SHARE = "report.share"

    # Vision/Document events
    VISION_ANALYZE = "vision.analyze"
    DOCUMENT_PROCESS = "vision.document_process"

    # Workflow events
    WORKFLOW_CREATE = "workflow.create"
    WORKFLOW_EXECUTE = "workflow.execute"
    WORKFLOW_COMPLETE = "workflow.complete"
    WORKFLOW_FAILED = "workflow.failed"

    # Data access events (for GDPR)
    DATA_EXPORT = "data.export"
    DATA_DELETE = "data.delete"
    DATA_ACCESS = "data.access"


class AuditResourceType(str, Enum):
    """Resource types for audit events."""
    USER = "user"
    QUERY = "query"
    LAYER = "layer"
    EXPORT = "export"
    WORKSPACE = "workspace"
    MEMBER = "member"
    SSO_CONFIG = "sso_config"
    API_KEY = "api_key"
    REPORT = "report"
    WORKFLOW = "workflow"
    DOCUMENT = "document"
    SYSTEM = "system"


class AuditExportFormat(str, Enum):
    """Export formats for audit logs."""
    CSV = "csv"
    JSON = "json"


# =============================================================================
# Audit Log Schemas
# =============================================================================


class AuditLogBase(BaseModel):
    """Base schema for audit log entries."""
    action: str
    resource_type: str
    resource_id: UUID | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    success: bool = True
    error_message: str | None = None


class AuditLogCreate(AuditLogBase):
    """Schema for creating audit log entries (internal use)."""
    workspace_id: UUID | None = None
    user_id: UUID | None = None
    ip_address: str | None = None
    user_agent: str | None = None
    request_id: str | None = None
    data_subject_id: UUID | None = None


class AuditLogResponse(BaseModel):
    """Response schema for audit log entries."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID | None
    user_id: UUID | None
    action: str
    resource_type: str
    resource_id: UUID | None
    details: dict[str, Any]
    ip_address: str | None
    user_agent: str | None
    request_id: str | None
    timestamp: datetime
    success: bool
    error_message: str | None
    checksum: str
    sequence_number: int

    # Optional: Include user email if requested
    user_email: str | None = None


class AuditLogListResponse(BaseModel):
    """Response schema for list of audit logs."""
    logs: list[AuditLogResponse]
    total: int
    page: int
    page_size: int
    has_more: bool


# =============================================================================
# Query/Filter Schemas
# =============================================================================


class AuditLogFilter(BaseModel):
    """Filter parameters for querying audit logs."""
    workspace_id: UUID | None = None
    user_id: UUID | None = None
    action: str | None = Field(None, description="Filter by action (exact or prefix like 'auth.')")
    resource_type: str | None = None
    resource_id: UUID | None = None
    from_date: datetime | None = Field(None, description="Start of date range (inclusive)")
    to_date: datetime | None = Field(None, description="End of date range (inclusive)")
    ip_address: str | None = None
    success: bool | None = None
    data_subject_id: UUID | None = Field(None, description="GDPR: Filter by data subject")

    @field_validator("action")
    @classmethod
    def validate_action(cls, v: str | None) -> str | None:
        """Validate action filter - allow prefix matching."""
        if v is None:
            return None
        # Prevent SQL injection via action filter
        if not v.replace(".", "").replace("_", "").isalnum():
            raise ValueError("Action must contain only alphanumeric characters, dots, and underscores")
        return v.lower()


class AuditLogQuery(AuditLogFilter):
    """Query parameters with pagination."""
    page: int = Field(default=1, ge=1, description="Page number")
    page_size: int = Field(default=50, ge=1, le=1000, description="Items per page")
    sort_order: str = Field(default="desc", pattern="^(asc|desc)$", description="Sort by timestamp")
    include_user_email: bool = Field(default=False, description="Include user email in response")


# =============================================================================
# Export Schemas
# =============================================================================


class AuditExportRequest(BaseModel):
    """Request schema for audit log export."""
    format: AuditExportFormat = Field(default=AuditExportFormat.CSV)
    filters: AuditLogFilter = Field(default_factory=AuditLogFilter)
    data_subject_request: bool = Field(
        default=False,
        description="GDPR: Mark as data subject access request"
    )
    data_subject_id: UUID | None = Field(
        None,
        description="GDPR: Data subject ID for the request"
    )


class AuditExportResponse(BaseModel):
    """Response schema for audit export metadata."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    format: str
    filters: dict[str, Any]
    row_count: int
    file_size_bytes: int | None
    file_hash: str | None
    data_subject_request: bool
    created_at: datetime


class AuditExportListResponse(BaseModel):
    """Response schema for list of audit exports."""
    exports: list[AuditExportResponse]
    total: int


# =============================================================================
# Statistics Schemas
# =============================================================================


class AuditActionStats(BaseModel):
    """Statistics for a single action type."""
    action: str
    count: int
    success_count: int
    failure_count: int


class AuditTimeSeriesPoint(BaseModel):
    """Single point in time series data."""
    timestamp: datetime
    count: int


class AuditStatsResponse(BaseModel):
    """Response schema for audit statistics."""
    workspace_id: UUID
    from_date: datetime
    to_date: datetime
    total_events: int
    success_count: int
    failure_count: int
    unique_users: int
    unique_ips: int

    # Breakdown by category
    actions_by_category: dict[str, int]
    top_actions: list[AuditActionStats]
    events_by_day: list[AuditTimeSeriesPoint]

    # Security metrics
    failed_logins: int
    unique_login_ips: int


class AuditUserActivity(BaseModel):
    """User activity summary."""
    user_id: UUID
    user_email: str | None
    event_count: int
    last_activity: datetime
    actions: dict[str, int]


class AuditUserActivityResponse(BaseModel):
    """Response schema for user activity report."""
    workspace_id: UUID
    from_date: datetime
    to_date: datetime
    users: list[AuditUserActivity]


# =============================================================================
# Retention Policy Schemas
# =============================================================================


class RetentionPolicyBase(BaseModel):
    """Base schema for retention policy."""
    default_retention_days: int = Field(default=365, ge=30, le=2555)  # 30 days to 7 years
    auth_retention_days: int = Field(default=365, ge=30, le=2555)
    query_retention_days: int = Field(default=90, ge=30, le=2555)
    export_retention_days: int = Field(default=365, ge=30, le=2555)
    soc2_compliance: bool = False
    gdpr_compliance: bool = False
    hipaa_compliance: bool = False


class RetentionPolicyCreate(RetentionPolicyBase):
    """Schema for creating retention policy."""
    pass


class RetentionPolicyUpdate(BaseModel):
    """Schema for updating retention policy."""
    default_retention_days: int | None = Field(None, ge=30, le=2555)
    auth_retention_days: int | None = Field(None, ge=30, le=2555)
    query_retention_days: int | None = Field(None, ge=30, le=2555)
    export_retention_days: int | None = Field(None, ge=30, le=2555)
    soc2_compliance: bool | None = None
    gdpr_compliance: bool | None = None
    hipaa_compliance: bool | None = None


class RetentionPolicyResponse(RetentionPolicyBase):
    """Response schema for retention policy."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    created_at: datetime
    updated_at: datetime


# =============================================================================
# Integrity Verification Schemas
# =============================================================================


class IntegrityCheckRequest(BaseModel):
    """Request to verify audit log integrity."""
    workspace_id: UUID
    from_sequence: int | None = Field(None, ge=1, description="Start sequence number")
    to_sequence: int | None = Field(None, ge=1, description="End sequence number")
    sample_size: int | None = Field(None, ge=10, le=10000, description="Random sample size")


class IntegrityCheckResult(BaseModel):
    """Result of a single integrity check."""
    log_id: UUID
    sequence_number: int
    expected_checksum: str
    actual_checksum: str
    is_valid: bool


class IntegrityCheckResponse(BaseModel):
    """Response schema for integrity verification."""
    workspace_id: UUID
    checked_count: int
    valid_count: int
    invalid_count: int
    is_chain_valid: bool
    invalid_entries: list[IntegrityCheckResult]
    verified_at: datetime


# =============================================================================
# GDPR Data Subject Request Schemas
# =============================================================================


class GDPRDataExportRequest(BaseModel):
    """Request for GDPR data subject access request."""
    data_subject_id: UUID = Field(..., description="User ID of data subject")
    include_audit_logs: bool = Field(default=True, description="Include audit logs in export")
    include_queries: bool = Field(default=True, description="Include query history")
    include_exports: bool = Field(default=True, description="Include export history")


class GDPRDataExportResponse(BaseModel):
    """Response for GDPR data export."""
    request_id: UUID
    data_subject_id: UUID
    export_url: str | None = Field(None, description="URL to download export (expires)")
    expires_at: datetime | None
    status: str = Field(default="processing", description="pending, processing, ready, expired")
    created_at: datetime


class GDPRDataDeletionRequest(BaseModel):
    """Request for GDPR right to be forgotten."""
    data_subject_id: UUID = Field(..., description="User ID of data subject")
    anonymize_audit_logs: bool = Field(
        default=True,
        description="Anonymize (not delete) audit logs for compliance"
    )
    delete_queries: bool = Field(default=True)
    delete_exports: bool = Field(default=True)


class GDPRDataDeletionResponse(BaseModel):
    """Response for GDPR deletion request."""
    request_id: UUID
    data_subject_id: UUID
    audit_logs_anonymized: int
    queries_deleted: int
    exports_deleted: int
    completed_at: datetime
