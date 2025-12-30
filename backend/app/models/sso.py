"""
Database models for SSO/SAML Enterprise Authentication.

Supports multiple identity providers (Okta, Azure AD, Google Workspace)
via SAML 2.0 and OpenID Connect protocols.
"""
import uuid
from datetime import UTC, datetime
from enum import Enum
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.collaboration import Workspace
    from app.models.user import User


class SSOProvider(str, Enum):
    """Supported SSO identity providers."""
    OKTA = "okta"
    AZURE_AD = "azure_ad"
    GOOGLE = "google"
    CUSTOM_SAML = "custom_saml"
    CUSTOM_OIDC = "custom_oidc"


class SSOProtocol(str, Enum):
    """Supported SSO protocols."""
    SAML = "saml"
    OIDC = "oidc"


class SSOLoginStatus(str, Enum):
    """SSO login attempt status."""
    INITIATED = "initiated"
    SUCCESS = "success"
    FAILED_VALIDATION = "failed_validation"
    FAILED_USER_NOT_FOUND = "failed_user_not_found"
    FAILED_USER_INACTIVE = "failed_user_inactive"
    FAILED_DOMAIN_MISMATCH = "failed_domain_mismatch"
    FAILED_REPLAY_ATTACK = "failed_replay_attack"
    FAILED_EXPIRED = "failed_expired"


class WorkspaceRole(str, Enum):
    """Default roles for JIT provisioned users."""
    OWNER = "owner"
    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"


class SSOConfiguration(Base):
    """
    SSO configuration for a workspace.

    Stores identity provider configuration for SAML 2.0 and OIDC protocols.
    Each workspace can have one active SSO configuration per provider.
    """

    __tablename__ = "sso_configurations"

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
    provider: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    protocol: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )
    display_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    # Provider-specific configuration (non-sensitive)
    # SAML: idp_entity_id, idp_sso_url, idp_slo_url, idp_cert, sp_entity_id, name_id_format
    # OIDC: client_id, issuer_url, authorization_url, token_url, userinfo_url, scopes
    config: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )
    # Encrypted secrets (client_secret for OIDC)
    encrypted_secrets: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    # Domain restrictions
    allowed_domains: Mapped[list[str] | None] = mapped_column(
        ARRAY(String(255)),
        nullable=True,
    )
    # SSO-only mode (disables password login)
    sso_only: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    # JIT provisioning settings
    jit_provisioning: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    default_role: Mapped[str] = mapped_column(
        String(20),
        default=WorkspaceRole.VIEWER.value,
        nullable=False,
    )
    # Status
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    # Metadata
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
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
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    login_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    # Relationships
    workspace: Mapped["Workspace"] = relationship(
        "Workspace",
        foreign_keys=[workspace_id],
    )
    creator: Mapped["User"] = relationship(
        "User",
        foreign_keys=[created_by],
    )
    assertion_ids: Mapped[list["SAMLAssertionID"]] = relationship(
        "SAMLAssertionID",
        back_populates="sso_config",
        cascade="all, delete-orphan",
    )
    login_attempts: Mapped[list["SSOLoginAttempt"]] = relationship(
        "SSOLoginAttempt",
        back_populates="sso_config",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("idx_sso_config_workspace", "workspace_id"),
        Index("idx_sso_config_provider", "provider"),
        Index(
            "idx_sso_config_active",
            "is_active",
            postgresql_where="is_active = true",
        ),
        Index(
            "uq_sso_workspace_provider_active",
            "workspace_id",
            "provider",
            unique=True,
            postgresql_where="is_active = true",
        ),
    )

    def is_saml(self) -> bool:
        """Check if this is a SAML configuration."""
        return self.protocol == SSOProtocol.SAML.value

    def is_oidc(self) -> bool:
        """Check if this is an OIDC configuration."""
        return self.protocol == SSOProtocol.OIDC.value


class SAMLAssertionID(Base):
    """
    Tracks consumed SAML assertion IDs to prevent replay attacks.

    Each SAML assertion has a unique ID that should only be accepted once.
    This table stores consumed assertion IDs until they expire.
    """

    __tablename__ = "saml_assertion_ids"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    assertion_id: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
    )
    sso_config_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sso_configurations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # Relationships
    sso_config: Mapped["SSOConfiguration"] = relationship(
        "SSOConfiguration",
        back_populates="assertion_ids",
    )

    __table_args__ = (
        Index("idx_saml_assertion_id", "assertion_id"),
        Index("idx_saml_assertion_config", "sso_config_id"),
        Index("idx_saml_assertion_expires", "expires_at"),
        UniqueConstraint("assertion_id", "sso_config_id", name="uq_assertion_id_config"),
    )


class SSOLoginAttempt(Base):
    """
    Audit log for SSO login attempts.

    Tracks all SSO login attempts for security monitoring and compliance.
    """

    __tablename__ = "sso_login_attempts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    sso_config_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sso_configurations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    ip_address: Mapped[str | None] = mapped_column(
        String(45),  # IPv6 max length
        nullable=True,
    )
    user_agent: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    idp_user_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    sso_config: Mapped["SSOConfiguration"] = relationship(
        "SSOConfiguration",
        back_populates="login_attempts",
    )
    user: Mapped["User | None"] = relationship(
        "User",
        foreign_keys=[user_id],
    )

    __table_args__ = (
        Index("idx_sso_login_config", "sso_config_id"),
        Index("idx_sso_login_user", "user_id"),
        Index("idx_sso_login_created", "created_at"),
        Index("idx_sso_login_ip", "ip_address"),
        Index("idx_sso_login_status", "status"),
    )


class SSOAuthState(Base):
    """
    Stores OAuth/SAML authentication state for the SSO flow.

    Replaces in-memory state storage for production reliability.
    State is stored when login is initiated and retrieved on callback.
    Expired states are automatically cleaned up.
    """

    __tablename__ = "sso_auth_states"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    state_key: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        unique=True,
        index=True,
    )
    sso_config_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sso_configurations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Encrypted state data (nonce, code_verifier, relay_state, etc.)
    state_data: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    # Relationship
    sso_config: Mapped["SSOConfiguration"] = relationship(
        "SSOConfiguration",
        foreign_keys=[sso_config_id],
    )

    __table_args__ = (
        Index("idx_sso_auth_state_key", "state_key"),
        Index("idx_sso_auth_state_expires", "expires_at"),
        Index("idx_sso_auth_state_config", "sso_config_id"),
    )
