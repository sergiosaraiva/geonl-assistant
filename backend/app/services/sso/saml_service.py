"""
SAML 2.0 Authentication Service.

Handles SAML SSO flows including:
- SP metadata generation
- AuthnRequest creation
- SAML Response validation
- Assertion parsing
- Replay attack prevention
"""
import base64
import logging
import secrets
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any
from urllib.parse import quote_plus, urlencode
from uuid import UUID
from zlib import compress, decompress

from onelogin.saml2.auth import OneLogin_Saml2_Auth
from onelogin.saml2.idp_metadata_parser import OneLogin_Saml2_IdPMetadataParser
from onelogin.saml2.settings import OneLogin_Saml2_Settings
from onelogin.saml2.utils import OneLogin_Saml2_Utils
from onelogin.saml2.xml_utils import OneLogin_Saml2_XML
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.sso import SSOConfiguration, SSOLoginStatus
from app.schemas.sso import SAMLMetadataResponse, SSOProvider, SSOUserIdentity
from app.services.sso.config_service import SSOConfigService, get_sso_config_service

logger = logging.getLogger(__name__)


@dataclass
class SAMLAuthRequest:
    """SAML AuthnRequest data."""
    request_id: str
    redirect_url: str
    relay_state: str | None


@dataclass
class SAMLAuthResponse:
    """Parsed SAML Response data."""
    success: bool
    user_identity: SSOUserIdentity | None = None
    assertion_id: str | None = None
    session_index: str | None = None
    expires_at: datetime | None = None
    error: str | None = None
    error_code: str | None = None


class SAMLService:
    """
    SAML 2.0 Service Provider implementation.

    Uses python3-saml (onelogin) for SAML processing with additional
    security hardening:
    - Assertion replay prevention via assertion ID tracking
    - Strict signature validation
    - Certificate pinning support
    - Time window validation
    """

    # SAML constants
    SAML_NAMESPACES = {
        "saml": "urn:oasis:names:tc:SAML:2.0:assertion",
        "samlp": "urn:oasis:names:tc:SAML:2.0:protocol",
    }

    def __init__(self):
        """Initialize service with config service dependency."""
        self.config_service = get_sso_config_service()
        # Maximum clock skew tolerance (in seconds)
        self.max_clock_skew = 300  # 5 minutes

    def _get_sp_settings(self, sso_config: SSOConfiguration) -> dict[str, Any]:
        """
        Build python3-saml settings from SSO configuration.

        Returns complete settings dict including SP and IdP configuration.
        """
        # Get decrypted config (includes certificate)
        full_config = self.config_service.get_decrypted_config(sso_config)

        # Determine base URL
        base_url = settings.cors_origins[0] if settings.cors_origins else "http://localhost:8000"

        # SP Entity ID and ACS URL
        sp_entity_id = f"{base_url}/api/v1/sso/saml/metadata/{sso_config.workspace_id}"
        acs_url = f"{base_url}/api/v1/sso/saml/acs/{sso_config.workspace_id}"
        slo_url = f"{base_url}/api/v1/sso/saml/slo/{sso_config.workspace_id}"

        return {
            "strict": True,
            "debug": settings.debug,
            "sp": {
                "entityId": sp_entity_id,
                "assertionConsumerService": {
                    "url": acs_url,
                    "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST",
                },
                "singleLogoutService": {
                    "url": slo_url,
                    "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect",
                },
                "NameIDFormat": full_config.get(
                    "name_id_format",
                    "urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress"
                ),
                # We don't sign requests by default (most IdPs don't require it)
                "x509cert": "",
                "privateKey": "",
            },
            "idp": {
                "entityId": full_config["idp_entity_id"],
                "singleSignOnService": {
                    "url": full_config["idp_sso_url"],
                    "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect",
                },
                "singleLogoutService": {
                    "url": full_config.get("idp_slo_url", ""),
                    "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect",
                } if full_config.get("idp_slo_url") else None,
                "x509cert": self._clean_certificate(full_config["idp_certificate"]),
            },
            "security": {
                # Require signed assertions
                "wantAssertionsSigned": True,
                # Require signed messages
                "wantMessagesSigned": False,  # Many IdPs don't sign the response envelope
                # Require encrypted assertions (optional, depends on IdP)
                "wantAssertionsEncrypted": False,
                # Require NameID encryption
                "wantNameIdEncrypted": False,
                # Request signing (disabled by default)
                "authnRequestsSigned": False,
                "logoutRequestSigned": False,
                "logoutResponseSigned": False,
                # Signature algorithm
                "signatureAlgorithm": "http://www.w3.org/2001/04/xmldsig-more#rsa-sha256",
                "digestAlgorithm": "http://www.w3.org/2001/04/xmlenc#sha256",
                # Reject deprecated algorithms
                "rejectDeprecatedAlgorithm": True,
            },
        }

    def _clean_certificate(self, cert: str) -> str:
        """Extract raw certificate data from PEM format."""
        cert = cert.strip()
        # Remove headers/footers and whitespace
        lines = cert.split("\n")
        cert_lines = [
            line.strip() for line in lines
            if not line.startswith("-----") and line.strip()
        ]
        return "".join(cert_lines)

    def _prepare_request_data(self, request_info: dict[str, Any]) -> dict[str, Any]:
        """Prepare request data dict for python3-saml."""
        return {
            "https": "on" if request_info.get("is_https", True) else "off",
            "http_host": request_info.get("host", "localhost"),
            "script_name": request_info.get("path", "/api/v1/sso/saml/acs"),
            "server_port": request_info.get("port", 443),
            "get_data": request_info.get("get_data", {}),
            "post_data": request_info.get("post_data", {}),
            "query_string": request_info.get("query_string", ""),
        }

    # =========================================================================
    # SP Metadata Generation
    # =========================================================================

    def generate_sp_metadata(self, sso_config: SSOConfiguration) -> SAMLMetadataResponse:
        """
        Generate SAML Service Provider metadata XML.

        This metadata should be provided to the IdP administrator for
        configuring the SAML application.
        """
        sp_settings = self._get_sp_settings(sso_config)
        saml_settings = OneLogin_Saml2_Settings(sp_settings, sp_validation_only=True)

        metadata = saml_settings.get_sp_metadata()
        errors = saml_settings.validate_metadata(metadata)

        if errors:
            logger.error(f"SP metadata validation errors: {errors}")

        return SAMLMetadataResponse(
            entity_id=sp_settings["sp"]["entityId"],
            acs_url=sp_settings["sp"]["assertionConsumerService"]["url"],
            slo_url=sp_settings["sp"]["singleLogoutService"]["url"],
            name_id_format=sp_settings["sp"]["NameIDFormat"],
            certificate=sp_settings["sp"].get("x509cert") or None,
            metadata_xml=metadata.decode() if isinstance(metadata, bytes) else metadata,
        )

    # =========================================================================
    # Authentication Flow
    # =========================================================================

    def create_authn_request(
        self,
        sso_config: SSOConfiguration,
        relay_state: str | None = None,
        force_authn: bool = False,
    ) -> SAMLAuthRequest:
        """
        Create SAML AuthnRequest and redirect URL.

        Args:
            sso_config: SSO configuration
            relay_state: Optional RelayState to include (e.g., return URL)
            force_authn: Force re-authentication at IdP

        Returns:
            SAMLAuthRequest with redirect URL and request ID
        """
        sp_settings = self._get_sp_settings(sso_config)

        # Generate unique request ID
        request_id = f"_geonl_{secrets.token_hex(16)}"

        # Build request data (minimal, since we're just creating the request)
        request_data = self._prepare_request_data({
            "is_https": True,
            "host": "localhost",
            "path": "/",
        })

        try:
            auth = OneLogin_Saml2_Auth(request_data, sp_settings)
            redirect_url = auth.login(
                return_to=relay_state,
                force_authn=force_authn,
            )

            return SAMLAuthRequest(
                request_id=request_id,
                redirect_url=redirect_url,
                relay_state=relay_state,
            )
        except Exception as e:
            logger.error(f"Failed to create SAML AuthnRequest: {e}")
            raise ValueError(f"Failed to create SAML authentication request: {e}")

    async def process_saml_response(
        self,
        db: AsyncSession,
        sso_config: SSOConfiguration,
        saml_response: str,
        relay_state: str | None,
        request_info: dict[str, Any],
    ) -> SAMLAuthResponse:
        """
        Process and validate SAML Response from IdP.

        Performs:
        1. XML signature validation
        2. Certificate validation
        3. Assertion time validation
        4. Audience restriction check
        5. Replay attack prevention (assertion ID)
        6. User identity extraction

        Args:
            db: Database session
            sso_config: SSO configuration
            saml_response: Base64-encoded SAML Response
            relay_state: RelayState from callback
            request_info: Request metadata (host, path, etc.)

        Returns:
            SAMLAuthResponse with user identity or error
        """
        sp_settings = self._get_sp_settings(sso_config)

        # Prepare request data for python3-saml
        request_data = self._prepare_request_data(request_info)
        request_data["post_data"]["SAMLResponse"] = saml_response
        if relay_state:
            request_data["post_data"]["RelayState"] = relay_state

        try:
            auth = OneLogin_Saml2_Auth(request_data, sp_settings)
            auth.process_response()

            errors = auth.get_errors()
            if errors:
                error_reason = auth.get_last_error_reason()
                logger.warning(f"SAML Response validation failed: {errors}, reason: {error_reason}")
                return SAMLAuthResponse(
                    success=False,
                    error=f"SAML validation failed: {', '.join(errors)}",
                    error_code="validation_failed",
                )

            if not auth.is_authenticated():
                logger.warning("SAML Response indicates user is not authenticated")
                return SAMLAuthResponse(
                    success=False,
                    error="Authentication failed",
                    error_code="not_authenticated",
                )

            # Get assertion ID for replay prevention
            assertion_id = self._extract_assertion_id(saml_response)
            if assertion_id:
                # Check for replay attack
                is_consumed = await self.config_service.is_assertion_consumed(
                    db, sso_config.id, assertion_id
                )
                if is_consumed:
                    logger.warning(f"SAML replay attack detected: assertion {assertion_id}")
                    return SAMLAuthResponse(
                        success=False,
                        error="This authentication response has already been used",
                        error_code="replay_attack",
                    )

            # Extract user attributes
            attributes = auth.get_attributes()
            name_id = auth.get_nameid()
            session_index = auth.get_session_index()

            # Parse user identity from SAML attributes
            user_identity = self._parse_user_identity(
                sso_config.provider,
                name_id,
                attributes,
            )

            # Validate email domain if restrictions exist
            if sso_config.allowed_domains:
                email_domain = user_identity.email.split("@")[1].lower()
                if email_domain not in [d.lower() for d in sso_config.allowed_domains]:
                    logger.warning(f"Domain mismatch: {email_domain} not in {sso_config.allowed_domains}")
                    return SAMLAuthResponse(
                        success=False,
                        error=f"Email domain '{email_domain}' is not allowed",
                        error_code="domain_mismatch",
                    )

            # Record assertion ID to prevent replay
            if assertion_id:
                # Set expiration to session expiry or 24 hours
                expires_at = datetime.now(UTC) + timedelta(hours=24)
                await self.config_service.record_assertion(
                    db, sso_config.id, assertion_id, expires_at
                )

            return SAMLAuthResponse(
                success=True,
                user_identity=user_identity,
                assertion_id=assertion_id,
                session_index=session_index,
                expires_at=datetime.now(UTC) + timedelta(hours=24),
            )

        except Exception as e:
            logger.exception(f"SAML Response processing error: {e}")
            return SAMLAuthResponse(
                success=False,
                error=f"Failed to process SAML response: {str(e)}",
                error_code="processing_error",
            )

    def _extract_assertion_id(self, saml_response_b64: str) -> str | None:
        """Extract assertion ID from SAML Response for replay prevention."""
        try:
            # Decode base64
            xml_bytes = base64.b64decode(saml_response_b64)

            # Parse XML
            root = ET.fromstring(xml_bytes)

            # Find Assertion element
            assertion = root.find(
                ".//saml:Assertion",
                self.SAML_NAMESPACES
            )
            if assertion is not None:
                return assertion.get("ID")

            return None
        except Exception as e:
            logger.warning(f"Failed to extract assertion ID: {e}")
            return None

    def _parse_user_identity(
        self,
        provider: str,
        name_id: str,
        attributes: dict[str, list[str]],
    ) -> SSOUserIdentity:
        """
        Parse SAML attributes into user identity.

        Different IdPs use different attribute names, so we need to
        handle provider-specific mappings.
        """
        # Helper to get first attribute value
        def get_attr(*keys: str) -> str | None:
            for key in keys:
                if key in attributes and attributes[key]:
                    return attributes[key][0]
            return None

        # Common attribute names across providers
        email = get_attr(
            "email",
            "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress",
            "urn:oid:0.9.2342.19200300.100.1.3",  # mail
            "mail",
        ) or name_id

        first_name = get_attr(
            "firstName",
            "first_name",
            "givenName",
            "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/givenname",
            "urn:oid:2.5.4.42",  # givenName
        )

        last_name = get_attr(
            "lastName",
            "last_name",
            "surname",
            "sn",
            "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/surname",
            "urn:oid:2.5.4.4",  # sn
        )

        display_name = get_attr(
            "displayName",
            "display_name",
            "name",
            "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name",
            "urn:oid:2.16.840.1.113730.3.1.241",  # displayName
        )

        username = get_attr(
            "username",
            "user_name",
            "uid",
            "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name",
            "urn:oid:0.9.2342.19200300.100.1.1",  # uid
        )

        # Groups (provider-specific)
        groups = None
        group_attr = get_attr(
            "groups",
            "memberOf",
            "http://schemas.microsoft.com/ws/2008/06/identity/claims/groups",
        )
        if group_attr:
            # Groups might be comma-separated or in multiple attributes
            if "groups" in attributes:
                groups = attributes["groups"]
            elif "memberOf" in attributes:
                groups = attributes["memberOf"]

        # Provider-specific ID (if available)
        idp_user_id = get_attr(
            "sub",
            "uid",
            "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier",
        ) or name_id

        return SSOUserIdentity(
            provider=SSOProvider(provider),
            idp_user_id=idp_user_id,
            email=email,
            username=username,
            first_name=first_name,
            last_name=last_name,
            display_name=display_name or f"{first_name or ''} {last_name or ''}".strip() or email.split("@")[0],
            groups=groups,
            raw_attributes={k: v for k, v in attributes.items()},
        )

    # =========================================================================
    # Single Logout
    # =========================================================================

    def create_logout_request(
        self,
        sso_config: SSOConfiguration,
        name_id: str,
        session_index: str | None = None,
    ) -> str:
        """
        Create SAML LogoutRequest URL.

        Args:
            sso_config: SSO configuration
            name_id: User's NameID from original assertion
            session_index: Optional session index from original assertion

        Returns:
            Redirect URL to IdP logout endpoint
        """
        sp_settings = self._get_sp_settings(sso_config)

        # Check if IdP supports SLO
        if not sp_settings["idp"].get("singleLogoutService"):
            raise ValueError("IdP does not support Single Logout")

        request_data = self._prepare_request_data({
            "is_https": True,
            "host": "localhost",
            "path": "/",
        })

        try:
            auth = OneLogin_Saml2_Auth(request_data, sp_settings)
            return auth.logout(
                name_id=name_id,
                session_index=session_index,
            )
        except Exception as e:
            logger.error(f"Failed to create SAML LogoutRequest: {e}")
            raise ValueError(f"Failed to create logout request: {e}")


# Singleton accessor
@lru_cache(maxsize=1)
def get_saml_service() -> SAMLService:
    """Get or create the SAML service singleton."""
    return SAMLService()
