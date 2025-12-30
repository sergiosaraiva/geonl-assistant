"""
Google Workspace SSO Provider Adapter.

Handles Google-specific configuration and endpoints for OIDC authentication.
Note: Google primarily uses OIDC, not SAML for third-party integrations.
"""
import logging
from dataclasses import dataclass
from typing import Any

import httpx

logger = logging.getLogger(__name__)


@dataclass
class GoogleEndpoints:
    """Google OAuth/OIDC endpoints."""
    issuer: str
    authorization_url: str
    token_url: str
    userinfo_url: str
    jwks_url: str
    revoke_url: str


class GoogleProvider:
    """
    Google Workspace / Google Cloud Identity provider adapter.

    Supports OIDC authentication with Google.

    Configuration:
    - client_id: OAuth 2.0 Client ID from Google Cloud Console
    - client_secret: OAuth 2.0 Client Secret
    - hd: Hosted domain restriction (e.g., "company.com")

    Required Google Cloud Console Settings:
    - OAuth consent screen: Configure app name, logo, scopes
    - Credentials: Create OAuth 2.0 Client ID (Web application)
    - Authorized redirect URIs: {base_url}/api/v1/sso/oidc/callback/{workspace_id}
    - Authorized JavaScript origins: {base_url}

    Google Workspace Admin:
    - Domain verification required for hd parameter to work
    - Cloud Identity or Workspace subscription needed for full directory sync
    """

    # Google OAuth/OIDC endpoints (static)
    ISSUER = "https://accounts.google.com"
    AUTHORIZATION_URL = "https://accounts.google.com/o/oauth2/v2/auth"
    TOKEN_URL = "https://oauth2.googleapis.com/token"
    USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
    JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
    REVOKE_URL = "https://oauth2.googleapis.com/revoke"
    DISCOVERY_URL = "https://accounts.google.com/.well-known/openid-configuration"

    def __init__(self, hd: str | None = None):
        """
        Initialize Google provider.

        Args:
            hd: Hosted domain restriction (Google Workspace domain)
        """
        self.hd = hd

    def get_endpoints(self) -> GoogleEndpoints:
        """Get Google OAuth/OIDC endpoints."""
        return GoogleEndpoints(
            issuer=self.ISSUER,
            authorization_url=self.AUTHORIZATION_URL,
            token_url=self.TOKEN_URL,
            userinfo_url=self.USERINFO_URL,
            jwks_url=self.JWKS_URL,
            revoke_url=self.REVOKE_URL,
        )

    def get_discovery_url(self) -> str:
        """Get OpenID Connect Discovery URL."""
        return self.DISCOVERY_URL

    async def discover_endpoints(self) -> GoogleEndpoints:
        """
        Discover endpoints from OpenID Connect configuration.

        Note: Google's endpoints are static, but this validates they're accessible.

        Returns:
            GoogleEndpoints from discovery document
        """
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(self.DISCOVERY_URL)
            response.raise_for_status()
            config = response.json()

        return GoogleEndpoints(
            issuer=config["issuer"],
            authorization_url=config["authorization_endpoint"],
            token_url=config["token_endpoint"],
            userinfo_url=config["userinfo_endpoint"],
            jwks_url=config["jwks_uri"],
            revoke_url=config.get("revocation_endpoint", self.REVOKE_URL),
        )

    @staticmethod
    def get_default_scopes() -> list[str]:
        """
        Get default OIDC scopes for Google.

        Available scopes:
        - openid: Required for OIDC
        - email: User's email address
        - profile: User's name and profile picture
        """
        return ["openid", "email", "profile"]

    @staticmethod
    def get_admin_scopes() -> list[str]:
        """
        Get scopes for Google Workspace Admin directory access.

        Requires:
        - Domain-wide delegation configured in Google Workspace Admin
        - Service account with appropriate permissions
        """
        return [
            "openid",
            "email",
            "profile",
            # Admin SDK scopes (require domain-wide delegation)
            # "https://www.googleapis.com/auth/admin.directory.user.readonly",
            # "https://www.googleapis.com/auth/admin.directory.group.readonly",
        ]

    def get_oidc_config(
        self,
        client_id: str,
        client_secret: str,
        scopes: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Get OIDC configuration for Google.

        Args:
            client_id: OAuth 2.0 Client ID
            client_secret: OAuth 2.0 Client Secret
            scopes: OIDC scopes (defaults to standard set)

        Returns:
            Configuration dict for OIDCConfigCreate
        """
        endpoints = self.get_endpoints()

        config = {
            "client_id": client_id,
            "client_secret": client_secret,
            "issuer_url": endpoints.issuer,
            "authorization_url": endpoints.authorization_url,
            "token_url": endpoints.token_url,
            "userinfo_url": endpoints.userinfo_url,
            "jwks_url": endpoints.jwks_url,
            "scopes": scopes or self.get_default_scopes(),
        }

        # Add hosted domain if specified
        if self.hd:
            config["hd"] = self.hd

        return config

    def get_authorization_params(self) -> dict[str, str]:
        """
        Get additional authorization URL parameters.

        Returns:
            Dict of extra params to add to authorization URL
        """
        params = {}

        # Restrict to specific Google Workspace domain
        if self.hd:
            params["hd"] = self.hd

        # Optional: Force account selection
        # params["prompt"] = "select_account"

        return params

    async def verify_token(self, id_token: str) -> dict[str, Any] | None:
        """
        Verify Google ID token using Google's tokeninfo endpoint.

        This is a simpler alternative to full JWT validation for testing.

        Args:
            id_token: Google ID token

        Returns:
            Token claims if valid, None otherwise
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(
                    "https://oauth2.googleapis.com/tokeninfo",
                    params={"id_token": id_token},
                )
                if response.status_code == 200:
                    return response.json()
        except Exception as e:
            logger.warning(f"Failed to verify Google token: {e}")
        return None

    async def revoke_token(self, token: str) -> bool:
        """
        Revoke an OAuth token (access or refresh).

        Args:
            token: OAuth access token or refresh token

        Returns:
            True if revoked successfully
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    self.REVOKE_URL,
                    data={"token": token},
                )
                return response.status_code == 200
        except Exception as e:
            logger.warning(f"Failed to revoke Google token: {e}")
        return False

    @staticmethod
    def parse_hosted_domain(email: str) -> str | None:
        """
        Extract hosted domain from email address.

        Args:
            email: User's email address

        Returns:
            Domain part of email, or None if gmail.com/googlemail.com
        """
        domain = email.split("@")[1].lower() if "@" in email else None

        # Personal Google accounts
        personal_domains = {"gmail.com", "googlemail.com"}
        if domain in personal_domains:
            return None

        return domain

    def validate_hosted_domain(self, email: str) -> bool:
        """
        Validate that user's email is from the configured hosted domain.

        Args:
            email: User's email address

        Returns:
            True if email domain matches configured hd, or if no hd configured
        """
        if not self.hd:
            return True

        user_domain = self.parse_hosted_domain(email)
        return user_domain == self.hd.lower()

    @staticmethod
    def get_profile_picture_url(picture_url: str, size: int = 96) -> str:
        """
        Get Google profile picture URL with specified size.

        Google profile URLs can include size parameter.

        Args:
            picture_url: Original profile picture URL
            size: Desired image size in pixels

        Returns:
            URL with size parameter
        """
        if not picture_url:
            return ""

        # Remove existing size param and add new one
        base_url = picture_url.split("=")[0] if "=" in picture_url else picture_url
        return f"{base_url}=s{size}"
