"""
Database models for Audit Logging + Compliance (Feature #12).

Comprehensive audit trail for SOC 2, GDPR, and HIPAA compliance.
Supports tamper-evident logging with checksums and configurable retention.
"""
import hashlib
import uuid
from datetime import UTC, datetime
from enum import Enum
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import INET, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.collaboration import Workspace
    from app.models.user import User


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


class AuditLog(Base):
    """
    Audit log entry for compliance tracking.

    Stores all significant user actions for SOC 2, GDPR, and HIPAA compliance.
    Includes tamper-evident checksums for integrity verification.

    Design decisions:
    - Append-only: No UPDATE/DELETE allowed at application level
    - Checksums: SHA-256 hash chain for tamper detection
    - Soft-delete sensitive data: Hash PII for GDPR right to be forgotten
    - Indexed: Optimized for workspace/user/time range queries
    """

    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    # Organizational context
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Action classification
    action: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )
    resource_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    resource_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
    )

    # Event details (JSONB for flexibility)
    details: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    # Request metadata
    ip_address: Mapped[str | None] = mapped_column(
        INET,
        nullable=True,
        index=True,
    )
    user_agent: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    request_id: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        index=True,
    )

    # Tamper-evident checksum (SHA-256 of previous record + current data)
    checksum: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )
    previous_checksum: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )
    sequence_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )

    # Timestamps
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
        index=True,
    )

    # Success/failure tracking
    success: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # GDPR: Flag for data subject requests
    data_subject_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
    )

    # Retention
    retention_days: Mapped[int] = mapped_column(
        Integer,
        default=365,  # 1 year default retention
        nullable=False,
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )

    # Relationships
    workspace: Mapped["Workspace | None"] = relationship(
        "Workspace",
        foreign_keys=[workspace_id],
    )
    user: Mapped["User | None"] = relationship(
        "User",
        foreign_keys=[user_id],
    )

    __table_args__ = (
        # Primary query patterns
        Index("idx_audit_workspace_time", "workspace_id", "timestamp", postgresql_ops={"timestamp": "DESC"}),
        Index("idx_audit_user_time", "user_id", "timestamp", postgresql_ops={"timestamp": "DESC"}),
        Index("idx_audit_action_time", "action", "timestamp", postgresql_ops={"timestamp": "DESC"}),

        # Compliance queries
        Index("idx_audit_data_subject", "data_subject_id", "timestamp"),
        Index("idx_audit_resource", "resource_type", "resource_id"),

        # Retention cleanup
        Index("idx_audit_expires", "expires_at", postgresql_where="expires_at IS NOT NULL"),

        # Integrity verification
        Index("idx_audit_sequence", "workspace_id", "sequence_number"),
        Index("idx_audit_checksum", "checksum", unique=True),
    )

    def calculate_checksum(self, previous_checksum: str | None = None) -> str:
        """
        Calculate tamper-evident checksum for this audit entry.

        Uses SHA-256 hash of key fields + previous checksum to create
        a hash chain for integrity verification.
        """
        data = (
            f"{self.id}"
            f"{self.workspace_id or ''}"
            f"{self.user_id or ''}"
            f"{self.action}"
            f"{self.resource_type}"
            f"{self.resource_id or ''}"
            f"{self.timestamp.isoformat()}"
            f"{self.sequence_number}"
            f"{previous_checksum or ''}"
        )
        return hashlib.sha256(data.encode()).hexdigest()

    def verify_checksum(self) -> bool:
        """Verify this entry's checksum is valid."""
        expected = self.calculate_checksum(self.previous_checksum)
        return self.checksum == expected


class AuditRetentionPolicy(Base):
    """
    Retention policy configuration per workspace.

    Allows workspaces to configure custom retention periods
    based on compliance requirements (SOC 2, GDPR, HIPAA).
    """

    __tablename__ = "audit_retention_policies"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    # Retention configuration (in days)
    default_retention_days: Mapped[int] = mapped_column(
        Integer,
        default=365,
        insert_default=365,  # 1 year
        nullable=False,
    )
    auth_retention_days: Mapped[int] = mapped_column(
        Integer,
        default=365,
        insert_default=365,  # 1 year for auth events
        nullable=False,
    )
    query_retention_days: Mapped[int] = mapped_column(
        Integer,
        default=90,
        insert_default=90,  # 90 days for query logs
        nullable=False,
    )
    export_retention_days: Mapped[int] = mapped_column(
        Integer,
        default=365,
        insert_default=365,  # 1 year for exports
        nullable=False,
    )

    # Compliance mode (extends retention for compliance frameworks)
    soc2_compliance: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        insert_default=False,
        nullable=False,
    )
    gdpr_compliance: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        insert_default=False,
        nullable=False,
    )
    hipaa_compliance: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        insert_default=False,
        nullable=False,
    )

    # Metadata
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    workspace: Mapped["Workspace"] = relationship(
        "Workspace",
        foreign_keys=[workspace_id],
    )

    def get_retention_days(self, action: str) -> int:
        """Get retention days for a specific action type."""
        # Compliance overrides - SOC 2 requires 7 years, HIPAA 6 years
        if self.hipaa_compliance:
            return max(self.default_retention_days, 365 * 6)  # 6 years
        if self.soc2_compliance:
            return max(self.default_retention_days, 365 * 7)  # 7 years

        # Action-specific retention
        if action.startswith("auth."):
            return self.auth_retention_days
        if action.startswith("query."):
            return self.query_retention_days
        if action.startswith("export."):
            return self.export_retention_days

        return self.default_retention_days


class AuditExport(Base):
    """
    Tracks audit log exports for compliance documentation.

    Required for SOC 2 audit evidence and GDPR data subject requests.
    """

    __tablename__ = "audit_exports"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    requested_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Export parameters
    format: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )
    filters: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    # Export result
    row_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    file_size_bytes: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
    file_hash: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    # GDPR: Was this for a data subject request?
    data_subject_request: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    data_subject_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    workspace: Mapped["Workspace"] = relationship(
        "Workspace",
        foreign_keys=[workspace_id],
    )
    requester: Mapped["User | None"] = relationship(
        "User",
        foreign_keys=[requested_by],
    )

    __table_args__ = (
        Index("idx_audit_export_workspace", "workspace_id", "created_at"),
        Index("idx_audit_export_dsr", "data_subject_request", "data_subject_id"),
    )
