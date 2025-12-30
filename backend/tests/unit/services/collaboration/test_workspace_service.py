"""
Unit tests for app/services/collaboration/workspace_service.py - Workspace Service.
"""
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.models.collaboration import WorkspaceRole, ROLE_PERMISSIONS
from app.services.collaboration.workspace_service import (
    WorkspaceService,
    WorkspaceNotFoundError,
    WorkspaceAccessDeniedError,
    MemberNotFoundError,
    MemberAlreadyExistsError,
    CannotRemoveOwnerError,
    UserNotFoundError,
    get_workspace_service,
)


@pytest.fixture
def workspace_service():
    """Create a workspace service instance."""
    return WorkspaceService()


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    db = AsyncMock()
    db.execute = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.get = AsyncMock()
    db.delete = AsyncMock()
    return db


@pytest.fixture
def mock_user():
    """Create a mock user."""
    user = MagicMock()
    user.id = uuid4()
    user.email = "test@example.com"
    user.username = "testuser"
    return user


@pytest.fixture
def mock_user2():
    """Create a second mock user."""
    user = MagicMock()
    user.id = uuid4()
    user.email = "test2@example.com"
    user.username = "testuser2"
    return user


@pytest.fixture
def mock_workspace(mock_user):
    """Create a mock workspace."""
    workspace = MagicMock()
    workspace.id = uuid4()
    workspace.name = "Test Workspace"
    workspace.description = "A test workspace"
    workspace.owner_id = mock_user.id
    workspace.settings = {}
    workspace.created_at = datetime.now(UTC)
    workspace.updated_at = datetime.now(UTC)
    return workspace


@pytest.fixture
def mock_owner_member(mock_workspace, mock_user):
    """Create a mock owner member."""
    member = MagicMock()
    member.id = uuid4()
    member.workspace_id = mock_workspace.id
    member.user_id = mock_user.id
    member.role = WorkspaceRole.OWNER.value
    member.invited_by = mock_user.id
    member.invited_at = datetime.now(UTC)
    member.accepted_at = datetime.now(UTC)
    member.has_permission = lambda p: p in ROLE_PERMISSIONS[WorkspaceRole.OWNER]
    return member


@pytest.fixture
def mock_viewer_member(mock_workspace, mock_user2):
    """Create a mock viewer member."""
    member = MagicMock()
    member.id = uuid4()
    member.workspace_id = mock_workspace.id
    member.user_id = mock_user2.id
    member.role = WorkspaceRole.VIEWER.value
    member.invited_by = None
    member.invited_at = datetime.now(UTC)
    member.accepted_at = datetime.now(UTC)
    member.has_permission = lambda p: p in ROLE_PERMISSIONS[WorkspaceRole.VIEWER]
    return member


class TestWorkspaceServiceCreateWorkspace:
    """Tests for create_workspace method."""

    @pytest.mark.asyncio
    async def test_create_workspace_success(self, workspace_service, mock_db, mock_user):
        """Successfully create a workspace."""
        workspace = await workspace_service.create_workspace(
            db=mock_db,
            owner_id=mock_user.id,
            name="My Workspace",
            description="My description",
            settings={"key": "value"},
        )

        assert mock_db.add.call_count == 2  # workspace + owner member
        assert mock_db.flush.call_count == 2

    @pytest.mark.asyncio
    async def test_create_workspace_without_description(self, workspace_service, mock_db, mock_user):
        """Create workspace without description."""
        workspace = await workspace_service.create_workspace(
            db=mock_db,
            owner_id=mock_user.id,
            name="My Workspace",
        )

        assert mock_db.add.called
        assert mock_db.flush.called

    @pytest.mark.asyncio
    async def test_create_workspace_default_settings(self, workspace_service, mock_db, mock_user):
        """Create workspace with default empty settings."""
        workspace = await workspace_service.create_workspace(
            db=mock_db,
            owner_id=mock_user.id,
            name="My Workspace",
        )

        assert mock_db.add.called


class TestWorkspaceServiceGetWorkspace:
    """Tests for get_workspace method."""

    @pytest.mark.asyncio
    async def test_get_workspace_success(self, workspace_service, mock_db, mock_workspace):
        """Successfully get a workspace."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_workspace
        mock_db.execute.return_value = mock_result

        workspace = await workspace_service.get_workspace(mock_db, mock_workspace.id)

        assert workspace == mock_workspace

    @pytest.mark.asyncio
    async def test_get_workspace_not_found(self, workspace_service, mock_db):
        """Raise error when workspace not found."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        with pytest.raises(WorkspaceNotFoundError):
            await workspace_service.get_workspace(mock_db, uuid4())

    @pytest.mark.asyncio
    async def test_get_workspace_with_access_check(
        self, workspace_service, mock_db, mock_workspace, mock_owner_member
    ):
        """Get workspace with user access check."""
        workspace_result = MagicMock()
        workspace_result.scalar_one_or_none.return_value = mock_workspace

        member_result = MagicMock()
        member_result.scalar_one_or_none.return_value = mock_owner_member

        mock_db.execute.side_effect = [workspace_result, member_result]

        workspace = await workspace_service.get_workspace(
            mock_db, mock_workspace.id, mock_owner_member.user_id
        )

        assert workspace == mock_workspace

    @pytest.mark.asyncio
    async def test_get_workspace_access_denied(
        self, workspace_service, mock_db, mock_workspace
    ):
        """Raise error when user doesn't have access."""
        workspace_result = MagicMock()
        workspace_result.scalar_one_or_none.return_value = mock_workspace

        member_result = MagicMock()
        member_result.scalar_one_or_none.return_value = None

        mock_db.execute.side_effect = [workspace_result, member_result]

        with pytest.raises(WorkspaceAccessDeniedError):
            await workspace_service.get_workspace(mock_db, mock_workspace.id, uuid4())


class TestWorkspaceServiceListUserWorkspaces:
    """Tests for list_user_workspaces method."""

    @pytest.mark.asyncio
    async def test_list_user_workspaces(self, workspace_service, mock_db, mock_user, mock_workspace):
        """List workspaces user is a member of."""
        mock_workspaces = [mock_workspace]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_workspaces

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.execute.side_effect = [count_mock, mock_result]

        workspaces, total = await workspace_service.list_user_workspaces(
            mock_db, mock_user.id
        )

        assert len(workspaces) == 1
        assert total == 1

    @pytest.mark.asyncio
    async def test_list_user_workspaces_pagination(
        self, workspace_service, mock_db, mock_user
    ):
        """Test pagination for workspace listing."""
        mock_workspaces = [MagicMock(), MagicMock()]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_workspaces

        count_mock = MagicMock()
        count_mock.scalar.return_value = 10

        mock_db.execute.side_effect = [count_mock, mock_result]

        workspaces, total = await workspace_service.list_user_workspaces(
            mock_db, mock_user.id, limit=2, offset=0
        )

        assert len(workspaces) == 2
        assert total == 10

    @pytest.mark.asyncio
    async def test_list_user_workspaces_empty(self, workspace_service, mock_db, mock_user):
        """List returns empty when user has no workspaces."""
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []

        count_mock = MagicMock()
        count_mock.scalar.return_value = 0

        mock_db.execute.side_effect = [count_mock, mock_result]

        workspaces, total = await workspace_service.list_user_workspaces(
            mock_db, mock_user.id
        )

        assert len(workspaces) == 0
        assert total == 0


class TestWorkspaceServiceUpdateWorkspace:
    """Tests for update_workspace method."""

    @pytest.mark.asyncio
    async def test_update_workspace_name(
        self, workspace_service, mock_db, mock_workspace, mock_owner_member
    ):
        """Update workspace name."""
        workspace_result = MagicMock()
        workspace_result.scalar_one_or_none.return_value = mock_workspace

        member_result = MagicMock()
        member_result.scalar_one_or_none.return_value = mock_owner_member

        mock_db.execute.side_effect = [workspace_result, member_result]

        updated = await workspace_service.update_workspace(
            mock_db,
            workspace_id=mock_workspace.id,
            user_id=mock_owner_member.user_id,
            name="New Name",
        )

        assert updated.name == "New Name"
        assert mock_db.flush.called

    @pytest.mark.asyncio
    async def test_update_workspace_permission_denied(
        self, workspace_service, mock_db, mock_workspace, mock_viewer_member
    ):
        """Viewer cannot update workspace settings."""
        workspace_result = MagicMock()
        workspace_result.scalar_one_or_none.return_value = mock_workspace

        member_result = MagicMock()
        member_result.scalar_one_or_none.return_value = mock_viewer_member

        mock_db.execute.side_effect = [workspace_result, member_result]

        with pytest.raises(WorkspaceAccessDeniedError):
            await workspace_service.update_workspace(
                mock_db,
                workspace_id=mock_workspace.id,
                user_id=mock_viewer_member.user_id,
                name="New Name",
            )


class TestWorkspaceServiceDeleteWorkspace:
    """Tests for delete_workspace method."""

    @pytest.mark.asyncio
    async def test_delete_workspace_by_owner(
        self, workspace_service, mock_db, mock_workspace, mock_owner_member
    ):
        """Owner can delete workspace."""
        workspace_result = MagicMock()
        workspace_result.scalar_one_or_none.return_value = mock_workspace

        member_result = MagicMock()
        member_result.scalar_one_or_none.return_value = mock_owner_member

        mock_db.execute.side_effect = [workspace_result, member_result]

        await workspace_service.delete_workspace(
            mock_db, mock_workspace.id, mock_owner_member.user_id
        )

        assert mock_db.delete.called
        assert mock_db.flush.called

    @pytest.mark.asyncio
    async def test_delete_workspace_permission_denied(
        self, workspace_service, mock_db, mock_workspace, mock_viewer_member
    ):
        """Non-owner cannot delete workspace."""
        workspace_result = MagicMock()
        workspace_result.scalar_one_or_none.return_value = mock_workspace

        member_result = MagicMock()
        member_result.scalar_one_or_none.return_value = mock_viewer_member

        mock_db.execute.side_effect = [workspace_result, member_result]

        with pytest.raises(WorkspaceAccessDeniedError):
            await workspace_service.delete_workspace(
                mock_db, mock_workspace.id, mock_viewer_member.user_id
            )


class TestWorkspaceServiceMemberManagement:
    """Tests for member management methods."""

    @pytest.mark.asyncio
    async def test_get_member_exists(
        self, workspace_service, mock_db, mock_workspace, mock_owner_member
    ):
        """Get existing member."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_owner_member
        mock_db.execute.return_value = mock_result

        member = await workspace_service.get_member(
            mock_db, mock_workspace.id, mock_owner_member.user_id
        )

        assert member == mock_owner_member

    @pytest.mark.asyncio
    async def test_get_member_not_found(
        self, workspace_service, mock_db, mock_workspace
    ):
        """Get non-existent member returns None."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        member = await workspace_service.get_member(
            mock_db, mock_workspace.id, uuid4()
        )

        assert member is None

    @pytest.mark.asyncio
    async def test_invite_member_success(
        self, workspace_service, mock_db, mock_workspace, mock_owner_member, mock_user2
    ):
        """Successfully invite a member."""
        # Mock permission check
        permission_result = MagicMock()
        permission_result.scalar_one_or_none.return_value = mock_owner_member

        # Mock user lookup by email
        user_result = MagicMock()
        user_result.scalar_one_or_none.return_value = mock_user2

        # Mock existing member check
        existing_result = MagicMock()
        existing_result.scalar_one_or_none.return_value = None

        mock_db.execute.side_effect = [permission_result, user_result, existing_result]

        member, user = await workspace_service.invite_member(
            mock_db,
            workspace_id=mock_workspace.id,
            inviter_id=mock_owner_member.user_id,
            email=mock_user2.email,
            role=WorkspaceRole.EDITOR,
        )

        assert mock_db.add.called
        assert mock_db.flush.called

    @pytest.mark.asyncio
    async def test_invite_member_user_not_found(
        self, workspace_service, mock_db, mock_workspace, mock_owner_member
    ):
        """Invite fails when user email not found."""
        permission_result = MagicMock()
        permission_result.scalar_one_or_none.return_value = mock_owner_member

        user_result = MagicMock()
        user_result.scalar_one_or_none.return_value = None

        mock_db.execute.side_effect = [permission_result, user_result]

        with pytest.raises(UserNotFoundError):
            await workspace_service.invite_member(
                mock_db,
                workspace_id=mock_workspace.id,
                inviter_id=mock_owner_member.user_id,
                email="nonexistent@example.com",
            )

    @pytest.mark.asyncio
    async def test_invite_member_already_exists(
        self, workspace_service, mock_db, mock_workspace, mock_owner_member, mock_user2, mock_viewer_member
    ):
        """Invite fails when user is already a member."""
        permission_result = MagicMock()
        permission_result.scalar_one_or_none.return_value = mock_owner_member

        user_result = MagicMock()
        user_result.scalar_one_or_none.return_value = mock_user2

        existing_result = MagicMock()
        existing_result.scalar_one_or_none.return_value = mock_viewer_member

        mock_db.execute.side_effect = [permission_result, user_result, existing_result]

        with pytest.raises(MemberAlreadyExistsError):
            await workspace_service.invite_member(
                mock_db,
                workspace_id=mock_workspace.id,
                inviter_id=mock_owner_member.user_id,
                email=mock_user2.email,
            )

    @pytest.mark.asyncio
    async def test_invite_member_cannot_assign_owner_role(
        self, workspace_service, mock_db, mock_workspace, mock_owner_member, mock_user2
    ):
        """Cannot invite someone as owner."""
        permission_result = MagicMock()
        permission_result.scalar_one_or_none.return_value = mock_owner_member

        user_result = MagicMock()
        user_result.scalar_one_or_none.return_value = mock_user2

        existing_result = MagicMock()
        existing_result.scalar_one_or_none.return_value = None

        mock_db.execute.side_effect = [permission_result, user_result, existing_result]

        with pytest.raises(WorkspaceAccessDeniedError):
            await workspace_service.invite_member(
                mock_db,
                workspace_id=mock_workspace.id,
                inviter_id=mock_owner_member.user_id,
                email=mock_user2.email,
                role=WorkspaceRole.OWNER,
            )

    @pytest.mark.asyncio
    async def test_update_member_role_success(
        self, workspace_service, mock_db, mock_workspace, mock_owner_member, mock_viewer_member
    ):
        """Successfully update member role."""
        permission_result = MagicMock()
        permission_result.scalar_one_or_none.return_value = mock_owner_member

        member_result = MagicMock()
        member_result.scalar_one_or_none.return_value = mock_viewer_member

        mock_db.execute.side_effect = [permission_result, member_result]

        member = await workspace_service.update_member_role(
            mock_db,
            workspace_id=mock_workspace.id,
            updater_id=mock_owner_member.user_id,
            member_user_id=mock_viewer_member.user_id,
            new_role=WorkspaceRole.EDITOR,
        )

        assert member.role == WorkspaceRole.EDITOR.value

    @pytest.mark.asyncio
    async def test_update_member_role_cannot_change_owner(
        self, workspace_service, mock_db, mock_workspace, mock_owner_member
    ):
        """Cannot change owner's role."""
        permission_result = MagicMock()
        permission_result.scalar_one_or_none.return_value = mock_owner_member

        # Trying to update the owner's role
        mock_db.execute.side_effect = [permission_result, permission_result]

        with pytest.raises(WorkspaceAccessDeniedError):
            await workspace_service.update_member_role(
                mock_db,
                workspace_id=mock_workspace.id,
                updater_id=mock_owner_member.user_id,
                member_user_id=mock_owner_member.user_id,
                new_role=WorkspaceRole.ADMIN,
            )

    @pytest.mark.asyncio
    async def test_remove_member_success(
        self, workspace_service, mock_db, mock_workspace, mock_owner_member, mock_viewer_member
    ):
        """Successfully remove a member."""
        member_result = MagicMock()
        member_result.scalar_one_or_none.return_value = mock_viewer_member

        permission_result = MagicMock()
        permission_result.scalar_one_or_none.return_value = mock_owner_member

        mock_db.execute.side_effect = [member_result, permission_result]

        await workspace_service.remove_member(
            mock_db,
            workspace_id=mock_workspace.id,
            remover_id=mock_owner_member.user_id,
            member_user_id=mock_viewer_member.user_id,
        )

        assert mock_db.delete.called

    @pytest.mark.asyncio
    async def test_remove_member_self_removal(
        self, workspace_service, mock_db, mock_workspace, mock_viewer_member
    ):
        """Member can remove themselves."""
        member_result = MagicMock()
        member_result.scalar_one_or_none.return_value = mock_viewer_member
        mock_db.execute.return_value = member_result

        await workspace_service.remove_member(
            mock_db,
            workspace_id=mock_workspace.id,
            remover_id=mock_viewer_member.user_id,
            member_user_id=mock_viewer_member.user_id,
        )

        assert mock_db.delete.called

    @pytest.mark.asyncio
    async def test_remove_member_cannot_remove_owner(
        self, workspace_service, mock_db, mock_workspace, mock_owner_member
    ):
        """Cannot remove the workspace owner."""
        member_result = MagicMock()
        member_result.scalar_one_or_none.return_value = mock_owner_member
        mock_db.execute.return_value = member_result

        with pytest.raises(CannotRemoveOwnerError):
            await workspace_service.remove_member(
                mock_db,
                workspace_id=mock_workspace.id,
                remover_id=mock_owner_member.user_id,
                member_user_id=mock_owner_member.user_id,
            )


class TestWorkspaceServicePermissions:
    """Tests for permission checking methods."""

    @pytest.mark.asyncio
    async def test_check_permission_success(
        self, workspace_service, mock_db, mock_workspace, mock_owner_member
    ):
        """Permission check passes for valid permission."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_owner_member
        mock_db.execute.return_value = mock_result

        member = await workspace_service.check_permission(
            mock_db, mock_workspace.id, mock_owner_member.user_id, "can_edit_content"
        )

        assert member == mock_owner_member

    @pytest.mark.asyncio
    async def test_check_permission_not_member(
        self, workspace_service, mock_db, mock_workspace
    ):
        """Permission check fails for non-member."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        with pytest.raises(WorkspaceAccessDeniedError):
            await workspace_service.check_permission(
                mock_db, mock_workspace.id, uuid4(), "can_view_content"
            )

    @pytest.mark.asyncio
    async def test_check_permission_insufficient_role(
        self, workspace_service, mock_db, mock_workspace, mock_viewer_member
    ):
        """Permission check fails for insufficient role."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_viewer_member
        mock_db.execute.return_value = mock_result

        with pytest.raises(WorkspaceAccessDeniedError):
            await workspace_service.check_permission(
                mock_db, mock_workspace.id, mock_viewer_member.user_id, "can_edit_content"
            )

    @pytest.mark.asyncio
    async def test_get_user_role(
        self, workspace_service, mock_db, mock_workspace, mock_owner_member
    ):
        """Get user's role in workspace."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_owner_member
        mock_db.execute.return_value = mock_result

        role = await workspace_service.get_user_role(
            mock_db, mock_workspace.id, mock_owner_member.user_id
        )

        assert role == WorkspaceRole.OWNER

    @pytest.mark.asyncio
    async def test_get_user_role_not_member(
        self, workspace_service, mock_db, mock_workspace
    ):
        """Get None for non-member."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        role = await workspace_service.get_user_role(
            mock_db, mock_workspace.id, uuid4()
        )

        assert role is None


class TestWorkspaceServiceMemberCount:
    """Tests for get_member_count method."""

    @pytest.mark.asyncio
    async def test_get_member_count(self, workspace_service, mock_db, mock_workspace):
        """Get member count for workspace."""
        mock_result = MagicMock()
        mock_result.scalar.return_value = 5
        mock_db.execute.return_value = mock_result

        count = await workspace_service.get_member_count(mock_db, mock_workspace.id)

        assert count == 5

    @pytest.mark.asyncio
    async def test_get_member_count_empty(self, workspace_service, mock_db, mock_workspace):
        """Get zero for empty workspace."""
        mock_result = MagicMock()
        mock_result.scalar.return_value = 0
        mock_db.execute.return_value = mock_result

        count = await workspace_service.get_member_count(mock_db, mock_workspace.id)

        assert count == 0


class TestWorkspaceServiceSingleton:
    """Tests for singleton pattern."""

    def test_get_workspace_service_returns_same_instance(self):
        """get_workspace_service should return singleton."""
        s1 = get_workspace_service()
        s2 = get_workspace_service()
        assert s1 is s2

    def test_get_workspace_service_returns_workspace_service_instance(self):
        """get_workspace_service should return WorkspaceService instance."""
        service = get_workspace_service()
        assert isinstance(service, WorkspaceService)


class TestRolePermissions:
    """Tests for role permission constants."""

    def test_owner_has_all_permissions(self):
        """Owner should have all permissions."""
        owner_perms = ROLE_PERMISSIONS[WorkspaceRole.OWNER]
        assert "can_delete_workspace" in owner_perms
        assert "can_manage_members" in owner_perms
        assert "can_change_settings" in owner_perms
        assert "can_edit_content" in owner_perms
        assert "can_view_content" in owner_perms

    def test_viewer_has_limited_permissions(self):
        """Viewer should have limited permissions."""
        viewer_perms = ROLE_PERMISSIONS[WorkspaceRole.VIEWER]
        assert "can_view_content" in viewer_perms
        assert "can_comment" in viewer_perms
        assert "can_edit_content" not in viewer_perms
        assert "can_manage_members" not in viewer_perms
        assert "can_delete_workspace" not in viewer_perms

    def test_editor_can_edit_but_not_manage(self):
        """Editor can edit but not manage members."""
        editor_perms = ROLE_PERMISSIONS[WorkspaceRole.EDITOR]
        assert "can_edit_content" in editor_perms
        assert "can_view_content" in editor_perms
        assert "can_manage_members" not in editor_perms
        assert "can_delete_workspace" not in editor_perms

    def test_admin_can_manage_but_not_delete(self):
        """Admin can manage but not delete workspace."""
        admin_perms = ROLE_PERMISSIONS[WorkspaceRole.ADMIN]
        assert "can_manage_members" in admin_perms
        assert "can_change_settings" in admin_perms
        assert "can_delete_workspace" not in admin_perms
