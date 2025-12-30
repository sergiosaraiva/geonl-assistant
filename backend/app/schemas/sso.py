"""
Pydantic schemas for SSO/SAML Enterprise Authentication.

Defines request/response models for SSO configuration, SAML callbacks,
and OIDC flows.
"""
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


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


class WorkspaceRole(str, Enum):
    """Default roles for JIT provisioned users."""
    OWNER = "owner"
    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"


# =============================================================================
# SAML Configuration
# =============================================================================


class SAMLConfigCreate(BaseModel):
    """Request schema for creating SAML SSO configuration."""

    provider: SSOProvider = Field(..., description="Identity provider type")
    display_name: str | None = Field(None, max_length=255, description="Display name for UI")

    # IdP (Identity Provider) configuration
    idp_entity_id: str = Field(..., min_length=1, description="IdP Entity ID (Issuer)")
    idp_sso_url: str = Field(..., min_length=1, description="IdP Single Sign-On URL")
    idp_slo_url: str | None = Field(None, description="IdP Single Logout URL (optional)")
    idp_certificate: str = Field(..., min_length=1, description="IdP X.509 certificate (PEM format)")

    # Name ID format
    name_id_format: str = Field(
        default="urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress",
        description="SAML Name ID format"
    )

    # Domain restrictions
    allowed_domains: list[str] | None = Field(None, description="Allowed email domains")

    # SSO settings
    sso_only: bool = Field(default=False, description="Require SSO (disable password login)")
    jit_provisioning: bool = Field(default=True, description="Enable Just-In-Time user provisioning")
    default_role: WorkspaceRole = Field(default=WorkspaceRole.VIEWER, description="Default role for new users")

    @field_validator("idp_certificate")
    @classmethod
    def validate_certificate(cls, v: str) -> str:
        """Validate that certificate is in PEM format."""
        v = v.strip()
        if not v.startswith("-----BEGIN CERTIFICATE-----"):
            raise ValueError("Certificate must be in PEM format (-----BEGIN CERTIFICATE-----)")
        if not v.endswith("-----END CERTIFICATE-----"):
            raise ValueError("Certificate must be in PEM format (-----END CERTIFICATE-----)")
        return v

    @field_validator("allowed_domains")
    @classmethod
    def validate_domains(cls, v: list[str] | None) -> list[str] | None:
        """Validate and normalize domain list."""
        if v is None:
            return None
        return [domain.lower().strip() for domain in v if domain.strip()]


class SAMLConfigUpdate(BaseModel):
    """Request schema for updating SAML SSO configuration."""

    display_name: str | None = Field(None, max_length=255)
    idp_entity_id: str | None = Field(None, min_length=1)
    idp_sso_url: str | None = Field(None, min_length=1)
    idp_slo_url: str | None = None
    idp_certificate: str | None = Field(None, min_length=1)
    name_id_format: str | None = None
    allowed_domains: list[str] | None = None
    sso_only: bool | None = None
    jit_provisioning: bool | None = None
    default_role: WorkspaceRole | None = None
    is_active: bool | None = None

    @field_validator("idp_certificate")
    @classmethod
    def validate_certificate(cls, v: str | None) -> str | None:
        """Validate that certificate is in PEM format."""
        if v is None:
            return None
        v = v.strip()
        if not v.startswith("-----BEGIN CERTIFICATE-----"):
            raise ValueError("Certificate must be in PEM format")
        if not v.endswith("-----END CERTIFICATE-----"):
            raise ValueError("Certificate must be in PEM format")
        return v


# =============================================================================
# OIDC Configuration
# =============================================================================


class OIDCConfigCreate(BaseModel):
    """Request schema for creating OIDC SSO configuration."""

    provider: SSOProvider = Field(..., description="Identity provider type")
    display_name: str | None = Field(None, max_length=255, description="Display name for UI")

    # OIDC configuration
    client_id: str = Field(..., min_length=1, description="OIDC Client ID")
    client_secret: str = Field(..., min_length=1, description="OIDC Client Secret")

    # Provider URLs (auto-discovered for known providers, required for custom)
    issuer_url: str | None = Field(None, description="OIDC Issuer URL (for discovery)")
    authorization_url: str | None = Field(None, description="Authorization endpoint")
    token_url: str | None = Field(None, description="Token endpoint")
    userinfo_url: str | None = Field(None, description="UserInfo endpoint")
    jwks_url: str | None = Field(None, description="JWKS endpoint")

    # Scopes
    scopes: list[str] = Field(
        default=["openid", "email", "profile"],
        description="OIDC scopes to request"
    )

    # Domain restrictions
    allowed_domains: list[str] | None = Field(None, description="Allowed email domains")

    # SSO settings
    sso_only: bool = Field(default=False, description="Require SSO (disable password login)")
    jit_provisioning: bool = Field(default=True, description="Enable Just-In-Time user provisioning")
    default_role: WorkspaceRole = Field(default=WorkspaceRole.VIEWER, description="Default role for new users")

    @field_validator("allowed_domains")
    @classmethod
    def validate_domains(cls, v: list[str] | None) -> list[str] | None:
        """Validate and normalize domain list."""
        if v is None:
            return None
        return [domain.lower().strip() for domain in v if domain.strip()]


class OIDCConfigUpdate(BaseModel):
    """Request schema for updating OIDC SSO configuration."""

    display_name: str | None = Field(None, max_length=255)
    client_id: str | None = Field(None, min_length=1)
    client_secret: str | None = Field(None, min_length=1)
    issuer_url: str | None = None
    authorization_url: str | None = None
    token_url: str | None = None
    userinfo_url: str | None = None
    jwks_url: str | None = None
    scopes: list[str] | None = None
    allowed_domains: list[str] | None = None
    sso_only: bool | None = None
    jit_provisioning: bool | None = None
    default_role: WorkspaceRole | None = None
    is_active: bool | None = None


# =============================================================================
# Generic SSO Configuration
# =============================================================================


class SSOConfigCreate(BaseModel):
    """Generic SSO configuration request (auto-detects protocol)."""

    provider: SSOProvider = Field(..., description="Identity provider type")
    protocol: SSOProtocol = Field(..., description="SSO protocol (saml or oidc)")
    display_name: str | None = Field(None, max_length=255)
    config: dict[str, Any] = Field(..., description="Provider-specific configuration")
    allowed_domains: list[str] | None = None
    sso_only: bool = False
    jit_provisioning: bool = True
    default_role: WorkspaceRole = WorkspaceRole.VIEWER


class SSOConfigResponse(BaseModel):
    """Response schema for SSO configuration."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    provider: str
    protocol: str
    display_name: str | None
    # Config without secrets
    config: dict[str, Any]
    allowed_domains: list[str] | None
    sso_only: bool
    jit_provisioning: bool
    default_role: str
    is_active: bool
    is_verified: bool
    created_at: datetime
    updated_at: datetime
    last_login_at: datetime | None
    login_count: int


class SSOConfigListResponse(BaseModel):
    """Response schema for list of SSO configurations."""

    configs: list[SSOConfigResponse]
    total: int


# =============================================================================
# SAML SP Metadata
# =============================================================================


class SAMLMetadataResponse(BaseModel):
    """Response schema for SAML Service Provider metadata."""

    entity_id: str = Field(..., description="SP Entity ID")
    acs_url: str = Field(..., description="Assertion Consumer Service URL")
    slo_url: str | None = Field(None, description="Single Logout URL")
    name_id_format: str = Field(..., description="Name ID format")
    certificate: str | None = Field(None, description="SP signing certificate (if configured)")
    metadata_xml: str = Field(..., description="Full SAML metadata XML")


# =============================================================================
# SAML Authentication Flow
# =============================================================================


class SAMLInitiateRequest(BaseModel):
    """Request to initiate SAML SSO flow."""

    workspace_id: UUID = Field(..., description="Workspace ID")
    return_url: str | None = Field(None, description="URL to redirect after login")


class SAMLInitiateResponse(BaseModel):
    """Response with SAML redirect URL."""

    redirect_url: str = Field(..., description="IdP SSO URL with SAML request")
    request_id: str = Field(..., description="SAML AuthnRequest ID for validation")


class SAMLACSRequest(BaseModel):
    """SAML Assertion Consumer Service callback request."""

    # These come as form data from IdP POST binding
    SAMLResponse: str = Field(..., description="Base64-encoded SAML Response")
    RelayState: str | None = Field(None, description="RelayState from initial request")


class SAMLCallbackResponse(BaseModel):
    """Response from SAML callback processing."""

    success: bool
    access_token: str | None = None
    token_type: str = "bearer"
    expires_in: int | None = None
    user_id: UUID | None = None
    email: str | None = None
    is_new_user: bool = False
    redirect_url: str | None = None
    error: str | None = None


# =============================================================================
# OIDC Authentication Flow
# =============================================================================


class OIDCInitiateRequest(BaseModel):
    """Request to initiate OIDC SSO flow."""

    workspace_id: UUID = Field(..., description="Workspace ID")
    return_url: str | None = Field(None, description="URL to redirect after login")


class OIDCInitiateResponse(BaseModel):
    """Response with OIDC authorization URL."""

    redirect_url: str = Field(..., description="Authorization URL")
    state: str = Field(..., description="CSRF state token")
    nonce: str = Field(..., description="Nonce for ID token validation")


class OIDCCallbackRequest(BaseModel):
    """OIDC callback request (query parameters)."""

    code: str = Field(..., description="Authorization code")
    state: str = Field(..., description="CSRF state token")


class OIDCCallbackResponse(BaseModel):
    """Response from OIDC callback processing."""

    success: bool
    access_token: str | None = None
    token_type: str = "bearer"
    expires_in: int | None = None
    user_id: UUID | None = None
    email: str | None = None
    is_new_user: bool = False
    redirect_url: str | None = None
    error: str | None = None


# =============================================================================
# SSO User Identity
# =============================================================================


class SSOUserIdentity(BaseModel):
    """User identity extracted from SSO response."""

    provider: SSOProvider
    idp_user_id: str = Field(..., description="User ID from IdP")
    email: str = Field(..., description="User email")
    username: str | None = Field(None, description="Username (if provided)")
    first_name: str | None = None
    last_name: str | None = None
    display_name: str | None = None
    groups: list[str] | None = Field(None, description="Group memberships from IdP")
    raw_attributes: dict[str, Any] = Field(default_factory=dict, description="Raw attributes from IdP")


# =============================================================================
# SSO Login Attempt
# =============================================================================


class SSOLoginAttemptResponse(BaseModel):
    """Response schema for SSO login attempt audit log."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sso_config_id: UUID
    user_id: UUID | None
    status: str
    error_message: str | None
    ip_address: str | None
    idp_user_id: str | None
    email: str | None
    created_at: datetime


class SSOLoginAttemptListResponse(BaseModel):
    """Response schema for list of SSO login attempts."""

    attempts: list[SSOLoginAttemptResponse]
    total: int
    page: int
    page_size: int


# =============================================================================
# Workspace SSO Status
# =============================================================================


class WorkspaceSSOStatus(BaseModel):
    """SSO status for a workspace."""

    has_sso: bool = Field(..., description="Whether SSO is configured")
    sso_only: bool = Field(..., description="Whether SSO is required (password login disabled)")
    providers: list[str] = Field(default_factory=list, description="Configured providers")
    saml_configs: list[SSOConfigResponse] = Field(default_factory=list)
    oidc_configs: list[SSOConfigResponse] = Field(default_factory=list)


# =============================================================================
# Provider-Specific Schemas
# =============================================================================


class OktaConfig(BaseModel):
    """Okta-specific configuration."""

    domain: str = Field(..., description="Okta domain (e.g., dev-12345.okta.com)")
    client_id: str = Field(..., description="Okta OAuth client ID")
    client_secret: str = Field(..., description="Okta OAuth client secret")
    # For SAML
    idp_metadata_url: str | None = Field(None, description="Okta IdP metadata URL")


class AzureADConfig(BaseModel):
    """Azure AD (Microsoft Entra ID) specific configuration."""

    tenant_id: str = Field(..., description="Azure AD tenant ID")
    client_id: str = Field(..., description="Azure AD application client ID")
    client_secret: str = Field(..., description="Azure AD client secret")
    # Optional custom authority for B2C or sovereign clouds
    authority: str | None = Field(None, description="Custom authority URL")


class GoogleWorkspaceConfig(BaseModel):
    """Google Workspace specific configuration."""

    client_id: str = Field(..., description="Google OAuth client ID")
    client_secret: str = Field(..., description="Google OAuth client secret")
    # Optional HD (hosted domain) restriction
    hd: str | None = Field(None, description="Hosted domain restriction")


# =============================================================================
# Error Responses
# =============================================================================


class SSOErrorResponse(BaseModel):
    """Error response for SSO operations."""

    success: bool = False
    error: str
    error_code: str | None = None
    details: dict[str, Any] | None = None
