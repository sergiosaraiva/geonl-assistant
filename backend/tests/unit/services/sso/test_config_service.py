"""
Unit tests for SSO Configuration Service.

Tests:
- Secret encryption/decryption
- SAML config CRUD
- OIDC config CRUD
- Assertion ID tracking (replay prevention)
- Login attempt logging
"""
import json
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.sso import SAMLAssertionID, SSOConfiguration, SSOLoginAttempt, SSOLoginStatus, SSOProtocol
from app.schemas.sso import (
    OIDCConfigCreate,
    SAMLConfigCreate,
    SSOProvider,
    WorkspaceRole,
)
from app.services.sso.config_service import SSOConfigService


@pytest.fixture
def config_service():
    """Create SSO config service instance."""
    return SSOConfigService()


@pytest.fixture
def mock_db():
    """Create mock database session."""
    db = AsyncMock()
    db.execute = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.refresh = AsyncMock()
    db.delete = AsyncMock()
    return db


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


class TestSecretEncryption:
    """Tests for secret encryption/decryption."""

    def test_encrypt_decrypt_roundtrip(self, config_service):
        """Test that encryption and decryption work correctly."""
        original = {"client_secret": "super_secret_value", "api_key": "12345"}

        encrypted = config_service.encrypt_secrets(original)

        # Encrypted should be different from original
        assert encrypted != json.dumps(original)

        decrypted = config_service.decrypt_secrets(encrypted)

        assert decrypted == original

    def test_encrypt_empty_dict(self, config_service):
        """Test encryption of empty dict."""
        encrypted = config_service.encrypt_secrets({})
        decrypted = config_service.decrypt_secrets(encrypted)
        assert decrypted == {}

    def test_encrypt_nested_data(self, config_service):
        """Test encryption of nested data structures."""
        original = {
            "credentials": {
                "username": "admin",
                "password": "secret123",
            },
            "tokens": ["token1", "token2"],
        }

        encrypted = config_service.encrypt_secrets(original)
        decrypted = config_service.decrypt_secrets(encrypted)

        assert decrypted == original

    def test_decrypt_invalid_data(self, config_service):
        """Test decryption of invalid data returns empty dict."""
        result = config_service.decrypt_secrets("invalid_encrypted_data")
        assert result == {}

    def test_encryption_is_deterministic_per_instance(self, config_service):
        """Test that same service instance produces consistent results."""
        data = {"key": "value"}

        encrypted1 = config_service.encrypt_secrets(data)
        encrypted2 = config_service.encrypt_secrets(data)

        # Fernet uses random IV, so encrypted values differ
        # But both should decrypt to same value
        assert config_service.decrypt_secrets(encrypted1) == data
        assert config_service.decrypt_secrets(encrypted2) == data


class TestSAMLConfigCRUD:
    """Tests for SAML configuration CRUD operations."""

    @pytest.fixture
    def saml_config_create(self, sample_saml_certificate):
        """Sample SAML config creation request."""
        return SAMLConfigCreate(
            provider=SSOProvider.OKTA,
            display_name="Okta SSO",
            idp_entity_id="http://www.okta.com/exk12345",
            idp_sso_url="https://dev-12345.okta.com/app/exk12345/sso/saml",
            idp_slo_url="https://dev-12345.okta.com/app/exk12345/slo/saml",
            idp_certificate=sample_saml_certificate,
            name_id_format="urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress",
            allowed_domains=["company.com", "subsidiary.com"],
            sso_only=False,
            jit_provisioning=True,
            default_role=WorkspaceRole.EDITOR,
        )

    @pytest.mark.asyncio
    async def test_create_saml_config(self, config_service, mock_db, saml_config_create):
        """Test creating SAML SSO configuration."""
        workspace_id = uuid.uuid4()
        user_id = uuid.uuid4()

        # Mock refresh to return the config with an ID
        async def mock_refresh(obj):
            obj.id = uuid.uuid4()

        mock_db.refresh = mock_refresh

        result = await config_service.create_saml_config(
            mock_db, workspace_id, user_id, saml_config_create
        )

        # Verify config was added to session
        mock_db.add.assert_called_once()
        mock_db.flush.assert_called_once()

        # Check the created config
        added_config = mock_db.add.call_args[0][0]
        assert isinstance(added_config, SSOConfiguration)
        assert added_config.workspace_id == workspace_id
        assert added_config.provider == SSOProvider.OKTA.value
        assert added_config.protocol == SSOProtocol.SAML.value
        assert added_config.display_name == "Okta SSO"
        assert added_config.config["idp_entity_id"] == "http://www.okta.com/exk12345"
        assert added_config.allowed_domains == ["company.com", "subsidiary.com"]
        assert added_config.jit_provisioning is True
        assert added_config.default_role == "editor"

        # Certificate should be encrypted
        assert added_config.encrypted_secrets is not None

    @pytest.mark.asyncio
    async def test_create_saml_config_encrypts_certificate(
        self, config_service, mock_db, saml_config_create, sample_saml_certificate
    ):
        """Test that SAML certificate is encrypted."""
        workspace_id = uuid.uuid4()
        user_id = uuid.uuid4()

        async def mock_refresh(obj):
            obj.id = uuid.uuid4()

        mock_db.refresh = mock_refresh

        await config_service.create_saml_config(
            mock_db, workspace_id, user_id, saml_config_create
        )

        added_config = mock_db.add.call_args[0][0]

        # Certificate should not be in plain config
        assert "idp_certificate" not in added_config.config

        # Certificate should be encrypted
        secrets = config_service.decrypt_secrets(added_config.encrypted_secrets)
        assert secrets["idp_certificate"] == sample_saml_certificate


class TestOIDCConfigCRUD:
    """Tests for OIDC configuration CRUD operations."""

    @pytest.fixture
    def oidc_config_create(self):
        """Sample OIDC config creation request."""
        return OIDCConfigCreate(
            provider=SSOProvider.GOOGLE,
            display_name="Google SSO",
            client_id="123456789.apps.googleusercontent.com",
            client_secret="GOCSPX-secret123",
            issuer_url="https://accounts.google.com",
            authorization_url="https://accounts.google.com/o/oauth2/v2/auth",
            token_url="https://oauth2.googleapis.com/token",
            userinfo_url="https://openidconnect.googleapis.com/v1/userinfo",
            jwks_url="https://www.googleapis.com/oauth2/v3/certs",
            scopes=["openid", "email", "profile"],
            allowed_domains=["company.com"],
            sso_only=True,
            jit_provisioning=True,
            default_role=WorkspaceRole.VIEWER,
        )

    @pytest.mark.asyncio
    async def test_create_oidc_config(self, config_service, mock_db, oidc_config_create):
        """Test creating OIDC SSO configuration."""
        workspace_id = uuid.uuid4()
        user_id = uuid.uuid4()

        async def mock_refresh(obj):
            obj.id = uuid.uuid4()

        mock_db.refresh = mock_refresh

        result = await config_service.create_oidc_config(
            mock_db, workspace_id, user_id, oidc_config_create
        )

        mock_db.add.assert_called_once()

        added_config = mock_db.add.call_args[0][0]
        assert isinstance(added_config, SSOConfiguration)
        assert added_config.protocol == SSOProtocol.OIDC.value
        assert added_config.provider == SSOProvider.GOOGLE.value
        assert added_config.config["client_id"] == "123456789.apps.googleusercontent.com"
        assert added_config.config["issuer_url"] == "https://accounts.google.com"
        assert added_config.sso_only is True

    @pytest.mark.asyncio
    async def test_create_oidc_config_encrypts_client_secret(
        self, config_service, mock_db, oidc_config_create
    ):
        """Test that OIDC client_secret is encrypted."""
        workspace_id = uuid.uuid4()
        user_id = uuid.uuid4()

        async def mock_refresh(obj):
            obj.id = uuid.uuid4()

        mock_db.refresh = mock_refresh

        await config_service.create_oidc_config(
            mock_db, workspace_id, user_id, oidc_config_create
        )

        added_config = mock_db.add.call_args[0][0]

        # Secret should not be in plain config
        assert "client_secret" not in added_config.config

        # Secret should be encrypted
        secrets = config_service.decrypt_secrets(added_config.encrypted_secrets)
        assert secrets["client_secret"] == "GOCSPX-secret123"


class TestDecryptedConfig:
    """Tests for get_decrypted_config method."""

    def test_get_decrypted_config_merges_secrets(self, config_service):
        """Test that decrypted config includes both config and secrets."""
        # Create mock SSO config
        mock_config = MagicMock(spec=SSOConfiguration)
        mock_config.config = {
            "client_id": "123",
            "issuer_url": "https://example.com",
        }
        mock_config.encrypted_secrets = config_service.encrypt_secrets({
            "client_secret": "secret456",
        })

        result = config_service.get_decrypted_config(mock_config)

        assert result["client_id"] == "123"
        assert result["issuer_url"] == "https://example.com"
        assert result["client_secret"] == "secret456"

    def test_get_decrypted_config_no_secrets(self, config_service):
        """Test config with no encrypted secrets."""
        mock_config = MagicMock(spec=SSOConfiguration)
        mock_config.config = {"client_id": "123"}
        mock_config.encrypted_secrets = None

        result = config_service.get_decrypted_config(mock_config)

        assert result == {"client_id": "123"}


class TestAssertionTracking:
    """Tests for SAML assertion ID tracking (replay prevention)."""

    @pytest.mark.asyncio
    async def test_is_assertion_consumed_false(self, config_service, mock_db):
        """Test checking unconsumed assertion returns False."""
        config_id = uuid.uuid4()

        # Mock no result found
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        result = await config_service.is_assertion_consumed(
            mock_db, config_id, "assertion_id_123"
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_is_assertion_consumed_true(self, config_service, mock_db):
        """Test checking consumed assertion returns True."""
        config_id = uuid.uuid4()

        # Mock result found
        mock_assertion = MagicMock(spec=SAMLAssertionID)
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_assertion
        mock_db.execute.return_value = mock_result

        result = await config_service.is_assertion_consumed(
            mock_db, config_id, "assertion_id_123"
        )

        assert result is True

    @pytest.mark.asyncio
    async def test_record_assertion(self, config_service, mock_db):
        """Test recording consumed assertion."""
        config_id = uuid.uuid4()
        expires_at = datetime.now(UTC) + timedelta(hours=24)

        result = await config_service.record_assertion(
            mock_db, config_id, "assertion_id_456", expires_at
        )

        mock_db.add.assert_called_once()
        added = mock_db.add.call_args[0][0]
        assert isinstance(added, SAMLAssertionID)
        assert added.assertion_id == "assertion_id_456"
        assert added.sso_config_id == config_id


class TestLoginAttemptLogging:
    """Tests for SSO login attempt logging."""

    @pytest.mark.asyncio
    async def test_log_login_attempt_success(self, config_service, mock_db):
        """Test logging successful login attempt."""
        config_id = uuid.uuid4()
        user_id = uuid.uuid4()

        # Mock SSO config for login count update
        mock_sso_config = MagicMock(spec=SSOConfiguration)
        mock_sso_config.login_count = 5
        mock_sso_config.last_login_at = None

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_sso_config
        mock_db.execute.return_value = mock_result

        await config_service.log_login_attempt(
            mock_db,
            config_id,
            status=SSOLoginStatus.SUCCESS,
            user_id=user_id,
            ip_address="192.168.1.1",
            user_agent="Mozilla/5.0",
            email="user@company.com",
            idp_user_id="idp_123",
        )

        # Should add login attempt
        assert mock_db.add.call_count >= 1
        added = mock_db.add.call_args_list[0][0][0]
        assert isinstance(added, SSOLoginAttempt)
        assert added.status == SSOLoginStatus.SUCCESS.value
        assert added.user_id == user_id
        assert added.ip_address == "192.168.1.1"

        # Should update login count on success
        assert mock_sso_config.login_count == 6
        assert mock_sso_config.last_login_at is not None

    @pytest.mark.asyncio
    async def test_log_login_attempt_failure(self, config_service, mock_db):
        """Test logging failed login attempt."""
        config_id = uuid.uuid4()

        # Mock no SSO config lookup needed for failures
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        await config_service.log_login_attempt(
            mock_db,
            config_id,
            status=SSOLoginStatus.FAILED_VALIDATION,
            error_message="Invalid SAML signature",
            ip_address="10.0.0.1",
        )

        mock_db.add.assert_called_once()
        added = mock_db.add.call_args[0][0]
        assert added.status == SSOLoginStatus.FAILED_VALIDATION.value
        assert added.error_message == "Invalid SAML signature"


class TestDomainValidation:
    """Tests for domain restriction validation in schemas."""

    def test_saml_config_normalizes_domains(self, sample_saml_certificate):
        """Test that domain list is normalized to lowercase."""
        config = SAMLConfigCreate(
            provider=SSOProvider.OKTA,
            idp_entity_id="http://example.com",
            idp_sso_url="https://example.com/sso",
            idp_certificate=sample_saml_certificate,
            allowed_domains=["COMPANY.COM", "  Subsidiary.com  ", ""],
        )

        assert config.allowed_domains == ["company.com", "subsidiary.com"]

    def test_saml_config_validates_certificate_format(self):
        """Test that invalid certificate format is rejected."""
        with pytest.raises(ValueError, match="PEM format"):
            SAMLConfigCreate(
                provider=SSOProvider.OKTA,
                idp_entity_id="http://example.com",
                idp_sso_url="https://example.com/sso",
                idp_certificate="not a valid certificate",
            )
