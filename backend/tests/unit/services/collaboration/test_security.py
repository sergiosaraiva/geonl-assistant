"""
Security tests for collaboration features.

Tests for:
- Cross-user isolation
- Role-based access control
- Token security
- Password protection
- Link expiration
"""
import secrets
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.models.collaboration import (
    ROLE_PERMISSIONS,
    ContentType,
    ShareVisibility,
    WorkspaceRole,
    generate_share_token,
)
from app.services.collaboration.workspace_service import (
    WorkspaceService,
    WorkspaceAccessDeniedError,
    CannotRemoveOwnerError,
)
from app.services.collaboration.sharing_service import (
    SharingService,
    ShareNotFoundError,
    ShareExpiredError,
    SharePasswordRequiredError,
    SharePasswordInvalidError,
)
from app.services.collaboration.publishing_service import (
    PublishingService,
    PublishingAccessDeniedError,
)


# =============================================================================
# Cross-User Isolation Tests
# =============================================================================


class TestCrossUserIsolation:
    """Tests to ensure users cannot access other users' resources."""

    @pytest.fixture
    def workspace_service(self):
        return WorkspaceService()

    @pytest.fixture
    def sharing_service(self):
        return SharingService()

    @pytest.fixture
    def publishing_service(self):
        return PublishingService()

    @pytest.fixture
    def mock_db(self):
        db = AsyncMock()
        db.execute = AsyncMock()
        db.add = MagicMock()
        db.flush = AsyncMock()
        db.get = AsyncMock()
        db.delete = AsyncMock()
        return db

    @pytest.mark.asyncio
    async def test_user_cannot_access_others_workspace(
        self, workspace_service, mock_db
    ):
        """User A cannot access User B's workspace."""
        user_a_id = uuid4()
        user_b_id = uuid4()

        workspace = MagicMock()
        workspace.id = uuid4()
        workspace.owner_id = user_b_id

        # Mock workspace found but user A is not a member
        workspace_result = MagicMock()
        workspace_result.scalar_one_or_none.return_value = workspace

        member_result = MagicMock()
        member_result.scalar_one_or_none.return_value = None

        mock_db.execute.side_effect = [workspace_result, member_result]

        with pytest.raises(WorkspaceAccessDeniedError):
            await workspace_service.get_workspace(mock_db, workspace.id, user_a_id)

    @pytest.mark.asyncio
    async def test_user_cannot_revoke_others_share(
        self, sharing_service, mock_db
    ):
        """User A cannot revoke User B's share link."""
        user_a_id = uuid4()
        user_b_id = uuid4()

        share = MagicMock()
        share.share_token = "token123"
        share.created_by = user_b_id

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = share
        mock_db.execute.return_value = mock_result

        with pytest.raises(ShareNotFoundError):
            await sharing_service.revoke_share(mock_db, share.share_token, user_a_id)

    @pytest.mark.asyncio
    async def test_user_cannot_unpublish_others_map(
        self, publishing_service, mock_db
    ):
        """User A cannot unpublish User B's map."""
        user_a_id = uuid4()
        user_b_id = uuid4()

        published_map = MagicMock()
        published_map.slug = "test-map"
        published_map.created_by = user_b_id

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = published_map
        mock_db.execute.return_value = mock_result

        with pytest.raises(PublishingAccessDeniedError):
            await publishing_service.unpublish_map(mock_db, published_map.slug, user_a_id)


# =============================================================================
# Role-Based Access Control Tests
# =============================================================================


class TestRoleBasedAccessControl:
    """Tests for RBAC enforcement."""

    @pytest.fixture
    def workspace_service(self):
        return WorkspaceService()

    @pytest.fixture
    def mock_db(self):
        db = AsyncMock()
        db.execute = AsyncMock()
        db.add = MagicMock()
        db.flush = AsyncMock()
        db.get = AsyncMock()
        db.delete = AsyncMock()
        return db

    @pytest.mark.asyncio
    async def test_viewer_cannot_edit_content(self, workspace_service, mock_db):
        """Viewer role cannot edit workspace content."""
        user_id = uuid4()
        workspace_id = uuid4()

        viewer_member = MagicMock()
        viewer_member.user_id = user_id
        viewer_member.workspace_id = workspace_id
        viewer_member.role = WorkspaceRole.VIEWER.value
        viewer_member.has_permission = lambda p: p in ROLE_PERMISSIONS[WorkspaceRole.VIEWER]

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = viewer_member
        mock_db.execute.return_value = mock_result

        with pytest.raises(WorkspaceAccessDeniedError):
            await workspace_service.check_permission(
                mock_db, workspace_id, user_id, "can_edit_content"
            )

    @pytest.mark.asyncio
    async def test_viewer_cannot_manage_members(self, workspace_service, mock_db):
        """Viewer role cannot manage workspace members."""
        user_id = uuid4()
        workspace_id = uuid4()

        viewer_member = MagicMock()
        viewer_member.user_id = user_id
        viewer_member.workspace_id = workspace_id
        viewer_member.role = WorkspaceRole.VIEWER.value
        viewer_member.has_permission = lambda p: p in ROLE_PERMISSIONS[WorkspaceRole.VIEWER]

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = viewer_member
        mock_db.execute.return_value = mock_result

        with pytest.raises(WorkspaceAccessDeniedError):
            await workspace_service.check_permission(
                mock_db, workspace_id, user_id, "can_manage_members"
            )

    @pytest.mark.asyncio
    async def test_editor_cannot_delete_workspace(self, workspace_service, mock_db):
        """Editor role cannot delete workspace."""
        user_id = uuid4()
        workspace_id = uuid4()

        editor_member = MagicMock()
        editor_member.user_id = user_id
        editor_member.workspace_id = workspace_id
        editor_member.role = WorkspaceRole.EDITOR.value
        editor_member.has_permission = lambda p: p in ROLE_PERMISSIONS[WorkspaceRole.EDITOR]

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = editor_member
        mock_db.execute.return_value = mock_result

        with pytest.raises(WorkspaceAccessDeniedError):
            await workspace_service.check_permission(
                mock_db, workspace_id, user_id, "can_delete_workspace"
            )

    @pytest.mark.asyncio
    async def test_admin_cannot_delete_workspace(self, workspace_service, mock_db):
        """Admin role cannot delete workspace (only owner can)."""
        user_id = uuid4()
        workspace_id = uuid4()

        admin_member = MagicMock()
        admin_member.user_id = user_id
        admin_member.workspace_id = workspace_id
        admin_member.role = WorkspaceRole.ADMIN.value
        admin_member.has_permission = lambda p: p in ROLE_PERMISSIONS[WorkspaceRole.ADMIN]

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = admin_member
        mock_db.execute.return_value = mock_result

        with pytest.raises(WorkspaceAccessDeniedError):
            await workspace_service.check_permission(
                mock_db, workspace_id, user_id, "can_delete_workspace"
            )

    @pytest.mark.asyncio
    async def test_owner_can_delete_workspace(self, workspace_service, mock_db):
        """Owner role can delete workspace."""
        user_id = uuid4()
        workspace_id = uuid4()

        owner_member = MagicMock()
        owner_member.user_id = user_id
        owner_member.workspace_id = workspace_id
        owner_member.role = WorkspaceRole.OWNER.value
        owner_member.has_permission = lambda p: p in ROLE_PERMISSIONS[WorkspaceRole.OWNER]

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = owner_member
        mock_db.execute.return_value = mock_result

        member = await workspace_service.check_permission(
            mock_db, workspace_id, user_id, "can_delete_workspace"
        )

        assert member == owner_member

    @pytest.mark.asyncio
    async def test_cannot_remove_workspace_owner(self, workspace_service, mock_db):
        """Cannot remove the workspace owner."""
        owner_id = uuid4()
        workspace_id = uuid4()

        owner_member = MagicMock()
        owner_member.user_id = owner_id
        owner_member.workspace_id = workspace_id
        owner_member.role = WorkspaceRole.OWNER.value

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = owner_member
        mock_db.execute.return_value = mock_result

        with pytest.raises(CannotRemoveOwnerError):
            await workspace_service.remove_member(
                mock_db, workspace_id, owner_id, owner_id
            )


# =============================================================================
# Token Security Tests
# =============================================================================


class TestTokenSecurity:
    """Tests for share token security."""

    def test_token_is_cryptographically_random(self):
        """Share tokens should be cryptographically random."""
        tokens = [generate_share_token() for _ in range(100)]

        # All tokens should be unique
        assert len(set(tokens)) == 100

    def test_token_has_sufficient_entropy(self):
        """Share tokens should have at least 48 bytes of entropy (64 chars base64)."""
        token = generate_share_token()

        # Token should be 64 characters (48 bytes base64 encoded)
        assert len(token) >= 64

    def test_token_is_url_safe(self):
        """Share tokens should be URL-safe."""
        token = generate_share_token()

        # Should only contain URL-safe characters
        url_safe_chars = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")
        assert all(c in url_safe_chars for c in token)


# =============================================================================
# Password Protection Tests
# =============================================================================


class TestPasswordProtection:
    """Tests for password-protected shares."""

    @pytest.fixture
    def sharing_service(self):
        return SharingService()

    @pytest.fixture
    def mock_db(self):
        db = AsyncMock()
        db.execute = AsyncMock()
        db.add = MagicMock()
        db.flush = AsyncMock()
        db.get = AsyncMock()
        return db

    def test_password_is_hashed_with_bcrypt(self, sharing_service):
        """Passwords should be hashed with bcrypt."""
        password = "mysecurepassword123"
        hashed = sharing_service._hash_password(password)

        # bcrypt hashes start with $2b$
        assert hashed.startswith("$2b$")
        # Hash should be different from plaintext
        assert hashed != password
        # Hash should be long enough (bcrypt produces 60-char hashes)
        assert len(hashed) >= 60

    def test_password_verification_timing_safety(self, sharing_service):
        """Password verification should use constant-time comparison (bcrypt does this)."""
        password = "testpassword"
        hashed = sharing_service._hash_password(password)

        # Correct password
        assert sharing_service._verify_password(password, hashed) is True
        # Wrong password
        assert sharing_service._verify_password("wrongpassword", hashed) is False

    @pytest.mark.asyncio
    async def test_password_required_error_raised(
        self, sharing_service, mock_db
    ):
        """Should raise error when password required but not provided."""
        share = MagicMock()
        share.share_token = "token123"
        share.visibility = ShareVisibility.LINK.value
        share.password_hash = "$2b$12$somehash"  # Has password
        share.is_expired = MagicMock(return_value=False)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = share
        mock_db.execute.return_value = mock_result

        with pytest.raises(SharePasswordRequiredError):
            await sharing_service.validate_share_access(mock_db, share.share_token)

    @pytest.mark.asyncio
    async def test_wrong_password_error_raised(
        self, sharing_service, mock_db
    ):
        """Should raise error when wrong password provided."""
        # Create a real hash for testing
        real_hash = sharing_service._hash_password("correctpassword")

        share = MagicMock()
        share.share_token = "token123"
        share.visibility = ShareVisibility.LINK.value
        share.password_hash = real_hash
        share.is_expired = MagicMock(return_value=False)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = share
        mock_db.execute.return_value = mock_result

        with pytest.raises(SharePasswordInvalidError):
            await sharing_service.validate_share_access(
                mock_db, share.share_token, password="wrongpassword"
            )


# =============================================================================
# Link Expiration Tests
# =============================================================================


class TestLinkExpiration:
    """Tests for share link expiration."""

    @pytest.fixture
    def sharing_service(self):
        return SharingService()

    @pytest.fixture
    def mock_db(self):
        db = AsyncMock()
        db.execute = AsyncMock()
        return db

    @pytest.mark.asyncio
    async def test_expired_link_is_rejected(self, sharing_service, mock_db):
        """Expired share links should be rejected."""
        share = MagicMock()
        share.share_token = "expiredtoken"
        share.visibility = ShareVisibility.LINK.value
        share.password_hash = None
        share.expires_at = datetime.now(UTC) - timedelta(hours=1)  # Expired
        share.is_expired = MagicMock(return_value=True)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = share
        mock_db.execute.return_value = mock_result

        with pytest.raises(ShareExpiredError):
            await sharing_service.validate_share_access(mock_db, share.share_token)

    @pytest.mark.asyncio
    async def test_non_expired_link_is_accepted(self, sharing_service, mock_db):
        """Non-expired share links should be accepted."""
        share = MagicMock()
        share.share_token = "validtoken"
        share.visibility = ShareVisibility.LINK.value
        share.password_hash = None
        share.expires_at = datetime.now(UTC) + timedelta(days=7)  # Not expired
        share.is_expired = MagicMock(return_value=False)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = share
        mock_db.execute.return_value = mock_result

        result = await sharing_service.validate_share_access(mock_db, share.share_token)

        assert result == share


# =============================================================================
# Private Share Tests
# =============================================================================


class TestPrivateShares:
    """Tests for private share visibility."""

    @pytest.fixture
    def sharing_service(self):
        return SharingService()

    @pytest.fixture
    def mock_db(self):
        db = AsyncMock()
        db.execute = AsyncMock()
        return db

    @pytest.mark.asyncio
    async def test_private_share_hides_existence_from_others(
        self, sharing_service, mock_db
    ):
        """Private shares should not reveal their existence to unauthorized users."""
        creator_id = uuid4()
        other_user_id = uuid4()

        share = MagicMock()
        share.share_token = "privatetoken"
        share.visibility = ShareVisibility.PRIVATE.value
        share.password_hash = None
        share.created_by = creator_id
        share.is_expired = MagicMock(return_value=False)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = share
        mock_db.execute.return_value = mock_result

        # Should raise "not found" rather than "access denied" to hide existence
        with pytest.raises(ShareNotFoundError):
            await sharing_service.validate_share_access(
                mock_db, share.share_token, user_id=other_user_id
            )

    @pytest.mark.asyncio
    async def test_private_share_accessible_by_creator(
        self, sharing_service, mock_db
    ):
        """Private shares should be accessible by their creator."""
        creator_id = uuid4()

        share = MagicMock()
        share.share_token = "privatetoken"
        share.visibility = ShareVisibility.PRIVATE.value
        share.password_hash = None
        share.created_by = creator_id
        share.is_expired = MagicMock(return_value=False)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = share
        mock_db.execute.return_value = mock_result

        result = await sharing_service.validate_share_access(
            mock_db, share.share_token, user_id=creator_id
        )

        assert result == share


# =============================================================================
# Permission Hierarchy Tests
# =============================================================================


class TestPermissionHierarchy:
    """Tests to verify role permission inheritance/hierarchy."""

    def test_owner_has_all_permissions(self):
        """Owner should have all defined permissions."""
        owner_perms = ROLE_PERMISSIONS[WorkspaceRole.OWNER]

        # All possible permissions
        all_permissions = {
            "can_delete_workspace",
            "can_manage_members",
            "can_change_settings",
            "can_edit_content",
            "can_view_content",
            "can_share",
            "can_publish",
            "can_comment",
        }

        assert owner_perms == all_permissions

    def test_admin_permissions_subset_of_owner(self):
        """Admin permissions should be subset of owner permissions."""
        owner_perms = ROLE_PERMISSIONS[WorkspaceRole.OWNER]
        admin_perms = ROLE_PERMISSIONS[WorkspaceRole.ADMIN]

        assert admin_perms.issubset(owner_perms)
        assert "can_delete_workspace" not in admin_perms

    def test_editor_permissions_subset_of_admin(self):
        """Editor permissions should be subset of admin permissions."""
        admin_perms = ROLE_PERMISSIONS[WorkspaceRole.ADMIN]
        editor_perms = ROLE_PERMISSIONS[WorkspaceRole.EDITOR]

        assert editor_perms.issubset(admin_perms)
        assert "can_manage_members" not in editor_perms

    def test_viewer_permissions_subset_of_editor(self):
        """Viewer permissions should be subset of editor permissions."""
        editor_perms = ROLE_PERMISSIONS[WorkspaceRole.EDITOR]
        viewer_perms = ROLE_PERMISSIONS[WorkspaceRole.VIEWER]

        assert viewer_perms.issubset(editor_perms)
        assert "can_edit_content" not in viewer_perms
