"""
Okta SSO Provider Adapter.

Handles Okta-specific configuration and endpoints for both
SAML 2.0 and OIDC protocols.
"""
import logging
from dataclasses import dataclass
from typing import Any

import httpx

logger = logging.getLogger(__name__)


@dataclass
class OktaEndpoints:
    """Okta OAuth/OIDC endpoints."""
    issuer: str
    authorization_url: str
    token_url: str
    userinfo_url: str
    jwks_url: str
    logout_url: str
    saml_metadata_url: str | None = None


class OktaProvider:
    """
    Okta identity provider adapter.

    Supports both SAML 2.0 and OIDC authentication.

    Configuration:
    - domain: Okta domain (e.g., dev-12345.okta.com)
    - client_id: OAuth application client ID
    - client_secret: OAuth application client secret (for OIDC)
    - authorization_server_id: Custom auth server ID (default: "default")

    SAML Setup:
    - idp_metadata_url: URL to download IdP metadata

    Required Okta Application Settings:
    - Application type: Web
    - Grant types: Authorization Code
    - Sign-in redirect URIs: {base_url}/api/v1/sso/oidc/callback/{workspace_id}
    - Sign-out redirect URIs: {base_url}/logout
    - Allowed scopes: openid, email, profile, groups
    """

    def __init__(self, domain: str, authorization_server_id: str = "default"):
        """
        Initialize Okta provider.

        Args:
            domain: Okta domain (e.g., dev-12345.okta.com)
            authorization_server_id: Authorization server ID (default or custom)
        """
        self.domain = domain.rstrip("/")
        self.authorization_server_id = authorization_server_id

        # Ensure domain has protocol
        if not self.domain.startswith("https://"):
            self.domain = f"https://{self.domain}"

    @property
    def base_url(self) -> str:
        """Get base URL for Okta endpoints."""
        return f"{self.domain}/oauth2/{self.authorization_server_id}"

    def get_endpoints(self) -> OktaEndpoints:
        """Get Okta OAuth/OIDC endpoints."""
        return OktaEndpoints(
            issuer=self.base_url,
            authorization_url=f"{self.base_url}/v1/authorize",
            token_url=f"{self.base_url}/v1/token",
            userinfo_url=f"{self.base_url}/v1/userinfo",
            jwks_url=f"{self.base_url}/v1/keys",
            logout_url=f"{self.base_url}/v1/logout",
            saml_metadata_url=f"{self.domain}/app/exk.../sso/saml/metadata",  # App-specific
        )

    def get_discovery_url(self) -> str:
        """Get OpenID Connect Discovery URL."""
        return f"{self.base_url}/.well-known/openid-configuration"

    async def discover_endpoints(self) -> OktaEndpoints:
        """
        Discover endpoints from OpenID Connect configuration.

        Returns:
            OktaEndpoints from discovery document
        """
        discovery_url = self.get_discovery_url()

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(discovery_url)
            response.raise_for_status()
            config = response.json()

        return OktaEndpoints(
            issuer=config["issuer"],
            authorization_url=config["authorization_endpoint"],
            token_url=config["token_endpoint"],
            userinfo_url=config["userinfo_endpoint"],
            jwks_url=config["jwks_uri"],
            logout_url=config.get("end_session_endpoint", f"{self.base_url}/v1/logout"),
        )

    def get_saml_metadata_url(self, app_id: str) -> str:
        """
        Get SAML metadata URL for an Okta application.

        Args:
            app_id: Okta application ID (starts with exk)

        Returns:
            URL to download SAML metadata
        """
        return f"{self.domain}/app/{app_id}/sso/saml/metadata"

    async def fetch_saml_metadata(self, app_id: str) -> str:
        """
        Fetch SAML metadata XML from Okta.

        Args:
            app_id: Okta application ID

        Returns:
            SAML metadata XML string
        """
        metadata_url = self.get_saml_metadata_url(app_id)

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(metadata_url)
            response.raise_for_status()
            return response.text

    def parse_saml_metadata(self, metadata_xml: str) -> dict[str, Any]:
        """
        Parse SAML metadata to extract IdP configuration.

        Args:
            metadata_xml: SAML metadata XML string

        Returns:
            Dict with idp_entity_id, idp_sso_url, idp_slo_url, idp_certificate
        """
        import xml.etree.ElementTree as ET

        ns = {
            "md": "urn:oasis:names:tc:SAML:2.0:metadata",
            "ds": "http://www.w3.org/2000/09/xmldsig#",
        }

        root = ET.fromstring(metadata_xml)

        # Entity ID
        entity_id = root.get("entityID")

        # SSO URL (HTTP-Redirect binding preferred)
        sso_service = root.find(
            ".//md:IDPSSODescriptor/md:SingleSignOnService[@Binding='urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect']",
            ns
        )
        sso_url = sso_service.get("Location") if sso_service is not None else None

        # SLO URL
        slo_service = root.find(
            ".//md:IDPSSODescriptor/md:SingleLogoutService[@Binding='urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect']",
            ns
        )
        slo_url = slo_service.get("Location") if slo_service is not None else None

        # Certificate
        cert_element = root.find(".//md:IDPSSODescriptor/md:KeyDescriptor[@use='signing']/ds:KeyInfo/ds:X509Data/ds:X509Certificate", ns)
        certificate = cert_element.text if cert_element is not None else None

        # Format certificate as PEM
        if certificate:
            cert_lines = [certificate[i:i+64] for i in range(0, len(certificate), 64)]
            certificate = "-----BEGIN CERTIFICATE-----\n" + "\n".join(cert_lines) + "\n-----END CERTIFICATE-----"

        return {
            "idp_entity_id": entity_id,
            "idp_sso_url": sso_url,
            "idp_slo_url": slo_url,
            "idp_certificate": certificate,
        }

    @staticmethod
    def get_default_scopes() -> list[str]:
        """Get default OIDC scopes for Okta."""
        return ["openid", "email", "profile", "groups"]

    @staticmethod
    def get_group_claim_name() -> str:
        """Get the claim name for group membership."""
        return "groups"

    def get_oidc_config(
        self,
        client_id: str,
        client_secret: str,
        scopes: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Get OIDC configuration for Okta.

        Args:
            client_id: OAuth client ID
            client_secret: OAuth client secret
            scopes: OIDC scopes (defaults to standard set)

        Returns:
            Configuration dict for OIDCConfigCreate
        """
        endpoints = self.get_endpoints()

        return {
            "client_id": client_id,
            "client_secret": client_secret,
            "issuer_url": endpoints.issuer,
            "authorization_url": endpoints.authorization_url,
            "token_url": endpoints.token_url,
            "userinfo_url": endpoints.userinfo_url,
            "jwks_url": endpoints.jwks_url,
            "scopes": scopes or self.get_default_scopes(),
        }
