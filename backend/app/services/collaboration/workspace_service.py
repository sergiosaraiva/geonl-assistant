"""
WorkspaceService - Manage workspaces and members.

Handles:
- Workspace CRUD operations
- Member invitations and role management
- Permission checks
"""
import logging
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.collaboration import (
    ROLE_PERMISSIONS,
    Workspace,
    WorkspaceMember,
    WorkspaceRole,
)
from app.models.user import User

logger = logging.getLogger(__name__)


class WorkspaceServiceError(Exception):
    """Base exception for WorkspaceService errors."""
    pass


class WorkspaceNotFoundError(WorkspaceServiceError):
    """Raised when a workspace is not found."""
    pass


class WorkspaceAccessDeniedError(WorkspaceServiceError):
    """Raised when user doesn't have access to a workspace."""

    def __init__(self, message: str, required_permission: str | None = None):
        super().__init__(message)
        self.required_permission = required_permission


class MemberNotFoundError(WorkspaceServiceError):
    """Raised when a member is not found in a workspace."""
    pass


class MemberAlreadyExistsError(WorkspaceServiceError):
    """Raised when trying to add a member who already exists."""
    pass


class CannotRemoveOwnerError(WorkspaceServiceError):
    """Raised when trying to remove the workspace owner."""
    pass


class UserNotFoundError(WorkspaceServiceError):
    """Raised when a user is not found."""
    pass


class WorkspaceService:
    """
    Manage workspaces and their members.

    Provides methods for:
    - Creating and managing workspaces
    - Inviting and managing members
    - Permission checking
    """

    # ==========================================================================
    # Workspace CRUD
    # ==========================================================================

    async def create_workspace(
        self,
        db: AsyncSession,
        owner_id: UUID,
        name: str,
        description: str | None = None,
        settings: dict[str, Any] | None = None,
    ) -> Workspace:
        """
        Create a new workspace.

        Args:
            db: Database session
            owner_id: User ID of the workspace owner
            name: Workspace name
            description: Optional description
            settings: Optional settings dict

        Returns:
            Created Workspace
        """
        workspace = Workspace(
            name=name,
            description=description,
            owner_id=owner_id,
            settings=settings or {},
        )
        db.add(workspace)
        await db.flush()

        # Add owner as a member with owner role
        owner_member = WorkspaceMember(
            workspace_id=workspace.id,
            user_id=owner_id,
            role=WorkspaceRole.OWNER.value,
            invited_by=owner_id,
            accepted_at=datetime.now(UTC),
        )
        db.add(owner_member)
        await db.flush()

        logger.info(f"User {owner_id} created workspace {workspace.id} ({name})")
        return workspace

    async def get_workspace(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        user_id: UUID | None = None,
    ) -> Workspace:
        """
        Get a workspace by ID.

        Args:
            db: Database session
            workspace_id: Workspace UUID
            user_id: Optional user ID for access check

        Returns:
            Workspace

        Raises:
            WorkspaceNotFoundError: If workspace not found
            WorkspaceAccessDeniedError: If user doesn't have access
        """
        query = select(Workspace).where(Workspace.id == workspace_id)
        result = await db.execute(query)
        workspace = result.scalar_one_or_none()

        if not workspace:
            raise WorkspaceNotFoundError(f"Workspace {workspace_id} not found")

        # Check access if user_id provided
        if user_id:
            member = await self.get_member(db, workspace_id, user_id)
            if not member:
                raise WorkspaceAccessDeniedError(
                    f"User {user_id} does not have access to workspace {workspace_id}"
                )

        return workspace

    async def list_user_workspaces(
        self,
        db: AsyncSession,
        user_id: UUID,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Workspace], int]:
        """
        List all workspaces a user is a member of.

        Args:
            db: Database session
            user_id: User's UUID
            limit: Maximum results
            offset: Pagination offset

        Returns:
            Tuple of (workspaces list, total count)
        """
        # Build query for workspaces user is member of
        query = (
            select(Workspace)
            .join(WorkspaceMember)
            .where(WorkspaceMember.user_id == user_id)
            .order_by(Workspace.updated_at.desc())
        )

        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar() or 0

        # Apply pagination
        query = query.offset(offset).limit(limit)
        result = await db.execute(query)
        workspaces = list(result.scalars().all())

        return workspaces, total

    async def update_workspace(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
        name: str | None = None,
        description: str | None = None,
        settings: dict[str, Any] | None = None,
    ) -> Workspace:
        """
        Update a workspace.

        Args:
            db: Database session
            workspace_id: Workspace UUID
            user_id: User making the update
            name: Optional new name
            description: Optional new description
            settings: Optional new settings

        Returns:
            Updated Workspace

        Raises:
            WorkspaceNotFoundError: If workspace not found
            WorkspaceAccessDeniedError: If user lacks permission
        """
        workspace = await self.get_workspace(db, workspace_id)

        # Check permission
        await self.check_permission(db, workspace_id, user_id, "can_change_settings")

        if name is not None:
            workspace.name = name
        if description is not None:
            workspace.description = description
        if settings is not None:
            workspace.settings = settings

        workspace.updated_at = datetime.now(UTC)
        await db.flush()

        logger.info(f"User {user_id} updated workspace {workspace_id}")
        return workspace

    async def delete_workspace(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
    ) -> None:
        """
        Delete a workspace.

        Args:
            db: Database session
            workspace_id: Workspace UUID
            user_id: User making the deletion

        Raises:
            WorkspaceNotFoundError: If workspace not found
            WorkspaceAccessDeniedError: If user lacks permission
        """
        workspace = await self.get_workspace(db, workspace_id)

        # Only owner can delete workspace
        await self.check_permission(db, workspace_id, user_id, "can_delete_workspace")

        await db.delete(workspace)
        await db.flush()

        logger.info(f"User {user_id} deleted workspace {workspace_id}")

    # ==========================================================================
    # Member Management
    # ==========================================================================

    async def get_member(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
    ) -> WorkspaceMember | None:
        """
        Get a workspace member.

        Args:
            db: Database session
            workspace_id: Workspace UUID
            user_id: User UUID

        Returns:
            WorkspaceMember or None
        """
        query = select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    async def list_members(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
    ) -> list[tuple[WorkspaceMember, User]]:
        """
        List all members of a workspace.

        Args:
            db: Database session
            workspace_id: Workspace UUID
            user_id: User making the request (for access check)

        Returns:
            List of (member, user) tuples
        """
        # Check access
        await self.get_workspace(db, workspace_id, user_id)

        query = (
            select(WorkspaceMember, User)
            .join(User, WorkspaceMember.user_id == User.id)
            .where(WorkspaceMember.workspace_id == workspace_id)
            .order_by(WorkspaceMember.role, User.username)
        )

        result = await db.execute(query)
        return list(result.fetchall())

    async def invite_member(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        inviter_id: UUID,
        email: str,
        role: WorkspaceRole = WorkspaceRole.VIEWER,
    ) -> tuple[WorkspaceMember, User]:
        """
        Invite a user to a workspace by email.

        Args:
            db: Database session
            workspace_id: Workspace UUID
            inviter_id: User doing the inviting
            email: Email of user to invite
            role: Role to assign

        Returns:
            Tuple of (member, user)

        Raises:
            WorkspaceNotFoundError: If workspace not found
            WorkspaceAccessDeniedError: If inviter lacks permission
            UserNotFoundError: If invited user not found
            MemberAlreadyExistsError: If user already a member
        """
        # Check permission
        await self.check_permission(db, workspace_id, inviter_id, "can_manage_members")

        # Find user by email
        query = select(User).where(func.lower(User.email) == email.lower())
        result = await db.execute(query)
        user = result.scalar_one_or_none()

        if not user:
            raise UserNotFoundError(f"User with email {email} not found")

        # Check if already a member
        existing = await self.get_member(db, workspace_id, user.id)
        if existing:
            raise MemberAlreadyExistsError(
                f"User {email} is already a member of this workspace"
            )

        # Cannot assign owner role via invite
        if role == WorkspaceRole.OWNER:
            raise WorkspaceAccessDeniedError(
                "Cannot assign owner role via invitation",
                required_permission="ownership_transfer",
            )

        # Create member
        member = WorkspaceMember(
            workspace_id=workspace_id,
            user_id=user.id,
            role=role.value,
            invited_by=inviter_id,
            accepted_at=datetime.now(UTC),  # Auto-accept for now
        )
        db.add(member)
        await db.flush()

        logger.info(
            f"User {inviter_id} invited {user.id} ({email}) to workspace {workspace_id} as {role.value}"
        )
        return member, user

    async def update_member_role(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        updater_id: UUID,
        member_user_id: UUID,
        new_role: WorkspaceRole,
    ) -> WorkspaceMember:
        """
        Update a member's role.

        Args:
            db: Database session
            workspace_id: Workspace UUID
            updater_id: User making the update
            member_user_id: User whose role is being updated
            new_role: New role to assign

        Returns:
            Updated WorkspaceMember

        Raises:
            WorkspaceAccessDeniedError: If updater lacks permission
            MemberNotFoundError: If member not found
        """
        # Check permission
        await self.check_permission(db, workspace_id, updater_id, "can_manage_members")

        member = await self.get_member(db, workspace_id, member_user_id)
        if not member:
            raise MemberNotFoundError(
                f"User {member_user_id} is not a member of workspace {workspace_id}"
            )

        # Cannot change owner role
        if member.role == WorkspaceRole.OWNER.value:
            raise WorkspaceAccessDeniedError(
                "Cannot change the owner's role",
                required_permission="ownership_transfer",
            )

        # Cannot assign owner role
        if new_role == WorkspaceRole.OWNER:
            raise WorkspaceAccessDeniedError(
                "Cannot assign owner role",
                required_permission="ownership_transfer",
            )

        member.role = new_role.value
        await db.flush()

        logger.info(
            f"User {updater_id} changed role of {member_user_id} to {new_role.value} "
            f"in workspace {workspace_id}"
        )
        return member

    async def remove_member(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        remover_id: UUID,
        member_user_id: UUID,
    ) -> None:
        """
        Remove a member from a workspace.

        Args:
            db: Database session
            workspace_id: Workspace UUID
            remover_id: User doing the removal
            member_user_id: User being removed

        Raises:
            WorkspaceAccessDeniedError: If remover lacks permission
            MemberNotFoundError: If member not found
            CannotRemoveOwnerError: If trying to remove owner
        """
        member = await self.get_member(db, workspace_id, member_user_id)
        if not member:
            raise MemberNotFoundError(
                f"User {member_user_id} is not a member of workspace {workspace_id}"
            )

        # Cannot remove owner
        if member.role == WorkspaceRole.OWNER.value:
            raise CannotRemoveOwnerError("Cannot remove the workspace owner")

        # Users can remove themselves, otherwise need permission
        if remover_id != member_user_id:
            await self.check_permission(db, workspace_id, remover_id, "can_manage_members")

        await db.delete(member)
        await db.flush()

        logger.info(
            f"User {remover_id} removed {member_user_id} from workspace {workspace_id}"
        )

    # ==========================================================================
    # Permission Checking
    # ==========================================================================

    async def check_permission(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
        permission: str,
    ) -> WorkspaceMember:
        """
        Check if a user has a specific permission in a workspace.

        Args:
            db: Database session
            workspace_id: Workspace UUID
            user_id: User UUID
            permission: Permission to check

        Returns:
            WorkspaceMember if permission granted

        Raises:
            WorkspaceAccessDeniedError: If permission denied
        """
        member = await self.get_member(db, workspace_id, user_id)
        if not member:
            raise WorkspaceAccessDeniedError(
                f"User {user_id} is not a member of workspace {workspace_id}",
                required_permission=permission,
            )

        if not member.has_permission(permission):
            role = WorkspaceRole(member.role)
            raise WorkspaceAccessDeniedError(
                f"Role '{role.value}' does not have permission '{permission}'",
                required_permission=permission,
            )

        return member

    async def get_user_role(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
    ) -> WorkspaceRole | None:
        """
        Get a user's role in a workspace.

        Args:
            db: Database session
            workspace_id: Workspace UUID
            user_id: User UUID

        Returns:
            WorkspaceRole or None if not a member
        """
        member = await self.get_member(db, workspace_id, user_id)
        if member:
            return WorkspaceRole(member.role)
        return None

    async def get_member_count(
        self,
        db: AsyncSession,
        workspace_id: UUID,
    ) -> int:
        """
        Get the number of members in a workspace.

        Args:
            db: Database session
            workspace_id: Workspace UUID

        Returns:
            Member count
        """
        query = select(func.count()).where(
            WorkspaceMember.workspace_id == workspace_id
        )
        result = await db.execute(query)
        return result.scalar() or 0


@lru_cache(maxsize=1)
def get_workspace_service() -> WorkspaceService:
    """Get or create the WorkspaceService singleton."""
    return WorkspaceService()
