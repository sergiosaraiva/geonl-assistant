"""
SharingService - Manage share links and access tokens.

Handles:
- Creating share links with various visibility options
- Password protection for shares
- Link expiration
- View count tracking
"""
import logging
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any
from uuid import UUID

from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.collaboration import (
    ContentType,
    SharedContent,
    ShareVisibility,
    generate_share_token,
)
from app.models.user import User

logger = logging.getLogger(__name__)

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class SharingServiceError(Exception):
    """Base exception for SharingService errors."""
    pass


class ShareNotFoundError(SharingServiceError):
    """Raised when a share link is not found."""
    pass


class ShareExpiredError(SharingServiceError):
    """Raised when a share link has expired."""
    pass


class SharePasswordRequiredError(SharingServiceError):
    """Raised when a password is required to access a share."""
    pass


class SharePasswordInvalidError(SharingServiceError):
    """Raised when an incorrect password is provided."""
    pass


class SharingService:
    """
    Manage share links and access tokens.

    Provides methods for:
    - Creating share links with various options
    - Validating share access
    - Managing share lifecycle
    """

    def _hash_password(self, password: str) -> str:
        """Hash a password using bcrypt."""
        return pwd_context.hash(password)

    def _verify_password(self, password: str, hashed: str) -> bool:
        """Verify a password against its hash."""
        return pwd_context.verify(password, hashed)

    async def create_share_link(
        self,
        db: AsyncSession,
        creator_id: UUID,
        content_type: ContentType,
        content_id: UUID,
        workspace_id: UUID | None = None,
        visibility: ShareVisibility = ShareVisibility.LINK,
        password: str | None = None,
        expires_in_days: int | None = None,
    ) -> SharedContent:
        """
        Create a new share link.

        Args:
            db: Database session
            creator_id: User creating the share
            content_type: Type of content being shared
            content_id: ID of the content
            workspace_id: Optional workspace context
            visibility: Share visibility level
            password: Optional password protection
            expires_in_days: Optional expiration in days

        Returns:
            Created SharedContent
        """
        # Calculate expiration
        expires_at = None
        if expires_in_days:
            expires_at = datetime.now(UTC) + timedelta(days=expires_in_days)

        # Hash password if provided
        password_hash = None
        if password:
            password_hash = self._hash_password(password)

        share = SharedContent(
            workspace_id=workspace_id,
            content_type=content_type.value,
            content_id=content_id,
            share_token=generate_share_token(),
            visibility=visibility.value,
            password_hash=password_hash,
            expires_at=expires_at,
            created_by=creator_id,
        )
        db.add(share)
        await db.flush()

        logger.info(
            f"User {creator_id} created share link {share.share_token[:8]}... "
            f"for {content_type.value} {content_id}"
        )
        return share

    async def get_share_by_token(
        self,
        db: AsyncSession,
        token: str,
    ) -> SharedContent:
        """
        Get a share link by its token.

        Args:
            db: Database session
            token: Share token

        Returns:
            SharedContent

        Raises:
            ShareNotFoundError: If share not found
        """
        query = select(SharedContent).where(SharedContent.share_token == token)
        result = await db.execute(query)
        share = result.scalar_one_or_none()

        if not share:
            raise ShareNotFoundError(f"Share link not found")

        return share

    async def get_share_by_id(
        self,
        db: AsyncSession,
        share_id: UUID,
    ) -> SharedContent:
        """
        Get a share link by its ID.

        Args:
            db: Database session
            share_id: Share UUID

        Returns:
            SharedContent

        Raises:
            ShareNotFoundError: If share not found
        """
        share = await db.get(SharedContent, share_id)
        if not share:
            raise ShareNotFoundError(f"Share {share_id} not found")
        return share

    async def validate_share_access(
        self,
        db: AsyncSession,
        token: str,
        password: str | None = None,
        user_id: UUID | None = None,
    ) -> SharedContent:
        """
        Validate access to a shared link.

        Args:
            db: Database session
            token: Share token
            password: Password if required
            user_id: Optional user ID for workspace-level shares

        Returns:
            SharedContent if access is valid

        Raises:
            ShareNotFoundError: If share not found
            ShareExpiredError: If share has expired
            SharePasswordRequiredError: If password is required but not provided
            SharePasswordInvalidError: If password is incorrect
        """
        share = await self.get_share_by_token(db, token)

        # Check expiration
        if share.is_expired():
            raise ShareExpiredError("This share link has expired")

        visibility = ShareVisibility(share.visibility)

        # Check visibility-based access
        if visibility == ShareVisibility.PRIVATE:
            # Only creator or workspace members can access
            if user_id != share.created_by:
                raise ShareNotFoundError("Share not found")  # Don't reveal existence

        # Check password protection
        if share.password_hash:
            if not password:
                raise SharePasswordRequiredError("Password required to access this share")
            if not self._verify_password(password, share.password_hash):
                raise SharePasswordInvalidError("Incorrect password")

        return share

    async def increment_view_count(
        self,
        db: AsyncSession,
        share: SharedContent,
    ) -> None:
        """
        Increment the view count for a share.

        Args:
            db: Database session
            share: SharedContent to update
        """
        share.view_count += 1
        await db.flush()

    async def list_user_shares(
        self,
        db: AsyncSession,
        user_id: UUID,
        content_type: ContentType | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[SharedContent], int]:
        """
        List shares created by a user.

        Args:
            db: Database session
            user_id: User's UUID
            content_type: Optional filter by content type
            limit: Maximum results
            offset: Pagination offset

        Returns:
            Tuple of (shares list, total count)
        """
        from sqlalchemy import func

        query = select(SharedContent).where(SharedContent.created_by == user_id)

        if content_type:
            query = query.where(SharedContent.content_type == content_type.value)

        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar() or 0

        # Apply pagination and ordering
        query = query.order_by(SharedContent.created_at.desc()).offset(offset).limit(limit)
        result = await db.execute(query)
        shares = list(result.scalars().all())

        return shares, total

    async def list_workspace_shares(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        content_type: ContentType | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[SharedContent], int]:
        """
        List shares in a workspace.

        Args:
            db: Database session
            workspace_id: Workspace UUID
            content_type: Optional filter by content type
            limit: Maximum results
            offset: Pagination offset

        Returns:
            Tuple of (shares list, total count)
        """
        from sqlalchemy import func

        query = select(SharedContent).where(SharedContent.workspace_id == workspace_id)

        if content_type:
            query = query.where(SharedContent.content_type == content_type.value)

        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar() or 0

        # Apply pagination and ordering
        query = query.order_by(SharedContent.created_at.desc()).offset(offset).limit(limit)
        result = await db.execute(query)
        shares = list(result.scalars().all())

        return shares, total

    async def revoke_share(
        self,
        db: AsyncSession,
        token: str,
        user_id: UUID,
    ) -> None:
        """
        Revoke a share link.

        Args:
            db: Database session
            token: Share token
            user_id: User requesting revocation

        Raises:
            ShareNotFoundError: If share not found or user doesn't own it
        """
        share = await self.get_share_by_token(db, token)

        # Only creator can revoke
        if share.created_by != user_id:
            raise ShareNotFoundError("Share not found")  # Don't reveal existence

        await db.delete(share)
        await db.flush()

        logger.info(f"User {user_id} revoked share link {token[:8]}...")

    async def update_share(
        self,
        db: AsyncSession,
        token: str,
        user_id: UUID,
        visibility: ShareVisibility | None = None,
        password: str | None = None,
        clear_password: bool = False,
        expires_in_days: int | None = None,
        clear_expiration: bool = False,
    ) -> SharedContent:
        """
        Update a share link's settings.

        Args:
            db: Database session
            token: Share token
            user_id: User requesting update
            visibility: New visibility level
            password: New password (or None to keep existing)
            clear_password: If True, removes password protection
            expires_in_days: New expiration (days from now)
            clear_expiration: If True, removes expiration

        Returns:
            Updated SharedContent

        Raises:
            ShareNotFoundError: If share not found or user doesn't own it
        """
        share = await self.get_share_by_token(db, token)

        # Only creator can update
        if share.created_by != user_id:
            raise ShareNotFoundError("Share not found")

        if visibility:
            share.visibility = visibility.value

        if password:
            share.password_hash = self._hash_password(password)
        elif clear_password:
            share.password_hash = None

        if expires_in_days:
            share.expires_at = datetime.now(UTC) + timedelta(days=expires_in_days)
        elif clear_expiration:
            share.expires_at = None

        await db.flush()

        logger.info(f"User {user_id} updated share link {token[:8]}...")
        return share

    async def get_creator_username(
        self,
        db: AsyncSession,
        share: SharedContent,
    ) -> str:
        """
        Get the username of the share creator.

        Args:
            db: Database session
            share: SharedContent

        Returns:
            Creator's username
        """
        user = await db.get(User, share.created_by)
        return user.username if user else "Unknown"


@lru_cache(maxsize=1)
def get_sharing_service() -> SharingService:
    """Get or create the SharingService singleton."""
    return SharingService()
