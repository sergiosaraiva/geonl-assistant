"""
OpenID Connect (OIDC) Authentication Service.

Handles OIDC SSO flows including:
- Authorization URL generation
- Token exchange
- ID token validation
- UserInfo endpoint fetching
- PKCE support
"""
import base64
import hashlib
import logging
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any
from urllib.parse import urlencode
from uuid import UUID

import httpx
from authlib.integrations.httpx_client import AsyncOAuth2Client
from authlib.jose import jwt
from authlib.oidc.core import CodeIDToken
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.sso import SSOConfiguration, SSOLoginStatus
from app.schemas.sso import SSOProvider, SSOUserIdentity
from app.services.sso.config_service import SSOConfigService, get_sso_config_service

logger = logging.getLogger(__name__)


@dataclass
class OIDCAuthRequest:
    """OIDC authorization request data."""
    authorization_url: str
    state: str
    nonce: str
    code_verifier: str | None  # For PKCE


@dataclass
class OIDCAuthResponse:
    """OIDC authentication response data."""
    success: bool
    user_identity: SSOUserIdentity | None = None
    id_token: str | None = None
    access_token: str | None = None
    refresh_token: str | None = None
    expires_at: datetime | None = None
    error: str | None = None
    error_code: str | None = None


# Provider-specific OIDC endpoints
PROVIDER_ENDPOINTS = {
    SSOProvider.OKTA.value: {
        "discovery_suffix": "/.well-known/openid-configuration",
        "supports_pkce": True,
    },
    SSOProvider.AZURE_AD.value: {
        "issuer_template": "https://login.microsoftonline.com/{tenant_id}/v2.0",
        "authorization_url_template": "https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/authorize",
        "token_url_template": "https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token",
        "userinfo_url": "https://graph.microsoft.com/oidc/userinfo",
        "jwks_url_template": "https://login.microsoftonline.com/{tenant_id}/discovery/v2.0/keys",
        "supports_pkce": True,
    },
    SSOProvider.GOOGLE.value: {
        "issuer": "https://accounts.google.com",
        "authorization_url": "https://accounts.google.com/o/oauth2/v2/auth",
        "token_url": "https://oauth2.googleapis.com/token",
        "userinfo_url": "https://openidconnect.googleapis.com/v1/userinfo",
        "jwks_url": "https://www.googleapis.com/oauth2/v3/certs",
        "supports_pkce": True,
    },
}


class OIDCService:
    """
    OpenID Connect service for SSO authentication.

    Supports:
    - Standard OIDC Authorization Code flow
    - PKCE (Proof Key for Code Exchange) for enhanced security
    - ID token validation (signature, claims)
    - UserInfo endpoint for additional claims
    - Provider-specific customizations (Okta, Azure AD, Google)
    """

    def __init__(self):
        """Initialize service with config service dependency."""
        self.config_service = get_sso_config_service()
        # HTTP client for metadata fetching
        self._http_client: httpx.AsyncClient | None = None

    async def _get_http_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._http_client is None or self._http_client.is_closed:
            self._http_client = httpx.AsyncClient(timeout=30.0)
        return self._http_client

    async def close(self):
        """Close HTTP client."""
        if self._http_client and not self._http_client.is_closed:
            await self._http_client.aclose()

    def _get_redirect_uri(self, sso_config: SSOConfiguration) -> str:
        """Get OAuth2 redirect URI for callback."""
        base_url = settings.cors_origins[0] if settings.cors_origins else "http://localhost:8000"
        return f"{base_url}/api/v1/sso/oidc/callback/{sso_config.workspace_id}"

    async def _get_provider_config(
        self,
        sso_config: SSOConfiguration,
    ) -> dict[str, Any]:
        """
        Get OIDC provider configuration.

        Uses OpenID Connect Discovery if available, otherwise falls back
        to configured endpoints.
        """
        full_config = self.config_service.get_decrypted_config(sso_config)
        provider = sso_config.provider

        # Try discovery first if issuer_url is provided
        if full_config.get("issuer_url"):
            try:
                discovery_url = f"{full_config['issuer_url'].rstrip('/')}/.well-known/openid-configuration"
                client = await self._get_http_client()
                response = await client.get(discovery_url)
                if response.status_code == 200:
                    discovered = response.json()
                    return {
                        "issuer": discovered.get("issuer"),
                        "authorization_url": discovered.get("authorization_endpoint"),
                        "token_url": discovered.get("token_endpoint"),
                        "userinfo_url": discovered.get("userinfo_endpoint"),
                        "jwks_url": discovered.get("jwks_uri"),
                        "scopes_supported": discovered.get("scopes_supported", []),
                        "supports_pkce": "S256" in discovered.get("code_challenge_methods_supported", []),
                    }
            except Exception as e:
                logger.warning(f"OIDC discovery failed for {provider}: {e}")

        # Fall back to configured endpoints or provider defaults
        provider_defaults = PROVIDER_ENDPOINTS.get(provider, {})

        # Handle Azure AD tenant substitution
        if provider == SSOProvider.AZURE_AD.value:
            tenant_id = full_config.get("tenant_id", "common")
            for key in ["issuer_template", "authorization_url_template", "token_url_template", "jwks_url_template"]:
                if key in provider_defaults:
                    provider_defaults[key.replace("_template", "")] = (
                        provider_defaults[key].format(tenant_id=tenant_id)
                    )

        return {
            "issuer": full_config.get("issuer_url") or provider_defaults.get("issuer"),
            "authorization_url": full_config.get("authorization_url") or provider_defaults.get("authorization_url"),
            "token_url": full_config.get("token_url") or provider_defaults.get("token_url"),
            "userinfo_url": full_config.get("userinfo_url") or provider_defaults.get("userinfo_url"),
            "jwks_url": full_config.get("jwks_url") or provider_defaults.get("jwks_url"),
            "supports_pkce": provider_defaults.get("supports_pkce", True),
        }

    def _generate_pkce_pair(self) -> tuple[str, str]:
        """
        Generate PKCE code verifier and challenge.

        Returns:
            Tuple of (code_verifier, code_challenge)
        """
        # Generate 43-128 character code verifier
        code_verifier = secrets.token_urlsafe(64)

        # Generate S256 code challenge
        digest = hashlib.sha256(code_verifier.encode()).digest()
        code_challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()

        return code_verifier, code_challenge

    # =========================================================================
    # Authentication Flow
    # =========================================================================

    async def create_authorization_url(
        self,
        sso_config: SSOConfiguration,
        return_url: str | None = None,
        use_pkce: bool = True,
    ) -> OIDCAuthRequest:
        """
        Create OIDC authorization URL.

        Args:
            sso_config: SSO configuration
            return_url: URL to redirect after login (encoded in state)
            use_pkce: Whether to use PKCE (recommended)

        Returns:
            OIDCAuthRequest with authorization URL and state
        """
        full_config = self.config_service.get_decrypted_config(sso_config)
        provider_config = await self._get_provider_config(sso_config)

        # Generate security tokens
        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32)
        code_verifier = None
        code_challenge = None

        if use_pkce and provider_config.get("supports_pkce", True):
            code_verifier, code_challenge = self._generate_pkce_pair()

        # Build authorization URL
        redirect_uri = self._get_redirect_uri(sso_config)
        scopes = full_config.get("scopes", ["openid", "email", "profile"])

        params = {
            "response_type": "code",
            "client_id": full_config["client_id"],
            "redirect_uri": redirect_uri,
            "scope": " ".join(scopes),
            "state": state,
            "nonce": nonce,
        }

        # Add PKCE if supported
        if code_challenge:
            params["code_challenge"] = code_challenge
            params["code_challenge_method"] = "S256"

        # Provider-specific params
        if sso_config.provider == SSOProvider.GOOGLE.value:
            # Google-specific: hosted domain restriction
            hd = full_config.get("hd")
            if hd:
                params["hd"] = hd

        # Build URL
        authorization_url = f"{provider_config['authorization_url']}?{urlencode(params)}"

        return OIDCAuthRequest(
            authorization_url=authorization_url,
            state=state,
            nonce=nonce,
            code_verifier=code_verifier,
        )

    async def exchange_code(
        self,
        db: AsyncSession,
        sso_config: SSOConfiguration,
        code: str,
        state: str,
        expected_state: str,
        nonce: str,
        code_verifier: str | None = None,
    ) -> OIDCAuthResponse:
        """
        Exchange authorization code for tokens.

        Performs:
        1. State validation (CSRF protection)
        2. Token exchange
        3. ID token validation (signature, claims, nonce)
        4. UserInfo fetching (if needed)

        Args:
            db: Database session
            sso_config: SSO configuration
            code: Authorization code from callback
            state: State from callback
            expected_state: Expected state (from session)
            nonce: Nonce for ID token validation
            code_verifier: PKCE code verifier (if used)

        Returns:
            OIDCAuthResponse with tokens and user identity
        """
        # Validate state (CSRF protection)
        if not secrets.compare_digest(state, expected_state):
            logger.warning("OIDC state mismatch - possible CSRF attack")
            return OIDCAuthResponse(
                success=False,
                error="Invalid state parameter",
                error_code="invalid_state",
            )

        full_config = self.config_service.get_decrypted_config(sso_config)
        provider_config = await self._get_provider_config(sso_config)

        try:
            # Create OAuth2 client
            client = AsyncOAuth2Client(
                client_id=full_config["client_id"],
                client_secret=full_config.get("client_secret"),
            )

            # Prepare token request
            redirect_uri = self._get_redirect_uri(sso_config)

            token_params = {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
            }

            if code_verifier:
                token_params["code_verifier"] = code_verifier

            # Exchange code for tokens
            async with httpx.AsyncClient() as http_client:
                response = await http_client.post(
                    provider_config["token_url"],
                    data={
                        **token_params,
                        "client_id": full_config["client_id"],
                        "client_secret": full_config.get("client_secret"),
                    },
                )

                if response.status_code != 200:
                    error_data = response.json() if response.content else {}
                    logger.error(f"Token exchange failed: {response.status_code} - {error_data}")
                    return OIDCAuthResponse(
                        success=False,
                        error=error_data.get("error_description", "Token exchange failed"),
                        error_code=error_data.get("error", "token_error"),
                    )

                token_data = response.json()

            # Validate ID token
            id_token = token_data.get("id_token")
            if not id_token:
                return OIDCAuthResponse(
                    success=False,
                    error="No ID token in response",
                    error_code="missing_id_token",
                )

            # Decode and validate ID token
            claims = await self._validate_id_token(
                id_token,
                sso_config,
                provider_config,
                nonce,
            )

            if claims is None:
                return OIDCAuthResponse(
                    success=False,
                    error="ID token validation failed",
                    error_code="invalid_id_token",
                )

            # Fetch additional user info if needed
            userinfo = {}
            if provider_config.get("userinfo_url"):
                userinfo = await self._fetch_userinfo(
                    token_data.get("access_token"),
                    provider_config["userinfo_url"],
                )

            # Merge claims with userinfo (userinfo takes precedence)
            merged_claims = {**claims, **userinfo}

            # Parse user identity
            user_identity = self._parse_user_identity(
                sso_config.provider,
                merged_claims,
            )

            # Validate email domain
            if sso_config.allowed_domains:
                email_domain = user_identity.email.split("@")[1].lower()
                if email_domain not in [d.lower() for d in sso_config.allowed_domains]:
                    logger.warning(f"Domain mismatch: {email_domain}")
                    return OIDCAuthResponse(
                        success=False,
                        error=f"Email domain '{email_domain}' is not allowed",
                        error_code="domain_mismatch",
                    )

            # Calculate expiration
            expires_in = token_data.get("expires_in", 3600)
            expires_at = datetime.now(UTC) + timedelta(seconds=expires_in)

            return OIDCAuthResponse(
                success=True,
                user_identity=user_identity,
                id_token=id_token,
                access_token=token_data.get("access_token"),
                refresh_token=token_data.get("refresh_token"),
                expires_at=expires_at,
            )

        except Exception as e:
            logger.exception(f"OIDC token exchange error: {e}")
            return OIDCAuthResponse(
                success=False,
                error=f"Authentication failed: {str(e)}",
                error_code="exchange_error",
            )

    async def _validate_id_token(
        self,
        id_token: str,
        sso_config: SSOConfiguration,
        provider_config: dict[str, Any],
        expected_nonce: str,
    ) -> dict[str, Any] | None:
        """
        Validate OIDC ID token.

        Validates:
        - Signature (using JWKS)
        - Issuer
        - Audience (client_id)
        - Expiration
        - Nonce
        """
        try:
            full_config = self.config_service.get_decrypted_config(sso_config)

            # Fetch JWKS for signature validation (required - fail-closed)
            jwks_url = provider_config.get("jwks_url")
            if not jwks_url:
                logger.error(
                    "JWKS URL not configured - cannot validate ID token signature. "
                    "This is a security requirement. Configure jwks_url in SSO settings."
                )
                return None  # Fail-closed: reject tokens without signature validation

            client = await self._get_http_client()
            response = await client.get(jwks_url)
            if response.status_code != 200:
                logger.error(f"Failed to fetch JWKS: {response.status_code}")
                return None

            jwks = response.json()

            # Decode and validate
            claims = jwt.decode(
                id_token,
                jwks,
                claims_cls=CodeIDToken,
                claims_options={
                    "iss": {"essential": True, "value": provider_config.get("issuer")},
                    "aud": {"essential": True, "value": full_config["client_id"]},
                    "nonce": {"essential": True, "value": expected_nonce},
                },
            )
            claims.validate()

            return dict(claims)

        except Exception as e:
            logger.error(f"ID token validation failed: {e}")
            return None

    async def _fetch_userinfo(
        self,
        access_token: str,
        userinfo_url: str,
    ) -> dict[str, Any]:
        """Fetch user info from OIDC UserInfo endpoint."""
        try:
            client = await self._get_http_client()
            response = await client.get(
                userinfo_url,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if response.status_code == 200:
                return response.json()
            logger.warning(f"UserInfo request failed: {response.status_code}")
        except Exception as e:
            logger.warning(f"Failed to fetch userinfo: {e}")
        return {}

    def _parse_user_identity(
        self,
        provider: str,
        claims: dict[str, Any],
    ) -> SSOUserIdentity:
        """
        Parse OIDC claims into user identity.

        Standard OIDC claims:
        - sub: Subject identifier
        - email: Email address
        - email_verified: Whether email is verified
        - name: Full name
        - given_name: First name
        - family_name: Last name
        - preferred_username: Username
        - groups: Group memberships (provider-specific)
        """
        # Get subject identifier
        sub = claims.get("sub", "")

        # Email (required)
        email = claims.get("email", "")
        if not email:
            # Some providers use upn or preferred_username as email
            email = claims.get("upn", claims.get("preferred_username", ""))

        # Name components
        first_name = claims.get("given_name")
        last_name = claims.get("family_name")
        display_name = claims.get("name")

        # Username
        username = claims.get("preferred_username") or claims.get("nickname")

        # Groups (provider-specific)
        groups = claims.get("groups")
        if not groups:
            # Azure AD uses different claim names
            groups = claims.get("roles")

        return SSOUserIdentity(
            provider=SSOProvider(provider),
            idp_user_id=sub,
            email=email,
            username=username,
            first_name=first_name,
            last_name=last_name,
            display_name=display_name or f"{first_name or ''} {last_name or ''}".strip() or email.split("@")[0],
            groups=groups if isinstance(groups, list) else None,
            raw_attributes=claims,
        )


# Singleton accessor
@lru_cache(maxsize=1)
def get_oidc_service() -> OIDCService:
    """Get or create the OIDC service singleton."""
    return OIDCService()
