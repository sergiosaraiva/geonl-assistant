"""
Unit tests for SSO Provider Adapters.

Tests:
- Okta endpoint generation
- Azure AD endpoint generation
- Google endpoint generation
- Provider-specific configurations
"""
import pytest

from app.services.sso.providers import AzureADProvider, GoogleProvider, OktaProvider


class TestOktaProvider:
    """Tests for Okta provider adapter."""

    def test_init_with_domain_only(self):
        """Test initialization with just domain."""
        provider = OktaProvider("dev-12345.okta.com")
        assert provider.domain == "https://dev-12345.okta.com"
        assert provider.authorization_server_id == "default"

    def test_init_with_https_domain(self):
        """Test initialization with https:// prefix."""
        provider = OktaProvider("https://dev-12345.okta.com")
        assert provider.domain == "https://dev-12345.okta.com"

    def test_init_with_custom_auth_server(self):
        """Test initialization with custom authorization server."""
        provider = OktaProvider("dev-12345.okta.com", "custom_server")
        assert provider.authorization_server_id == "custom_server"

    def test_base_url(self):
        """Test base URL generation."""
        provider = OktaProvider("dev-12345.okta.com")
        assert provider.base_url == "https://dev-12345.okta.com/oauth2/default"

    def test_get_endpoints(self):
        """Test endpoint generation."""
        provider = OktaProvider("dev-12345.okta.com")
        endpoints = provider.get_endpoints()

        assert endpoints.issuer == "https://dev-12345.okta.com/oauth2/default"
        assert endpoints.authorization_url == "https://dev-12345.okta.com/oauth2/default/v1/authorize"
        assert endpoints.token_url == "https://dev-12345.okta.com/oauth2/default/v1/token"
        assert endpoints.userinfo_url == "https://dev-12345.okta.com/oauth2/default/v1/userinfo"
        assert endpoints.jwks_url == "https://dev-12345.okta.com/oauth2/default/v1/keys"
        assert endpoints.logout_url == "https://dev-12345.okta.com/oauth2/default/v1/logout"

    def test_get_discovery_url(self):
        """Test OpenID Connect discovery URL."""
        provider = OktaProvider("dev-12345.okta.com")
        assert provider.get_discovery_url() == "https://dev-12345.okta.com/oauth2/default/.well-known/openid-configuration"

    def test_get_saml_metadata_url(self):
        """Test SAML metadata URL generation."""
        provider = OktaProvider("dev-12345.okta.com")
        url = provider.get_saml_metadata_url("exk123abc")
        assert url == "https://dev-12345.okta.com/app/exk123abc/sso/saml/metadata"

    def test_get_default_scopes(self):
        """Test default scopes."""
        scopes = OktaProvider.get_default_scopes()
        assert "openid" in scopes
        assert "email" in scopes
        assert "profile" in scopes
        assert "groups" in scopes

    def test_get_oidc_config(self):
        """Test OIDC configuration generation."""
        provider = OktaProvider("dev-12345.okta.com")
        config = provider.get_oidc_config(
            client_id="client123",
            client_secret="secret456",
        )

        assert config["client_id"] == "client123"
        assert config["client_secret"] == "secret456"
        assert config["issuer_url"] == "https://dev-12345.okta.com/oauth2/default"
        assert "openid" in config["scopes"]


class TestAzureADProvider:
    """Tests for Azure AD provider adapter."""

    def test_init_with_tenant_id(self):
        """Test initialization with tenant ID."""
        provider = AzureADProvider("12345678-1234-1234-1234-123456789012")
        assert provider.tenant_id == "12345678-1234-1234-1234-123456789012"

    def test_init_with_common_tenant(self):
        """Test initialization with 'common' tenant."""
        provider = AzureADProvider("common")
        assert provider.tenant_id == "common"

    def test_authority_url(self):
        """Test authority URL generation."""
        provider = AzureADProvider("tenant123")
        assert provider.authority == "https://login.microsoftonline.com/tenant123"
        assert provider.v2_authority == "https://login.microsoftonline.com/tenant123/v2.0"

    def test_get_endpoints(self):
        """Test endpoint generation."""
        provider = AzureADProvider("tenant123")
        endpoints = provider.get_endpoints()

        assert endpoints.issuer == "https://login.microsoftonline.com/tenant123/v2.0"
        assert endpoints.authorization_url == "https://login.microsoftonline.com/tenant123/oauth2/v2.0/authorize"
        assert endpoints.token_url == "https://login.microsoftonline.com/tenant123/oauth2/v2.0/token"
        assert endpoints.userinfo_url == "https://graph.microsoft.com/oidc/userinfo"
        assert endpoints.jwks_url == "https://login.microsoftonline.com/tenant123/discovery/v2.0/keys"
        assert endpoints.logout_url == "https://login.microsoftonline.com/tenant123/oauth2/v2.0/logout"

    def test_get_discovery_url(self):
        """Test OpenID Connect discovery URL."""
        provider = AzureADProvider("tenant123")
        assert provider.get_discovery_url() == "https://login.microsoftonline.com/tenant123/v2.0/.well-known/openid-configuration"

    def test_get_default_scopes(self):
        """Test default scopes include Graph API."""
        scopes = AzureADProvider.get_default_scopes()
        assert "openid" in scopes
        assert "email" in scopes
        assert "profile" in scopes
        assert "User.Read" in scopes  # Graph API scope

    def test_get_graph_userinfo_url(self):
        """Test Microsoft Graph userinfo URL."""
        url = AzureADProvider.get_graph_userinfo_url()
        assert url == "https://graph.microsoft.com/v1.0/me"

    def test_get_oidc_config(self):
        """Test OIDC configuration generation."""
        provider = AzureADProvider("tenant123")
        config = provider.get_oidc_config(
            client_id="app_client_id",
            client_secret="app_secret",
        )

        assert config["client_id"] == "app_client_id"
        assert config["client_secret"] == "app_secret"
        assert config["tenant_id"] == "tenant123"
        assert "User.Read" in config["scopes"]


class TestGoogleProvider:
    """Tests for Google provider adapter."""

    def test_init_without_hd(self):
        """Test initialization without hosted domain."""
        provider = GoogleProvider()
        assert provider.hd is None

    def test_init_with_hd(self):
        """Test initialization with hosted domain."""
        provider = GoogleProvider(hd="company.com")
        assert provider.hd == "company.com"

    def test_get_endpoints_static(self):
        """Test that Google endpoints are static."""
        provider = GoogleProvider()
        endpoints = provider.get_endpoints()

        assert endpoints.issuer == "https://accounts.google.com"
        assert endpoints.authorization_url == "https://accounts.google.com/o/oauth2/v2/auth"
        assert endpoints.token_url == "https://oauth2.googleapis.com/token"
        assert endpoints.userinfo_url == "https://openidconnect.googleapis.com/v1/userinfo"
        assert endpoints.jwks_url == "https://www.googleapis.com/oauth2/v3/certs"
        assert endpoints.revoke_url == "https://oauth2.googleapis.com/revoke"

    def test_get_discovery_url(self):
        """Test OpenID Connect discovery URL."""
        provider = GoogleProvider()
        assert provider.get_discovery_url() == "https://accounts.google.com/.well-known/openid-configuration"

    def test_get_default_scopes(self):
        """Test default scopes."""
        scopes = GoogleProvider.get_default_scopes()
        assert scopes == ["openid", "email", "profile"]

    def test_get_authorization_params_no_hd(self):
        """Test authorization params without hd."""
        provider = GoogleProvider()
        params = provider.get_authorization_params()
        assert "hd" not in params

    def test_get_authorization_params_with_hd(self):
        """Test authorization params with hd restriction."""
        provider = GoogleProvider(hd="company.com")
        params = provider.get_authorization_params()
        assert params["hd"] == "company.com"

    def test_get_oidc_config(self):
        """Test OIDC configuration generation."""
        provider = GoogleProvider(hd="company.com")
        config = provider.get_oidc_config(
            client_id="google_client_id",
            client_secret="google_secret",
        )

        assert config["client_id"] == "google_client_id"
        assert config["client_secret"] == "google_secret"
        assert config["hd"] == "company.com"
        assert config["issuer_url"] == "https://accounts.google.com"

    def test_parse_hosted_domain_personal_gmail(self):
        """Test hosted domain parsing for personal Gmail."""
        assert GoogleProvider.parse_hosted_domain("user@gmail.com") is None
        assert GoogleProvider.parse_hosted_domain("user@googlemail.com") is None

    def test_parse_hosted_domain_workspace(self):
        """Test hosted domain parsing for Workspace domain."""
        assert GoogleProvider.parse_hosted_domain("user@company.com") == "company.com"
        assert GoogleProvider.parse_hosted_domain("user@Example.ORG") == "example.org"

    def test_validate_hosted_domain_no_restriction(self):
        """Test domain validation without restriction."""
        provider = GoogleProvider()
        assert provider.validate_hosted_domain("user@gmail.com") is True
        assert provider.validate_hosted_domain("user@company.com") is True

    def test_validate_hosted_domain_with_restriction(self):
        """Test domain validation with restriction."""
        provider = GoogleProvider(hd="company.com")
        assert provider.validate_hosted_domain("user@company.com") is True
        assert provider.validate_hosted_domain("user@other.com") is False
        assert provider.validate_hosted_domain("user@gmail.com") is False

    def test_get_profile_picture_url(self):
        """Test profile picture URL sizing."""
        original = "https://lh3.googleusercontent.com/a/photo"
        sized = GoogleProvider.get_profile_picture_url(original, 200)
        assert sized == "https://lh3.googleusercontent.com/a/photo=s200"

    def test_get_profile_picture_url_existing_size(self):
        """Test profile picture URL with existing size param."""
        original = "https://lh3.googleusercontent.com/a/photo=s96"
        sized = GoogleProvider.get_profile_picture_url(original, 200)
        assert sized == "https://lh3.googleusercontent.com/a/photo=s200"

    def test_get_profile_picture_url_empty(self):
        """Test profile picture URL with empty input."""
        assert GoogleProvider.get_profile_picture_url("", 200) == ""
