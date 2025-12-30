"""
Unit tests for JIT (Just-In-Time) Provisioning Service.

Tests:
- User creation from SSO identity
- User linking to existing accounts
- Workspace membership management
- Username generation and sanitization
"""
import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.collaboration import WorkspaceMember, WorkspaceRole
from app.models.sso import SSOConfiguration, SSOProtocol
from app.models.user import User
from app.schemas.sso import SSOProvider, SSOUserIdentity
from app.services.sso.provisioning_service import JITProvisioningService


@pytest.fixture
def provisioning_service():
    """Create provisioning service instance."""
    return JITProvisioningService()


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
def mock_sso_config():
    """Create mock SSO configuration."""
    config = MagicMock(spec=SSOConfiguration)
    config.id = uuid.uuid4()
    config.workspace_id = uuid.uuid4()
    config.provider = SSOProvider.OKTA.value
    config.protocol = SSOProtocol.OIDC.value
    config.jit_provisioning = True
    config.default_role = WorkspaceRole.EDITOR.value
    config.created_by = uuid.uuid4()
    config.allowed_domains = None
    return config


@pytest.fixture
def sample_identity():
    """Create sample SSO user identity."""
    return SSOUserIdentity(
        provider=SSOProvider.OKTA,
        idp_user_id="okta_user_12345",
        email="john.doe@company.com",
        username="johndoe",
        first_name="John",
        last_name="Doe",
        display_name="John Doe",
        groups=["engineering", "admins"],
        raw_attributes={
            "sub": "okta_user_12345",
            "email": "john.doe@company.com",
            "name": "John Doe",
        },
    )


class TestProvisionUser:
    """Tests for provision_user method."""

    @pytest.mark.asyncio
    async def test_provision_new_user_jit_enabled(
        self, provisioning_service, mock_db, mock_sso_config, sample_identity
    ):
        """Test provisioning creates new user when JIT is enabled."""
        # Mock no existing user
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        # Track added objects
        added_objects = []
        def track_add(obj):
            added_objects.append(obj)
        mock_db.add.side_effect = track_add

        user, is_new = await provisioning_service.provision_user(
            mock_db, mock_sso_config, sample_identity
        )

        # Should create user and workspace membership
        assert is_new is True
        assert len(added_objects) == 2  # User + WorkspaceMember

        # Verify user was created correctly
        new_user = added_objects[0]
        assert isinstance(new_user, User)
        assert new_user.email == "john.doe@company.com"
        assert new_user.sso_provider == SSOProvider.OKTA.value
        assert new_user.sso_user_id == "okta_user_12345"

        # Verify workspace membership
        membership = added_objects[1]
        assert isinstance(membership, WorkspaceMember)
        assert membership.workspace_id == mock_sso_config.workspace_id
        assert membership.role == WorkspaceRole.EDITOR.value

    @pytest.mark.asyncio
    async def test_provision_existing_user_links_sso(
        self, provisioning_service, mock_db, mock_sso_config, sample_identity
    ):
        """Test provisioning links SSO to existing user."""
        # Mock existing user found
        existing_user = MagicMock(spec=User)
        existing_user.id = uuid.uuid4()
        existing_user.email = "john.doe@company.com"
        existing_user.sso_provider = None
        existing_user.sso_user_id = None
        existing_user.username = "johndoe"

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.side_effect = [
            existing_user,  # First call: find user by email
            None,  # Second call: check workspace membership
        ]
        mock_db.execute.return_value = mock_result

        # Track added objects
        added_objects = []
        mock_db.add.side_effect = lambda obj: added_objects.append(obj)

        user, is_new = await provisioning_service.provision_user(
            mock_db, mock_sso_config, sample_identity
        )

        assert is_new is False
        assert user == existing_user

        # SSO should be linked
        assert existing_user.sso_provider == SSOProvider.OKTA.value
        assert existing_user.sso_user_id == "okta_user_12345"

    @pytest.mark.asyncio
    async def test_provision_jit_disabled_raises_error(
        self, provisioning_service, mock_db, mock_sso_config, sample_identity
    ):
        """Test provisioning raises error when JIT is disabled and user not found."""
        mock_sso_config.jit_provisioning = False

        # Mock no existing user
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        with pytest.raises(ValueError, match="not found and JIT provisioning is disabled"):
            await provisioning_service.provision_user(
                mock_db, mock_sso_config, sample_identity
            )


class TestFindUserBySSO:
    """Tests for find_user_by_sso_identity method."""

    @pytest.mark.asyncio
    async def test_find_user_found(self, provisioning_service, mock_db):
        """Test finding user by SSO identity."""
        existing_user = MagicMock(spec=User)
        existing_user.id = uuid.uuid4()

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing_user
        mock_db.execute.return_value = mock_result

        result = await provisioning_service.find_user_by_sso_identity(
            mock_db, "okta", "okta_user_123"
        )

        assert result == existing_user

    @pytest.mark.asyncio
    async def test_find_user_not_found(self, provisioning_service, mock_db):
        """Test finding non-existent SSO user returns None."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        result = await provisioning_service.find_user_by_sso_identity(
            mock_db, "okta", "nonexistent"
        )

        assert result is None


class TestUsernameGeneration:
    """Tests for username generation and sanitization."""

    def test_generate_username_from_username(self, provisioning_service):
        """Test username generation uses IdP username when available."""
        identity = SSOUserIdentity(
            provider=SSOProvider.OKTA,
            idp_user_id="123",
            email="user@example.com",
            username="preferred_username",
        )

        result = provisioning_service._generate_username(identity)
        assert result == "preferred_username"

    def test_generate_username_from_display_name(self, provisioning_service):
        """Test username generation falls back to display name."""
        identity = SSOUserIdentity(
            provider=SSOProvider.OKTA,
            idp_user_id="123",
            email="user@example.com",
            username=None,
            display_name="John Doe",
        )

        result = provisioning_service._generate_username(identity)
        assert result == "john_doe"

    def test_generate_username_from_email(self, provisioning_service):
        """Test username generation falls back to email prefix."""
        identity = SSOUserIdentity(
            provider=SSOProvider.OKTA,
            idp_user_id="123",
            email="john.doe@example.com",
            username=None,
            display_name=None,
        )

        result = provisioning_service._generate_username(identity)
        assert result == "johndoe"

    def test_sanitize_username_removes_special_chars(self, provisioning_service):
        """Test username sanitization removes special characters."""
        result = provisioning_service._sanitize_username("John O'Brien-Smith!")
        assert result == "john_obriensmith"

    def test_sanitize_username_handles_numbers_at_start(self, provisioning_service):
        """Test username sanitization handles starting with numbers."""
        result = provisioning_service._sanitize_username("123user")
        assert result == "user_123user"

    def test_sanitize_username_truncates_long_names(self, provisioning_service):
        """Test username sanitization truncates to 50 chars."""
        long_name = "a" * 100
        result = provisioning_service._sanitize_username(long_name)
        assert len(result) == 50

    def test_sanitize_username_handles_empty_string(self, provisioning_service):
        """Test username sanitization handles empty input."""
        result = provisioning_service._sanitize_username("")
        assert result == "user"

    def test_sanitize_username_handles_all_special_chars(self, provisioning_service):
        """Test username sanitization with only special characters."""
        result = provisioning_service._sanitize_username("!@#$%")
        assert result == "user"


class TestWorkspaceMembership:
    """Tests for workspace membership management."""

    @pytest.mark.asyncio
    async def test_add_to_workspace(self, provisioning_service, mock_db, mock_sso_config):
        """Test adding user to workspace."""
        user = MagicMock(spec=User)
        user.id = uuid.uuid4()
        user.email = "user@example.com"

        # Track added objects
        added_objects = []
        mock_db.add.side_effect = lambda obj: added_objects.append(obj)

        result = await provisioning_service._add_to_workspace(mock_db, user, mock_sso_config)

        assert len(added_objects) == 1
        membership = added_objects[0]
        assert isinstance(membership, WorkspaceMember)
        assert membership.workspace_id == mock_sso_config.workspace_id
        assert membership.user_id == user.id
        assert membership.role == mock_sso_config.default_role
        assert membership.accepted_at is not None  # Auto-accepted for SSO

    @pytest.mark.asyncio
    async def test_ensure_workspace_membership_already_member(
        self, provisioning_service, mock_db, mock_sso_config
    ):
        """Test ensure membership does nothing if already member."""
        user = MagicMock(spec=User)
        user.id = uuid.uuid4()

        # Mock existing membership found
        existing_member = MagicMock(spec=WorkspaceMember)
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing_member
        mock_db.execute.return_value = mock_result

        await provisioning_service._ensure_workspace_membership(
            mock_db, user, mock_sso_config
        )

        # Should not add new membership
        mock_db.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_deprovision_user_removes_membership(
        self, provisioning_service, mock_db
    ):
        """Test deprovisioning removes workspace membership."""
        user_id = uuid.uuid4()
        workspace_id = uuid.uuid4()

        # Mock membership found (not owner)
        member = MagicMock(spec=WorkspaceMember)
        member.role = WorkspaceRole.EDITOR.value

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = member
        mock_db.execute.return_value = mock_result

        result = await provisioning_service.deprovision_user(
            mock_db, user_id, workspace_id
        )

        assert result is True
        mock_db.delete.assert_called_once_with(member)

    @pytest.mark.asyncio
    async def test_deprovision_user_cannot_remove_owner(
        self, provisioning_service, mock_db
    ):
        """Test deprovisioning cannot remove workspace owner."""
        user_id = uuid.uuid4()
        workspace_id = uuid.uuid4()

        # Mock owner membership found
        member = MagicMock(spec=WorkspaceMember)
        member.role = WorkspaceRole.OWNER.value

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = member
        mock_db.execute.return_value = mock_result

        result = await provisioning_service.deprovision_user(
            mock_db, user_id, workspace_id
        )

        assert result is False
        mock_db.delete.assert_not_called()

    @pytest.mark.asyncio
    async def test_deprovision_user_not_member(self, provisioning_service, mock_db):
        """Test deprovisioning returns False if not member."""
        user_id = uuid.uuid4()
        workspace_id = uuid.uuid4()

        # Mock no membership found
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        result = await provisioning_service.deprovision_user(
            mock_db, user_id, workspace_id
        )

        assert result is False


class TestSSOMetadataUpdate:
    """Tests for SSO metadata updates."""

    @pytest.mark.asyncio
    async def test_update_user_from_identity(
        self, provisioning_service, mock_db, sample_identity
    ):
        """Test updating user metadata from SSO identity."""
        user = MagicMock(spec=User)
        user.sso_metadata = None

        await provisioning_service.update_user_from_identity(
            mock_db, user, sample_identity
        )

        # Should update metadata
        assert user.sso_metadata == sample_identity.raw_attributes
        mock_db.flush.assert_called_once()
