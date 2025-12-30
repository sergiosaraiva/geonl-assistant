"""
SSO/SAML Enterprise Authentication Services.

Provides SAML 2.0 and OpenID Connect (OIDC) authentication for enterprise
identity providers including Okta, Azure AD, and Google Workspace.
"""
from app.services.sso.config_service import SSOConfigService, get_sso_config_service
from app.services.sso.oidc_service import OIDCService, get_oidc_service
from app.services.sso.provisioning_service import JITProvisioningService, get_jit_provisioning_service
from app.services.sso.saml_service import SAMLService, get_saml_service
from app.services.sso.state_service import SSOStateService, get_sso_state_service

__all__ = [
    "SSOConfigService",
    "get_sso_config_service",
    "SAMLService",
    "get_saml_service",
    "OIDCService",
    "get_oidc_service",
    "JITProvisioningService",
    "get_jit_provisioning_service",
    "SSOStateService",
    "get_sso_state_service",
]
