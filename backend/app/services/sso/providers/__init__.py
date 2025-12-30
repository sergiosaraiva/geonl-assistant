"""
SSO Provider Adapters.

Provider-specific configurations and helpers for:
- Okta
- Azure AD (Microsoft Entra ID)
- Google Workspace
"""
from app.services.sso.providers.azure_ad import AzureADProvider
from app.services.sso.providers.google import GoogleProvider
from app.services.sso.providers.okta import OktaProvider

__all__ = [
    "OktaProvider",
    "AzureADProvider",
    "GoogleProvider",
]
