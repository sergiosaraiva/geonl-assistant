"""
SSO/SAML Enterprise Authentication API endpoints.

Provides endpoints for:
- SSO configuration management
- SAML 2.0 authentication flow
- OIDC authentication flow
- Login audit logging
"""
import logging
import secrets
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Cookie, Depends, Form, HTTPException, Query, Request, Response, status
from fastapi.responses import HTMLResponse, RedirectResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser
from app.core.config import settings
from app.core.database import get_db
from app.core.security import create_access_token
from app.models.collaboration import WorkspaceMember, WorkspaceRole as WsRole
from app.models.sso import SSOConfiguration, SSOLoginStatus, SSOProtocol
from app.schemas.sso import (
    OIDCCallbackResponse,
    OIDCConfigCreate,
    OIDCConfigUpdate,
    OIDCInitiateRequest,
    OIDCInitiateResponse,
    SAMLCallbackResponse,
    SAMLConfigCreate,
    SAMLConfigUpdate,
    SAMLInitiateRequest,
    SAMLInitiateResponse,
    SAMLMetadataResponse,
    SSOConfigListResponse,
    SSOConfigResponse,
    SSOErrorResponse,
    SSOLoginAttemptListResponse,
    SSOLoginAttemptResponse,
    SSOProvider,
    WorkspaceSSOStatus,
)
from app.services.auth import get_auth_service
from app.services.sso import (
    get_jit_provisioning_service,
    get_oidc_service,
    get_saml_service,
    get_sso_config_service,
)
from app.services.sso.state_service import get_sso_state_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/sso", tags=["SSO"])

# Rate limiter for SSO endpoints
limiter = Limiter(key_func=get_remote_address)


def _validate_relay_state(relay_state: str | None, allowed_paths: list[str] | None = None) -> str | None:
    """
    Validate RelayState to prevent open redirect attacks.

    Args:
        relay_state: RelayState parameter from SAML callback
        allowed_paths: Optional list of allowed path prefixes

    Returns:
        Validated relay_state or None if invalid
    """
    if not relay_state:
        return None

    # Must be relative path or same-origin
    if relay_state.startswith("/") and not relay_state.startswith("//"):
        # Relative path - allowed
        if len(relay_state) > 2048:
            return None  # Too long
        return relay_state

    # Check against allowed origins if provided
    # For now, reject absolute URLs
    return None


# =============================================================================
# SSO Configuration Endpoints
# =============================================================================


@router.get("/status/{workspace_id}", response_model=WorkspaceSSOStatus)
async def get_workspace_sso_status(
    workspace_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> WorkspaceSSOStatus:
    """
    Get SSO status for a workspace.

    Returns whether SSO is configured, which providers are available,
    and whether SSO-only mode is enabled.

    No authentication required - this is used on the login page.
    """
    config_service = get_sso_config_service()
    configs = await config_service.get_workspace_configs(db, workspace_id, active_only=True)

    if not configs:
        return WorkspaceSSOStatus(
            has_sso=False,
            sso_only=False,
            providers=[],
        )

    # Check if any config has sso_only enabled
    sso_only = any(c.sso_only for c in configs)

    # Separate SAML and OIDC configs
    saml_configs = [
        SSOConfigResponse.model_validate(c)
        for c in configs
        if c.protocol == SSOProtocol.SAML.value
    ]
    oidc_configs = [
        SSOConfigResponse.model_validate(c)
        for c in configs
        if c.protocol == SSOProtocol.OIDC.value
    ]

    return WorkspaceSSOStatus(
        has_sso=True,
        sso_only=sso_only,
        providers=[c.provider for c in configs],
        saml_configs=saml_configs,
        oidc_configs=oidc_configs,
    )


@router.get("/configs/{workspace_id}", response_model=SSOConfigListResponse)
async def list_sso_configs(
    workspace_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    include_inactive: bool = Query(default=False),
) -> SSOConfigListResponse:
    """
    List all SSO configurations for a workspace.

    Requires workspace admin or owner role.
    """
    # Check permission
    await _require_workspace_admin(db, current_user.id, workspace_id)

    config_service = get_sso_config_service()
    configs = await config_service.get_workspace_configs(
        db, workspace_id, active_only=not include_inactive
    )

    return SSOConfigListResponse(
        configs=[SSOConfigResponse.model_validate(c) for c in configs],
        total=len(configs),
    )


@router.post("/configure/saml/{workspace_id}", response_model=SSOConfigResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
async def configure_saml_sso(
    request: Request,
    workspace_id: UUID,
    config: SAMLConfigCreate,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> SSOConfigResponse:
    """
    Configure SAML SSO for a workspace.

    Requires workspace owner or admin role.
    """
    await _require_workspace_admin(db, current_user.id, workspace_id)

    config_service = get_sso_config_service()

    # Check if provider already configured
    existing = await config_service.get_active_config_by_provider(
        db, workspace_id, config.provider.value
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"SSO already configured for provider {config.provider.value}",
        )

    sso_config = await config_service.create_saml_config(
        db, workspace_id, current_user.id, config
    )
    await db.commit()

    return SSOConfigResponse.model_validate(sso_config)


@router.post("/configure/oidc/{workspace_id}", response_model=SSOConfigResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
async def configure_oidc_sso(
    request: Request,
    workspace_id: UUID,
    config: OIDCConfigCreate,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> SSOConfigResponse:
    """
    Configure OIDC SSO for a workspace.

    Requires workspace owner or admin role.
    """
    await _require_workspace_admin(db, current_user.id, workspace_id)

    config_service = get_sso_config_service()

    # Check if provider already configured
    existing = await config_service.get_active_config_by_provider(
        db, workspace_id, config.provider.value
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"SSO already configured for provider {config.provider.value}",
        )

    sso_config = await config_service.create_oidc_config(
        db, workspace_id, current_user.id, config
    )
    await db.commit()

    return SSOConfigResponse.model_validate(sso_config)


@router.put("/configure/{config_id}/saml", response_model=SSOConfigResponse)
async def update_saml_config(
    config_id: UUID,
    update: SAMLConfigUpdate,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> SSOConfigResponse:
    """Update SAML SSO configuration."""
    config_service = get_sso_config_service()

    sso_config = await config_service.get_config(db, config_id)
    if not sso_config:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SSO config not found")

    await _require_workspace_admin(db, current_user.id, sso_config.workspace_id)

    updated = await config_service.update_saml_config(db, config_id, update)
    await db.commit()

    return SSOConfigResponse.model_validate(updated)


@router.put("/configure/{config_id}/oidc", response_model=SSOConfigResponse)
async def update_oidc_config(
    config_id: UUID,
    update: OIDCConfigUpdate,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> SSOConfigResponse:
    """Update OIDC SSO configuration."""
    config_service = get_sso_config_service()

    sso_config = await config_service.get_config(db, config_id)
    if not sso_config:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SSO config not found")

    await _require_workspace_admin(db, current_user.id, sso_config.workspace_id)

    updated = await config_service.update_oidc_config(db, config_id, update)
    await db.commit()

    return SSOConfigResponse.model_validate(updated)


@router.delete("/configure/{config_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_sso_config(
    config_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete SSO configuration."""
    config_service = get_sso_config_service()

    sso_config = await config_service.get_config(db, config_id)
    if not sso_config:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SSO config not found")

    await _require_workspace_admin(db, current_user.id, sso_config.workspace_id)

    await config_service.delete_config(db, config_id)
    await db.commit()


# =============================================================================
# SAML 2.0 Endpoints
# =============================================================================


@router.get("/saml/metadata/{workspace_id}", response_class=Response)
async def get_saml_metadata(
    workspace_id: UUID,
    provider: str = Query(..., description="SSO provider (okta, azure_ad, custom_saml)"),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """
    Get SAML Service Provider metadata XML.

    This metadata should be provided to the IdP administrator for
    configuring the SAML application.
    """
    config_service = get_sso_config_service()
    saml_service = get_saml_service()

    sso_config = await config_service.get_active_config_by_provider(db, workspace_id, provider)
    if not sso_config or sso_config.protocol != SSOProtocol.SAML.value:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"SAML SSO not configured for provider {provider}",
        )

    metadata = saml_service.generate_sp_metadata(sso_config)

    return Response(
        content=metadata.metadata_xml,
        media_type="application/xml",
        headers={
            "Content-Disposition": f"attachment; filename=saml-metadata-{workspace_id}.xml"
        },
    )


@router.post("/saml/initiate", response_model=SAMLInitiateResponse)
@limiter.limit("10/minute")
async def initiate_saml_login(
    request: Request,
    initiate_request: SAMLInitiateRequest,
    db: AsyncSession = Depends(get_db),
) -> SAMLInitiateResponse:
    """
    Initiate SAML SSO login flow.

    Returns redirect URL to IdP for authentication.
    """
    config_service = get_sso_config_service()
    saml_service = get_saml_service()

    # Get all active SAML configs for workspace
    configs = await config_service.get_workspace_configs(
        db, initiate_request.workspace_id, active_only=True
    )
    saml_configs = [c for c in configs if c.protocol == SSOProtocol.SAML.value]

    if not saml_configs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No SAML SSO configured for this workspace",
        )

    # Use first SAML config (in multi-IdP setup, frontend should specify provider)
    sso_config = saml_configs[0]

    # Create SAML AuthnRequest
    auth_request = saml_service.create_authn_request(
        sso_config,
        relay_state=initiate_request.return_url,
    )

    # Store state for callback validation (database-backed)
    state_service = get_sso_state_service()
    await state_service.store_state(
        db,
        state_key=auth_request.request_id,
        sso_config_id=sso_config.id,
        state_data={
            "workspace_id": str(initiate_request.workspace_id),
            "config_id": str(sso_config.id),
            "return_url": initiate_request.return_url,
        },
    )
    await db.commit()

    return SAMLInitiateResponse(
        redirect_url=auth_request.redirect_url,
        request_id=auth_request.request_id,
    )


@router.post("/saml/acs/{workspace_id}", response_model=SAMLCallbackResponse)
@limiter.limit("30/minute")
async def saml_assertion_consumer_service(
    request: Request,
    workspace_id: UUID,
    SAMLResponse: Annotated[str, Form()],
    RelayState: Annotated[str | None, Form()] = None,
    db: AsyncSession = Depends(get_db),
) -> SAMLCallbackResponse:
    """
    SAML Assertion Consumer Service (ACS) endpoint.

    Receives SAML Response from IdP via HTTP-POST binding.
    Validates assertion and creates/links user.
    """
    config_service = get_sso_config_service()
    saml_service = get_saml_service()
    provisioning_service = get_jit_provisioning_service()
    auth_service = get_auth_service()

    # Get SSO config for workspace
    configs = await config_service.get_workspace_configs(db, workspace_id, active_only=True)
    saml_configs = [c for c in configs if c.protocol == SSOProtocol.SAML.value]

    if not saml_configs:
        return SAMLCallbackResponse(
            success=False,
            error="SAML SSO not configured",
        )

    sso_config = saml_configs[0]

    # Validate RelayState to prevent open redirect
    validated_relay_state = _validate_relay_state(RelayState)

    # Get request info for SAML validation
    request_info = {
        "is_https": request.url.scheme == "https",
        "host": request.url.hostname,
        "port": request.url.port or (443 if request.url.scheme == "https" else 80),
        "path": str(request.url.path),
        "post_data": {"SAMLResponse": SAMLResponse},
    }
    if RelayState:
        request_info["post_data"]["RelayState"] = RelayState

    # Get client info for logging
    ip_address = get_remote_address(request)
    user_agent = request.headers.get("user-agent")

    # Process SAML Response
    result = await saml_service.process_saml_response(
        db, sso_config, SAMLResponse, RelayState, request_info
    )

    if not result.success:
        # Log failed attempt
        await config_service.log_login_attempt(
            db, sso_config.id,
            status=SSOLoginStatus.FAILED_VALIDATION,
            error_message=result.error,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        await db.commit()

        return SAMLCallbackResponse(
            success=False,
            error=result.error,
        )

    # Provision or link user
    try:
        user, is_new = await provisioning_service.provision_user(
            db, sso_config, result.user_identity
        )
    except ValueError as e:
        await config_service.log_login_attempt(
            db, sso_config.id,
            status=SSOLoginStatus.FAILED_USER_NOT_FOUND,
            error_message=str(e),
            ip_address=ip_address,
            user_agent=user_agent,
            email=result.user_identity.email,
            idp_user_id=result.user_identity.idp_user_id,
        )
        await db.commit()

        return SAMLCallbackResponse(
            success=False,
            error=str(e),
        )

    # Create access token
    token = auth_service.create_tokens(user.id)

    # Log successful login
    await config_service.log_login_attempt(
        db, sso_config.id,
        status=SSOLoginStatus.SUCCESS,
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
        email=result.user_identity.email,
        idp_user_id=result.user_identity.idp_user_id,
    )
    await db.commit()

    return SAMLCallbackResponse(
        success=True,
        access_token=token.access_token,
        token_type="bearer",
        expires_in=token.expires_in,
        user_id=user.id,
        email=user.email,
        is_new_user=is_new,
        redirect_url=validated_relay_state,
    )


# =============================================================================
# OIDC Endpoints
# =============================================================================


@router.post("/oidc/initiate", response_model=OIDCInitiateResponse)
@limiter.limit("10/minute")
async def initiate_oidc_login(
    request: Request,
    initiate_request: OIDCInitiateRequest,
    db: AsyncSession = Depends(get_db),
) -> OIDCInitiateResponse:
    """
    Initiate OIDC SSO login flow.

    Returns authorization URL for redirect.
    """
    config_service = get_sso_config_service()
    oidc_service = get_oidc_service()

    # Get OIDC configs for workspace
    configs = await config_service.get_workspace_configs(
        db, initiate_request.workspace_id, active_only=True
    )
    oidc_configs = [c for c in configs if c.protocol == SSOProtocol.OIDC.value]

    if not oidc_configs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No OIDC SSO configured for this workspace",
        )

    sso_config = oidc_configs[0]

    # Create authorization URL with PKCE
    auth_request = await oidc_service.create_authorization_url(
        sso_config,
        return_url=initiate_request.return_url,
        use_pkce=True,
    )

    # Store state for callback (database-backed)
    state_service = get_sso_state_service()
    await state_service.store_state(
        db,
        state_key=auth_request.state,
        sso_config_id=sso_config.id,
        state_data={
            "workspace_id": str(initiate_request.workspace_id),
            "config_id": str(sso_config.id),
            "state": auth_request.state,
            "nonce": auth_request.nonce,
            "code_verifier": auth_request.code_verifier,
            "return_url": initiate_request.return_url,
        },
    )
    await db.commit()

    return OIDCInitiateResponse(
        redirect_url=auth_request.authorization_url,
        state=auth_request.state,
        nonce=auth_request.nonce,
    )


@router.get("/oidc/callback/{workspace_id}", response_model=OIDCCallbackResponse)
@limiter.limit("30/minute")
async def oidc_callback(
    request: Request,
    workspace_id: UUID,
    code: str = Query(...),
    state: str = Query(...),
    error: str | None = Query(default=None),
    error_description: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> OIDCCallbackResponse:
    """
    OIDC callback endpoint.

    Exchanges authorization code for tokens and creates/links user.
    """
    # Handle IdP error
    if error:
        return OIDCCallbackResponse(
            success=False,
            error=error_description or error,
        )

    # Retrieve and validate state (database-backed, one-time use)
    state_service = get_sso_state_service()
    state_data = await state_service.get_and_delete_state(db, state)
    if not state_data:
        return OIDCCallbackResponse(
            success=False,
            error="Invalid or expired state",
        )

    if state_data["workspace_id"] != str(workspace_id):
        return OIDCCallbackResponse(
            success=False,
            error="Workspace mismatch",
        )

    config_service = get_sso_config_service()
    oidc_service = get_oidc_service()
    provisioning_service = get_jit_provisioning_service()
    auth_service = get_auth_service()

    sso_config = await config_service.get_config(db, UUID(state_data["config_id"]))
    if not sso_config:
        return OIDCCallbackResponse(
            success=False,
            error="SSO configuration not found",
        )

    # Get client info for logging
    ip_address = get_remote_address(request)
    user_agent = request.headers.get("user-agent")

    # Exchange code for tokens
    result = await oidc_service.exchange_code(
        db, sso_config, code, state, state_data["state"],
        nonce=state_data["nonce"],
        code_verifier=state_data.get("code_verifier"),
    )

    if not result.success:
        await config_service.log_login_attempt(
            db, sso_config.id,
            status=SSOLoginStatus.FAILED_VALIDATION,
            error_message=result.error,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        await db.commit()

        return OIDCCallbackResponse(
            success=False,
            error=result.error,
        )

    # Provision or link user
    try:
        user, is_new = await provisioning_service.provision_user(
            db, sso_config, result.user_identity
        )
    except ValueError as e:
        await config_service.log_login_attempt(
            db, sso_config.id,
            status=SSOLoginStatus.FAILED_USER_NOT_FOUND,
            error_message=str(e),
            ip_address=ip_address,
            user_agent=user_agent,
            email=result.user_identity.email if result.user_identity else None,
            idp_user_id=result.user_identity.idp_user_id if result.user_identity else None,
        )
        await db.commit()

        return OIDCCallbackResponse(
            success=False,
            error=str(e),
        )

    # Create access token
    token = auth_service.create_tokens(user.id)

    # Log successful login
    await config_service.log_login_attempt(
        db, sso_config.id,
        status=SSOLoginStatus.SUCCESS,
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
        email=result.user_identity.email,
        idp_user_id=result.user_identity.idp_user_id,
    )
    await db.commit()

    return OIDCCallbackResponse(
        success=True,
        access_token=token.access_token,
        token_type="bearer",
        expires_in=token.expires_in,
        user_id=user.id,
        email=user.email,
        is_new_user=is_new,
        redirect_url=state_data.get("return_url"),
    )


# =============================================================================
# Login Audit Endpoints
# =============================================================================


@router.get("/audit/{config_id}", response_model=SSOLoginAttemptListResponse)
async def get_login_attempts(
    config_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> SSOLoginAttemptListResponse:
    """
    Get SSO login attempts for audit.

    Requires workspace admin or owner role.
    """
    config_service = get_sso_config_service()

    sso_config = await config_service.get_config(db, config_id)
    if not sso_config:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SSO config not found")

    await _require_workspace_admin(db, current_user.id, sso_config.workspace_id)

    attempts, total = await config_service.get_login_attempts(
        db, config_id, page, page_size
    )

    return SSOLoginAttemptListResponse(
        attempts=[SSOLoginAttemptResponse.model_validate(a) for a in attempts],
        total=total,
        page=page,
        page_size=page_size,
    )


# =============================================================================
# Helper Functions
# =============================================================================


async def _require_workspace_admin(
    db: AsyncSession,
    user_id: UUID,
    workspace_id: UUID,
) -> None:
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

    if member.role not in [WsRole.OWNER.value, WsRole.ADMIN.value]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin or owner role required",
        )
