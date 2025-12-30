"""
Just-In-Time (JIT) User Provisioning Service.

Handles automatic user creation and workspace membership when users
authenticate via SSO for the first time.
"""
import logging
import secrets
from functools import lru_cache
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_password_hash
from app.models.collaboration import WorkspaceMember, WorkspaceRole
from app.models.sso import SSOConfiguration
from app.models.user import User
from app.schemas.sso import SSOUserIdentity

logger = logging.getLogger(__name__)


class JITProvisioningService:
    """
    Just-In-Time user provisioning service.

    Handles:
    - Creating new users from SSO identity
    - Linking existing users to SSO accounts
    - Adding users to workspaces with appropriate roles
    - Updating user metadata from IdP
    """

    async def provision_user(
        self,
        db: AsyncSession,
        sso_config: SSOConfiguration,
        identity: SSOUserIdentity,
    ) -> tuple[User, bool]:
        """
        Provision or link a user from SSO identity.

        This method:
        1. Checks if user exists by email
        2. If exists, links SSO identity (if not already linked)
        3. If not exists and JIT enabled, creates new user
        4. Adds user to workspace with configured role

        Args:
            db: Database session
            sso_config: SSO configuration
            identity: User identity from SSO provider

        Returns:
            Tuple of (User, is_new_user)

        Raises:
            ValueError: If user doesn't exist and JIT provisioning is disabled
        """
        # Look up existing user by email
        result = await db.execute(
            select(User).where(User.email == identity.email)
        )
        existing_user = result.scalar_one_or_none()

        if existing_user:
            # User exists - update SSO metadata and ensure workspace membership
            user = await self._link_sso_identity(db, existing_user, sso_config, identity)
            await self._ensure_workspace_membership(db, user, sso_config)
            return user, False

        # User doesn't exist
        if not sso_config.jit_provisioning:
            raise ValueError(
                f"User {identity.email} not found and JIT provisioning is disabled"
            )

        # Create new user
        user = await self._create_user(db, sso_config, identity)

        # Add to workspace
        await self._add_to_workspace(db, user, sso_config)

        logger.info(
            f"JIT provisioned new user {user.email} for workspace {sso_config.workspace_id}"
        )

        return user, True

    async def find_user_by_sso_identity(
        self,
        db: AsyncSession,
        provider: str,
        idp_user_id: str,
    ) -> User | None:
        """
        Find user by SSO provider and IdP user ID.

        Args:
            db: Database session
            provider: SSO provider (okta, azure_ad, google)
            idp_user_id: User ID from identity provider

        Returns:
            User if found, None otherwise
        """
        result = await db.execute(
            select(User).where(
                and_(
                    User.sso_provider == provider,
                    User.sso_user_id == idp_user_id,
                )
            )
        )
        return result.scalar_one_or_none()

    async def _link_sso_identity(
        self,
        db: AsyncSession,
        user: User,
        sso_config: SSOConfiguration,
        identity: SSOUserIdentity,
    ) -> User:
        """
        Link SSO identity to existing user.

        Updates user's SSO fields if not already linked, or if linking
        to a different provider.
        """
        # Check if already linked to this SSO provider
        if user.sso_provider == sso_config.provider and user.sso_user_id == identity.idp_user_id:
            # Already linked - update metadata only
            user.sso_metadata = identity.raw_attributes
            await db.flush()
            return user

        # Check if user is linked to a different SSO account
        if user.sso_provider and user.sso_provider != sso_config.provider:
            logger.warning(
                f"User {user.email} already linked to {user.sso_provider}, "
                f"attempting to link to {sso_config.provider}"
            )
            # Allow linking to additional provider (store as metadata)
            # In a more complex system, you might have a separate user_sso_links table

        # Link SSO identity
        user.sso_provider = sso_config.provider
        user.sso_user_id = identity.idp_user_id
        user.sso_metadata = identity.raw_attributes

        # Update name if provided and user hasn't set one
        if identity.display_name and not user.username.startswith("user_"):
            pass  # Don't override existing username

        await db.flush()
        logger.info(f"Linked SSO identity for user {user.email}")

        return user

    async def _create_user(
        self,
        db: AsyncSession,
        sso_config: SSOConfiguration,
        identity: SSOUserIdentity,
    ) -> User:
        """
        Create a new user from SSO identity.

        Generates:
        - Username from display name or email
        - Random placeholder password (SSO users don't use passwords)
        """
        # Generate username
        username = self._generate_username(identity)

        # Check username uniqueness and append numbers if needed
        base_username = username
        counter = 1
        while True:
            result = await db.execute(
                select(User).where(User.username == username)
            )
            if result.scalar_one_or_none() is None:
                break
            username = f"{base_username}{counter}"
            counter += 1

        # Create user with random password (SSO users authenticate via IdP)
        # The password is never used but required by the model
        random_password = secrets.token_urlsafe(32)

        user = User(
            email=identity.email,
            username=username,
            hashed_password=get_password_hash(random_password),
            is_active=True,
            tier="free",  # Default tier, can be upgraded via workspace settings
            sso_provider=sso_config.provider,
            sso_user_id=identity.idp_user_id,
            sso_metadata=identity.raw_attributes,
        )

        db.add(user)
        await db.flush()
        await db.refresh(user)

        return user

    def _generate_username(self, identity: SSOUserIdentity) -> str:
        """
        Generate username from SSO identity.

        Priority:
        1. Provided username from IdP
        2. Display name (sanitized)
        3. Email prefix
        """
        if identity.username:
            return self._sanitize_username(identity.username)

        if identity.display_name:
            return self._sanitize_username(identity.display_name)

        # Fall back to email prefix
        email_prefix = identity.email.split("@")[0]
        return self._sanitize_username(email_prefix)

    def _sanitize_username(self, name: str) -> str:
        """
        Sanitize string to create valid username.

        Rules:
        - Lowercase
        - Replace spaces with underscores
        - Remove special characters
        - Max 50 characters
        """
        import re

        # Convert to lowercase and replace spaces
        sanitized = name.lower().replace(" ", "_")

        # Keep only alphanumeric and underscores
        sanitized = re.sub(r"[^a-z0-9_]", "", sanitized)

        # Ensure it starts with a letter
        if sanitized and not sanitized[0].isalpha():
            sanitized = "user_" + sanitized

        # Truncate to 50 chars (model limit)
        return sanitized[:50] or "user"

    async def _ensure_workspace_membership(
        self,
        db: AsyncSession,
        user: User,
        sso_config: SSOConfiguration,
    ) -> None:
        """
        Ensure user is a member of the SSO workspace.

        If user is already a member, no action is taken.
        """
        # Check existing membership
        result = await db.execute(
            select(WorkspaceMember).where(
                and_(
                    WorkspaceMember.workspace_id == sso_config.workspace_id,
                    WorkspaceMember.user_id == user.id,
                )
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            # Already a member
            return

        # Add as member with default role
        await self._add_to_workspace(db, user, sso_config)

    async def _add_to_workspace(
        self,
        db: AsyncSession,
        user: User,
        sso_config: SSOConfiguration,
    ) -> WorkspaceMember:
        """
        Add user to workspace with configured role.

        Args:
            db: Database session
            user: User to add
            sso_config: SSO configuration with workspace_id and default_role

        Returns:
            Created WorkspaceMember
        """
        from datetime import UTC, datetime

        member = WorkspaceMember(
            workspace_id=sso_config.workspace_id,
            user_id=user.id,
            role=sso_config.default_role,
            invited_by=sso_config.created_by,  # SSO config creator as inviter
            invited_at=datetime.now(UTC),
            accepted_at=datetime.now(UTC),  # Auto-accept for SSO
        )

        db.add(member)
        await db.flush()

        logger.info(
            f"Added user {user.email} to workspace {sso_config.workspace_id} "
            f"with role {sso_config.default_role}"
        )

        return member

    async def update_user_from_identity(
        self,
        db: AsyncSession,
        user: User,
        identity: SSOUserIdentity,
        update_profile: bool = False,
    ) -> User:
        """
        Update user profile from SSO identity.

        Can optionally sync profile fields (name, etc.) from IdP.

        Args:
            db: Database session
            user: User to update
            identity: Fresh identity from SSO provider
            update_profile: Whether to update profile fields

        Returns:
            Updated user
        """
        # Always update metadata
        user.sso_metadata = identity.raw_attributes

        if update_profile:
            # Optionally sync profile fields
            # This could be configurable per SSO config
            pass

        await db.flush()
        return user

    async def deprovision_user(
        self,
        db: AsyncSession,
        user_id: UUID,
        workspace_id: UUID,
    ) -> bool:
        """
        Remove user from workspace (does not delete user).

        This can be called when SSO sync indicates user should be removed.

        Args:
            db: Database session
            user_id: User ID to remove
            workspace_id: Workspace to remove from

        Returns:
            True if membership was removed
        """
        result = await db.execute(
            select(WorkspaceMember).where(
                and_(
                    WorkspaceMember.workspace_id == workspace_id,
                    WorkspaceMember.user_id == user_id,
                )
            )
        )
        member = result.scalar_one_or_none()

        if not member:
            return False

        # Don't remove workspace owners
        if member.role == WorkspaceRole.OWNER.value:
            logger.warning(
                f"Cannot deprovision workspace owner {user_id} from {workspace_id}"
            )
            return False

        await db.delete(member)
        await db.flush()

        logger.info(f"Deprovisioned user {user_id} from workspace {workspace_id}")
        return True


# Singleton accessor
@lru_cache(maxsize=1)
def get_jit_provisioning_service() -> JITProvisioningService:
    """Get or create the JIT provisioning service singleton."""
    return JITProvisioningService()
