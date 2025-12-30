"""
Azure AD (Microsoft Entra ID) SSO Provider Adapter.

Handles Azure AD-specific configuration and endpoints for both
SAML 2.0 and OIDC protocols.
"""
import logging
from dataclasses import dataclass
from typing import Any

import httpx

logger = logging.getLogger(__name__)


@dataclass
class AzureADEndpoints:
    """Azure AD OAuth/OIDC endpoints."""
    issuer: str
    authorization_url: str
    token_url: str
    userinfo_url: str
    jwks_url: str
    logout_url: str
    saml_metadata_url: str | None = None


class AzureADProvider:
    """
    Azure AD (Microsoft Entra ID) identity provider adapter.

    Supports both SAML 2.0 and OIDC authentication.

    Configuration:
    - tenant_id: Azure AD tenant ID (GUID or domain)
    - client_id: Application (client) ID from Azure portal
    - client_secret: Client secret value

    Supported Tenant Types:
    - Single tenant: specific tenant ID
    - Multi-tenant: "organizations"
    - Personal accounts: "consumers"
    - Both: "common"

    Required Azure Portal Settings:
    - Redirect URIs: {base_url}/api/v1/sso/oidc/callback/{workspace_id}
    - ID tokens: Enabled
    - Token configuration: Add optional claims (email, groups)
    - API permissions: openid, email, profile, User.Read
    """

    # Azure AD endpoints
    AUTHORITY_BASE = "https://login.microsoftonline.com"
    GRAPH_API_BASE = "https://graph.microsoft.com"

    def __init__(self, tenant_id: str):
        """
        Initialize Azure AD provider.

        Args:
            tenant_id: Azure AD tenant ID, or "common", "organizations", "consumers"
        """
        self.tenant_id = tenant_id

    @property
    def authority(self) -> str:
        """Get Azure AD authority URL."""
        return f"{self.AUTHORITY_BASE}/{self.tenant_id}"

    @property
    def v2_authority(self) -> str:
        """Get Azure AD v2.0 authority URL."""
        return f"{self.authority}/v2.0"

    def get_endpoints(self) -> AzureADEndpoints:
        """Get Azure AD OAuth/OIDC endpoints."""
        return AzureADEndpoints(
            issuer=self.v2_authority,
            authorization_url=f"{self.authority}/oauth2/v2.0/authorize",
            token_url=f"{self.authority}/oauth2/v2.0/token",
            userinfo_url=f"{self.GRAPH_API_BASE}/oidc/userinfo",
            jwks_url=f"{self.authority}/discovery/v2.0/keys",
            logout_url=f"{self.authority}/oauth2/v2.0/logout",
            saml_metadata_url=f"{self.authority}/federationmetadata/2007-06/federationmetadata.xml",
        )

    def get_discovery_url(self) -> str:
        """Get OpenID Connect Discovery URL."""
        return f"{self.authority}/v2.0/.well-known/openid-configuration"

    async def discover_endpoints(self) -> AzureADEndpoints:
        """
        Discover endpoints from OpenID Connect configuration.

        Returns:
            AzureADEndpoints from discovery document
        """
        discovery_url = self.get_discovery_url()

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(discovery_url)
            response.raise_for_status()
            config = response.json()

        return AzureADEndpoints(
            issuer=config["issuer"],
            authorization_url=config["authorization_endpoint"],
            token_url=config["token_endpoint"],
            # Azure AD doesn't have standard userinfo, use Graph API
            userinfo_url=f"{self.GRAPH_API_BASE}/oidc/userinfo",
            jwks_url=config["jwks_uri"],
            logout_url=config.get("end_session_endpoint", f"{self.authority}/oauth2/v2.0/logout"),
        )

    async def fetch_saml_metadata(self) -> str:
        """
        Fetch SAML federation metadata from Azure AD.

        Returns:
            SAML federation metadata XML string
        """
        endpoints = self.get_endpoints()

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(endpoints.saml_metadata_url)
            response.raise_for_status()
            return response.text

    def parse_saml_metadata(self, metadata_xml: str) -> dict[str, Any]:
        """
        Parse Azure AD federation metadata to extract IdP configuration.

        Args:
            metadata_xml: SAML federation metadata XML string

        Returns:
            Dict with idp_entity_id, idp_sso_url, idp_slo_url, idp_certificate
        """
        import xml.etree.ElementTree as ET

        # Azure AD uses different namespace prefixes
        ns = {
            "md": "urn:oasis:names:tc:SAML:2.0:metadata",
            "fed": "http://docs.oasis-open.org/wsfed/federation/200706",
            "ds": "http://www.w3.org/2000/09/xmldsig#",
        }

        root = ET.fromstring(metadata_xml)

        # Entity ID
        entity_id = root.get("entityID")

        # For Azure AD federation metadata, we need to find the right role descriptor
        # Try SAML IdP descriptor first
        idp_descriptor = root.find(".//md:IDPSSODescriptor", ns)

        if idp_descriptor is not None:
            # Standard SAML metadata format
            sso_service = idp_descriptor.find(
                "md:SingleSignOnService[@Binding='urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect']",
                ns
            )
            sso_url = sso_service.get("Location") if sso_service is not None else None

            slo_service = idp_descriptor.find(
                "md:SingleLogoutService[@Binding='urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect']",
                ns
            )
            slo_url = slo_service.get("Location") if slo_service is not None else None

            cert_element = idp_descriptor.find(
                "md:KeyDescriptor[@use='signing']/ds:KeyInfo/ds:X509Data/ds:X509Certificate",
                ns
            )
        else:
            # Federation metadata format - construct URLs manually
            sso_url = f"{self.authority}/saml2"
            slo_url = f"{self.authority}/saml2"

            # Get certificate from any key descriptor
            cert_element = root.find(".//ds:X509Certificate", ns)

        certificate = cert_element.text if cert_element is not None else None

        # Format certificate as PEM
        if certificate:
            # Remove whitespace
            certificate = "".join(certificate.split())
            cert_lines = [certificate[i:i+64] for i in range(0, len(certificate), 64)]
            certificate = "-----BEGIN CERTIFICATE-----\n" + "\n".join(cert_lines) + "\n-----END CERTIFICATE-----"

        return {
            "idp_entity_id": entity_id or f"https://sts.windows.net/{self.tenant_id}/",
            "idp_sso_url": sso_url or f"{self.authority}/saml2",
            "idp_slo_url": slo_url,
            "idp_certificate": certificate,
        }

    @staticmethod
    def get_default_scopes() -> list[str]:
        """Get default OIDC scopes for Azure AD."""
        return ["openid", "email", "profile", "User.Read"]

    @staticmethod
    def get_group_claim_name() -> str:
        """
        Get the claim name for group membership.

        Note: Groups must be configured in Token Configuration in Azure portal.
        """
        return "groups"

    def get_oidc_config(
        self,
        client_id: str,
        client_secret: str,
        scopes: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Get OIDC configuration for Azure AD.

        Args:
            client_id: Application (client) ID
            client_secret: Client secret value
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
            # Azure AD specific
            "tenant_id": self.tenant_id,
        }

    @staticmethod
    def get_graph_userinfo_url() -> str:
        """Get Microsoft Graph API endpoint for user info."""
        return "https://graph.microsoft.com/v1.0/me"

    async def get_user_groups(self, access_token: str) -> list[str]:
        """
        Get user's group memberships from Microsoft Graph.

        Requires Directory.Read.All permission.

        Args:
            access_token: OAuth access token with Graph API scope

        Returns:
            List of group display names
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(
                    f"{self.GRAPH_API_BASE}/v1.0/me/memberOf",
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                if response.status_code == 200:
                    data = response.json()
                    groups = []
                    for member in data.get("value", []):
                        if member.get("@odata.type") == "#microsoft.graph.group":
                            groups.append(member.get("displayName", member.get("id")))
                    return groups
        except Exception as e:
            logger.warning(f"Failed to fetch Azure AD groups: {e}")
        return []
