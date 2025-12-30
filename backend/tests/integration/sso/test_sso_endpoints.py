"""
Integration tests for SSO API endpoints.

Tests:
- SSO status endpoint
- SSO configuration CRUD
- SAML initiation
- OIDC initiation
- Login audit endpoint
"""
import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from fastapi import status
from httpx import AsyncClient

from app.models.collaboration import WorkspaceMember, WorkspaceRole
from app.models.sso import SSOConfiguration, SSOProtocol
from app.models.user import User


@pytest.fixture
def sample_saml_certificate():
    """Sample SAML certificate in PEM format."""
    return """-----BEGIN CERTIFICATE-----
MIIDpDCCAoygAwIBAgIGAYwKQDXgMA0GCSqGSIb3DQEBCwUAMIGSMQswCQYDVQQG
EwJVUzETMBEGA1UECAwKQ2FsaWZvcm5pYTEWMBQGA1UEBwwNU2FuIEZyYW5jaXNj
bzENMAsGA1UECgwET2t0YTEUMBIGA1UECwwLU1NPUHJvdmlkZXIxEzARBgNVBAMM
CmRldi0xMjM0NTYxHDAaBgkqhkiG9w0BCQEWDWluZm9Ab2t0YS5jb20wHhcNMjQw
MTAxMDAwMDAwWhcNMzQwMTAxMDAwMDAwWjCBkjELMAkGA1UEBhMCVVMxEzARBgNV
BAgMCkNhbGlmb3JuaWExFjAUBgNVBAcMDVNhbiBGcmFuY2lzY28xDTALBgNVBAoM
BE9rdGExFDASBgNVBAsMC1NTT1Byb3ZpZGVyMRMwEQYDVQQDDApkZXYtMTIzNDU2
MRwwGgYJKoZIhvcNAQkBFg1pbmZvQG9rdGEuY29tMIIBIjANBgkqhkiG9w0BAQEF
AAOCAQ8AMIIBCgKCAQEA0Z3US
-----END CERTIFICATE-----"""


class TestSSOStatusEndpoint:
    """Tests for GET /api/v1/sso/status/{workspace_id}."""

    @pytest.mark.asyncio
    async def test_get_sso_status_no_config(
        self, client: AsyncClient, test_workspace_id: uuid.UUID
    ):
        """Test SSO status returns no SSO when not configured."""
        # This endpoint doesn't require auth
        response = await client.get(f"/api/v1/sso/status/{test_workspace_id}")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["has_sso"] is False
        assert data["sso_only"] is False
        assert data["providers"] == []

    @pytest.mark.asyncio
    async def test_get_sso_status_with_config(
        self,
        client: AsyncClient,
        test_workspace_id: uuid.UUID,
        create_sso_config,
    ):
        """Test SSO status returns configured providers."""
        # Create an SSO config
        await create_sso_config(
            workspace_id=test_workspace_id,
            provider="okta",
            protocol="saml",
        )

        response = await client.get(f"/api/v1/sso/status/{test_workspace_id}")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["has_sso"] is True
        assert "okta" in data["providers"]


class TestSSOConfigEndpoints:
    """Tests for SSO configuration CRUD endpoints."""

    @pytest.mark.asyncio
    async def test_list_configs_requires_auth(
        self, client: AsyncClient, test_workspace_id: uuid.UUID
    ):
        """Test listing configs requires authentication."""
        response = await client.get(f"/api/v1/sso/configs/{test_workspace_id}")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.asyncio
    async def test_list_configs_requires_admin_role(
        self,
        client: AsyncClient,
        test_workspace_id: uuid.UUID,
        viewer_auth_header: dict,
    ):
        """Test listing configs requires admin or owner role."""
        response = await client.get(
            f"/api/v1/sso/configs/{test_workspace_id}",
            headers=viewer_auth_header,
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    @pytest.mark.asyncio
    async def test_list_configs_success(
        self,
        client: AsyncClient,
        test_workspace_id: uuid.UUID,
        admin_auth_header: dict,
    ):
        """Test listing configs as admin."""
        response = await client.get(
            f"/api/v1/sso/configs/{test_workspace_id}",
            headers=admin_auth_header,
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "configs" in data
        assert "total" in data

    @pytest.mark.asyncio
    async def test_configure_saml_sso(
        self,
        client: AsyncClient,
        test_workspace_id: uuid.UUID,
        admin_auth_header: dict,
        sample_saml_certificate: str,
    ):
        """Test configuring SAML SSO."""
        config_data = {
            "provider": "okta",
            "display_name": "Okta SSO",
            "idp_entity_id": "http://www.okta.com/exk12345",
            "idp_sso_url": "https://dev-12345.okta.com/app/exk12345/sso/saml",
            "idp_certificate": sample_saml_certificate,
            "allowed_domains": ["company.com"],
            "sso_only": False,
            "jit_provisioning": True,
            "default_role": "editor",
        }

        response = await client.post(
            f"/api/v1/sso/configure/saml/{test_workspace_id}",
            json=config_data,
            headers=admin_auth_header,
        )

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["provider"] == "okta"
        assert data["protocol"] == "saml"
        assert data["display_name"] == "Okta SSO"
        assert data["is_active"] is True

    @pytest.mark.asyncio
    async def test_configure_saml_invalid_certificate(
        self,
        client: AsyncClient,
        test_workspace_id: uuid.UUID,
        admin_auth_header: dict,
    ):
        """Test SAML configuration rejects invalid certificate."""
        config_data = {
            "provider": "okta",
            "idp_entity_id": "http://www.okta.com/exk12345",
            "idp_sso_url": "https://dev-12345.okta.com/sso",
            "idp_certificate": "not a valid certificate",
        }

        response = await client.post(
            f"/api/v1/sso/configure/saml/{test_workspace_id}",
            json=config_data,
            headers=admin_auth_header,
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    @pytest.mark.asyncio
    async def test_configure_oidc_sso(
        self,
        client: AsyncClient,
        test_workspace_id: uuid.UUID,
        admin_auth_header: dict,
    ):
        """Test configuring OIDC SSO."""
        config_data = {
            "provider": "google",
            "display_name": "Google SSO",
            "client_id": "123456789.apps.googleusercontent.com",
            "client_secret": "GOCSPX-secret123",
            "issuer_url": "https://accounts.google.com",
            "scopes": ["openid", "email", "profile"],
            "allowed_domains": ["company.com"],
        }

        response = await client.post(
            f"/api/v1/sso/configure/oidc/{test_workspace_id}",
            json=config_data,
            headers=admin_auth_header,
        )

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["provider"] == "google"
        assert data["protocol"] == "oidc"

    @pytest.mark.asyncio
    async def test_configure_duplicate_provider(
        self,
        client: AsyncClient,
        test_workspace_id: uuid.UUID,
        admin_auth_header: dict,
        create_sso_config,
    ):
        """Test configuring duplicate provider fails."""
        # Create existing config
        await create_sso_config(
            workspace_id=test_workspace_id,
            provider="google",
            protocol="oidc",
        )

        config_data = {
            "provider": "google",
            "client_id": "another_client",
            "client_secret": "another_secret",
        }

        response = await client.post(
            f"/api/v1/sso/configure/oidc/{test_workspace_id}",
            json=config_data,
            headers=admin_auth_header,
        )

        assert response.status_code == status.HTTP_409_CONFLICT

    @pytest.mark.asyncio
    async def test_delete_sso_config(
        self,
        client: AsyncClient,
        admin_auth_header: dict,
        create_sso_config,
        test_workspace_id: uuid.UUID,
    ):
        """Test deleting SSO configuration."""
        config = await create_sso_config(
            workspace_id=test_workspace_id,
            provider="okta",
            protocol="saml",
        )

        response = await client.delete(
            f"/api/v1/sso/configure/{config.id}",
            headers=admin_auth_header,
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT


class TestSAMLEndpoints:
    """Tests for SAML authentication endpoints."""

    @pytest.mark.asyncio
    async def test_get_saml_metadata_not_configured(
        self, client: AsyncClient, test_workspace_id: uuid.UUID
    ):
        """Test SAML metadata returns 404 when not configured."""
        response = await client.get(
            f"/api/v1/sso/saml/metadata/{test_workspace_id}",
            params={"provider": "okta"},
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    @pytest.mark.asyncio
    async def test_get_saml_metadata_configured(
        self,
        client: AsyncClient,
        test_workspace_id: uuid.UUID,
        create_sso_config,
    ):
        """Test SAML metadata returns XML when configured."""
        await create_sso_config(
            workspace_id=test_workspace_id,
            provider="okta",
            protocol="saml",
        )

        response = await client.get(
            f"/api/v1/sso/saml/metadata/{test_workspace_id}",
            params={"provider": "okta"},
        )

        assert response.status_code == status.HTTP_200_OK
        assert "application/xml" in response.headers.get("content-type", "")

    @pytest.mark.asyncio
    async def test_initiate_saml_login_not_configured(
        self, client: AsyncClient, test_workspace_id: uuid.UUID
    ):
        """Test SAML initiation returns 404 when not configured."""
        response = await client.post(
            "/api/v1/sso/saml/initiate",
            json={"workspace_id": str(test_workspace_id)},
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    @pytest.mark.asyncio
    async def test_initiate_saml_login_success(
        self,
        client: AsyncClient,
        test_workspace_id: uuid.UUID,
        create_sso_config,
    ):
        """Test SAML initiation returns redirect URL."""
        await create_sso_config(
            workspace_id=test_workspace_id,
            provider="okta",
            protocol="saml",
        )

        response = await client.post(
            "/api/v1/sso/saml/initiate",
            json={
                "workspace_id": str(test_workspace_id),
                "return_url": "/dashboard",
            },
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "redirect_url" in data
        assert "request_id" in data


class TestOIDCEndpoints:
    """Tests for OIDC authentication endpoints."""

    @pytest.mark.asyncio
    async def test_initiate_oidc_login_not_configured(
        self, client: AsyncClient, test_workspace_id: uuid.UUID
    ):
        """Test OIDC initiation returns 404 when not configured."""
        response = await client.post(
            "/api/v1/sso/oidc/initiate",
            json={"workspace_id": str(test_workspace_id)},
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    @pytest.mark.asyncio
    async def test_initiate_oidc_login_success(
        self,
        client: AsyncClient,
        test_workspace_id: uuid.UUID,
        create_sso_config,
    ):
        """Test OIDC initiation returns authorization URL."""
        await create_sso_config(
            workspace_id=test_workspace_id,
            provider="google",
            protocol="oidc",
        )

        response = await client.post(
            "/api/v1/sso/oidc/initiate",
            json={
                "workspace_id": str(test_workspace_id),
                "return_url": "/dashboard",
            },
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "redirect_url" in data
        assert "state" in data
        assert "nonce" in data

    @pytest.mark.asyncio
    async def test_oidc_callback_invalid_state(
        self,
        client: AsyncClient,
        test_workspace_id: uuid.UUID,
    ):
        """Test OIDC callback rejects invalid state."""
        response = await client.get(
            f"/api/v1/sso/oidc/callback/{test_workspace_id}",
            params={
                "code": "auth_code_123",
                "state": "invalid_state",
            },
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["success"] is False
        assert "state" in data["error"].lower()


class TestLoginAuditEndpoint:
    """Tests for login audit endpoint."""

    @pytest.mark.asyncio
    async def test_get_login_attempts_requires_admin(
        self,
        client: AsyncClient,
        viewer_auth_header: dict,
        create_sso_config,
        test_workspace_id: uuid.UUID,
    ):
        """Test login audit requires admin role."""
        config = await create_sso_config(
            workspace_id=test_workspace_id,
            provider="okta",
            protocol="saml",
        )

        response = await client.get(
            f"/api/v1/sso/audit/{config.id}",
            headers=viewer_auth_header,
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    @pytest.mark.asyncio
    async def test_get_login_attempts_success(
        self,
        client: AsyncClient,
        admin_auth_header: dict,
        create_sso_config,
        test_workspace_id: uuid.UUID,
    ):
        """Test login audit returns attempts."""
        config = await create_sso_config(
            workspace_id=test_workspace_id,
            provider="okta",
            protocol="saml",
        )

        response = await client.get(
            f"/api/v1/sso/audit/{config.id}",
            headers=admin_auth_header,
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "attempts" in data
        assert "total" in data
        assert "page" in data


class TestRateLimiting:
    """Tests for SSO endpoint rate limiting."""

    @pytest.mark.asyncio
    async def test_saml_initiate_rate_limited(
        self,
        client: AsyncClient,
        test_workspace_id: uuid.UUID,
        create_sso_config,
    ):
        """Test SAML initiation is rate limited."""
        await create_sso_config(
            workspace_id=test_workspace_id,
            provider="okta",
            protocol="saml",
        )

        # Make multiple requests quickly
        responses = []
        for _ in range(15):
            response = await client.post(
                "/api/v1/sso/saml/initiate",
                json={"workspace_id": str(test_workspace_id)},
            )
            responses.append(response.status_code)

        # Should have some rate limited responses
        assert status.HTTP_429_TOO_MANY_REQUESTS in responses


# =============================================================================
# Fixtures for integration tests
# =============================================================================


@pytest_asyncio.fixture
async def test_workspace_id(db_session, test_user) -> uuid.UUID:
    """Create test workspace and return its ID."""
    from app.models.collaboration import Workspace

    workspace = Workspace(
        name="Test Workspace",
        description="Test workspace for SSO",
        owner_id=test_user.id,  # Use actual test user
        settings={},
    )
    db_session.add(workspace)
    await db_session.flush()
    return workspace.id


@pytest_asyncio.fixture
async def create_sso_config(db_session, test_user):
    """Factory fixture to create SSO configurations."""
    from app.models.sso import SSOConfiguration, SSOProtocol
    from app.services.sso.config_service import SSOConfigService

    config_service = SSOConfigService()

    async def _create(
        workspace_id: uuid.UUID,
        provider: str = "okta",
        protocol: str = "saml",
        created_by: uuid.UUID | None = None,
    ) -> SSOConfiguration:
        config_data = {
            "idp_entity_id": "http://www.okta.com/exk12345",
            "idp_sso_url": "https://dev-12345.okta.com/sso",
            "client_id": "test_client_id",
            "issuer_url": "https://accounts.google.com",
        }

        sso_config = SSOConfiguration(
            workspace_id=workspace_id,
            provider=provider,
            protocol=protocol,
            display_name=f"{provider.title()} SSO",
            config=config_data,
            encrypted_secrets=config_service.encrypt_secrets({"client_secret": "test"}),
            is_active=True,
            created_by=created_by or test_user.id,
        )
        db_session.add(sso_config)
        await db_session.flush()
        return sso_config

    return _create


@pytest.fixture
def viewer_auth_header(test_user_viewer) -> dict:
    """Auth header for viewer role user."""
    from app.core.security import create_access_token
    token = create_access_token(str(test_user_viewer.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_auth_header(test_user_admin) -> dict:
    """Auth header for admin role user."""
    from app.core.security import create_access_token
    token = create_access_token(str(test_user_admin.id))
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def test_user_viewer(db_session, test_workspace_id) -> User:
    """Create test user with viewer role."""
    suffix = str(uuid.uuid4())[:8]
    user = User(
        email=f"viewer_{suffix}@test.com",
        username=f"viewer_{suffix}",
        hashed_password="$2b$12$test",
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()

    membership = WorkspaceMember(
        workspace_id=test_workspace_id,
        user_id=user.id,
        role=WorkspaceRole.VIEWER.value,
    )
    db_session.add(membership)
    await db_session.flush()

    return user


@pytest_asyncio.fixture
async def test_user_admin(db_session, test_workspace_id) -> User:
    """Create test user with admin role."""
    suffix = str(uuid.uuid4())[:8]
    user = User(
        email=f"admin_{suffix}@test.com",
        username=f"admin_{suffix}",
        hashed_password="$2b$12$test",
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()

    membership = WorkspaceMember(
        workspace_id=test_workspace_id,
        user_id=user.id,
        role=WorkspaceRole.ADMIN.value,
    )
    db_session.add(membership)
    await db_session.flush()

    return user
