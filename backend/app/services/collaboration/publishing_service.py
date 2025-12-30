"""
PublishingService - Manage published maps.

Handles:
- Publishing maps with custom URL slugs
- Map configuration storage
- Embed code generation
- View count tracking
"""
import logging
import re
import secrets
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.collaboration import PublishedMap, generate_slug
from app.models.user import User

logger = logging.getLogger(__name__)


class PublishingServiceError(Exception):
    """Base exception for PublishingService errors."""
    pass


class PublishedMapNotFoundError(PublishingServiceError):
    """Raised when a published map is not found."""
    pass


class SlugAlreadyExistsError(PublishingServiceError):
    """Raised when a slug is already taken."""

    def __init__(self, message: str, slug: str):
        super().__init__(message)
        self.slug = slug


class PublishingAccessDeniedError(PublishingServiceError):
    """Raised when user doesn't have access to a published map."""
    pass


class PublishingService:
    """
    Manage published maps.

    Provides methods for:
    - Publishing maps with custom slugs
    - Managing map configurations
    - Generating embed codes
    """

    def _validate_slug(self, slug: str) -> bool:
        """Validate a custom slug."""
        # Must be lowercase alphanumeric with hyphens, 3-80 chars
        pattern = r'^[a-z0-9][a-z0-9-]*[a-z0-9]$'
        if len(slug) < 3 or len(slug) > 80:
            return False
        if not re.match(pattern, slug):
            return False
        # No consecutive hyphens
        if '--' in slug:
            return False
        return True

    async def _is_slug_available(
        self,
        db: AsyncSession,
        slug: str,
        exclude_id: UUID | None = None,
    ) -> bool:
        """Check if a slug is available."""
        query = select(PublishedMap).where(PublishedMap.slug == slug)
        if exclude_id:
            query = query.where(PublishedMap.id != exclude_id)
        result = await db.execute(query)
        return result.scalar_one_or_none() is None

    async def publish_map(
        self,
        db: AsyncSession,
        creator_id: UUID,
        title: str,
        config: dict[str, Any],
        description: str | None = None,
        workspace_id: UUID | None = None,
        is_public: bool = False,
        custom_slug: str | None = None,
    ) -> PublishedMap:
        """
        Publish a new map.

        Args:
            db: Database session
            creator_id: User publishing the map
            title: Map title
            config: Map configuration (center, zoom, layers, style)
            description: Optional description
            workspace_id: Optional workspace context
            is_public: Whether map is publicly listed
            custom_slug: Optional custom URL slug

        Returns:
            Created PublishedMap

        Raises:
            SlugAlreadyExistsError: If custom slug is taken
        """
        # Generate or validate slug
        if custom_slug:
            if not self._validate_slug(custom_slug):
                raise ValueError(f"Invalid slug format: {custom_slug}")
            if not await self._is_slug_available(db, custom_slug):
                raise SlugAlreadyExistsError(
                    f"Slug '{custom_slug}' is already taken",
                    slug=custom_slug,
                )
            slug = custom_slug
        else:
            # Generate slug from title
            slug = generate_slug(title)
            # Ensure uniqueness (should be guaranteed by random suffix, but check anyway)
            while not await self._is_slug_available(db, slug):
                slug = generate_slug(title)

        published_map = PublishedMap(
            workspace_id=workspace_id,
            title=title,
            description=description,
            slug=slug,
            config=config,
            is_public=is_public,
            created_by=creator_id,
        )
        db.add(published_map)
        await db.flush()

        logger.info(
            f"User {creator_id} published map '{title}' with slug '{slug}'"
        )
        return published_map

    async def get_map_by_slug(
        self,
        db: AsyncSession,
        slug: str,
    ) -> PublishedMap:
        """
        Get a published map by its slug.

        Args:
            db: Database session
            slug: Map slug

        Returns:
            PublishedMap

        Raises:
            PublishedMapNotFoundError: If map not found
        """
        query = select(PublishedMap).where(PublishedMap.slug == slug)
        result = await db.execute(query)
        published_map = result.scalar_one_or_none()

        if not published_map:
            raise PublishedMapNotFoundError(f"Published map '{slug}' not found")

        return published_map

    async def get_map_by_id(
        self,
        db: AsyncSession,
        map_id: UUID,
    ) -> PublishedMap:
        """
        Get a published map by ID.

        Args:
            db: Database session
            map_id: Map UUID

        Returns:
            PublishedMap

        Raises:
            PublishedMapNotFoundError: If map not found
        """
        published_map = await db.get(PublishedMap, map_id)
        if not published_map:
            raise PublishedMapNotFoundError(f"Published map {map_id} not found")
        return published_map

    async def update_map(
        self,
        db: AsyncSession,
        slug: str,
        user_id: UUID,
        title: str | None = None,
        description: str | None = None,
        config: dict[str, Any] | None = None,
        is_public: bool | None = None,
    ) -> PublishedMap:
        """
        Update a published map.

        Args:
            db: Database session
            slug: Map slug
            user_id: User making the update
            title: Optional new title
            description: Optional new description
            config: Optional new config
            is_public: Optional visibility change

        Returns:
            Updated PublishedMap

        Raises:
            PublishedMapNotFoundError: If map not found
            PublishingAccessDeniedError: If user doesn't own the map
        """
        published_map = await self.get_map_by_slug(db, slug)

        # Check ownership
        if published_map.created_by != user_id:
            raise PublishingAccessDeniedError(
                f"User {user_id} cannot edit map '{slug}'"
            )

        if title is not None:
            published_map.title = title
        if description is not None:
            published_map.description = description
        if config is not None:
            published_map.config = config
        if is_public is not None:
            published_map.is_public = is_public

        published_map.updated_at = datetime.now(UTC)
        await db.flush()

        logger.info(f"User {user_id} updated published map '{slug}'")
        return published_map

    async def unpublish_map(
        self,
        db: AsyncSession,
        slug: str,
        user_id: UUID,
    ) -> None:
        """
        Unpublish (delete) a map.

        Args:
            db: Database session
            slug: Map slug
            user_id: User requesting unpublish

        Raises:
            PublishedMapNotFoundError: If map not found
            PublishingAccessDeniedError: If user doesn't own the map
        """
        published_map = await self.get_map_by_slug(db, slug)

        # Check ownership
        if published_map.created_by != user_id:
            raise PublishingAccessDeniedError(
                f"User {user_id} cannot unpublish map '{slug}'"
            )

        await db.delete(published_map)
        await db.flush()

        logger.info(f"User {user_id} unpublished map '{slug}'")

    async def increment_view_count(
        self,
        db: AsyncSession,
        published_map: PublishedMap,
    ) -> None:
        """
        Increment the view count for a map.

        Args:
            db: Database session
            published_map: PublishedMap to update
        """
        published_map.view_count += 1
        await db.flush()

    async def list_public_maps(
        self,
        db: AsyncSession,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[PublishedMap], int]:
        """
        List publicly visible maps.

        Args:
            db: Database session
            search: Optional search term
            limit: Maximum results
            offset: Pagination offset

        Returns:
            Tuple of (maps list, total count)
        """
        query = select(PublishedMap).where(PublishedMap.is_public == True)  # noqa: E712

        if search:
            # Escape LIKE wildcards
            escaped_search = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            search_pattern = f"%{escaped_search.lower()}%"
            query = query.where(
                func.lower(PublishedMap.title).like(search_pattern, escape="\\") |
                func.lower(PublishedMap.description).like(search_pattern, escape="\\")
            )

        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar() or 0

        # Apply pagination and ordering
        query = (
            query
            .order_by(PublishedMap.view_count.desc(), PublishedMap.created_at.desc())
            .offset(offset)
            .limit(limit)
        )

        result = await db.execute(query)
        maps = list(result.scalars().all())

        return maps, total

    async def list_user_maps(
        self,
        db: AsyncSession,
        user_id: UUID,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[PublishedMap], int]:
        """
        List maps created by a user.

        Args:
            db: Database session
            user_id: User's UUID
            limit: Maximum results
            offset: Pagination offset

        Returns:
            Tuple of (maps list, total count)
        """
        query = select(PublishedMap).where(PublishedMap.created_by == user_id)

        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar() or 0

        # Apply pagination and ordering
        query = (
            query
            .order_by(PublishedMap.updated_at.desc())
            .offset(offset)
            .limit(limit)
        )

        result = await db.execute(query)
        maps = list(result.scalars().all())

        return maps, total

    async def list_workspace_maps(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[PublishedMap], int]:
        """
        List maps in a workspace.

        Args:
            db: Database session
            workspace_id: Workspace UUID
            limit: Maximum results
            offset: Pagination offset

        Returns:
            Tuple of (maps list, total count)
        """
        query = select(PublishedMap).where(PublishedMap.workspace_id == workspace_id)

        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar() or 0

        # Apply pagination and ordering
        query = (
            query
            .order_by(PublishedMap.updated_at.desc())
            .offset(offset)
            .limit(limit)
        )

        result = await db.execute(query)
        maps = list(result.scalars().all())

        return maps, total

    async def get_creator_username(
        self,
        db: AsyncSession,
        published_map: PublishedMap,
    ) -> str:
        """
        Get the username of the map creator.

        Args:
            db: Database session
            published_map: PublishedMap

        Returns:
            Creator's username
        """
        user = await db.get(User, published_map.created_by)
        return user.username if user else "Unknown"

    def get_embed_code(
        self,
        published_map: PublishedMap,
        base_url: str,
    ) -> str:
        """
        Generate iframe embed code for a map.

        Args:
            published_map: PublishedMap
            base_url: Base URL of the application

        Returns:
            HTML iframe code
        """
        return published_map.get_embed_code(base_url)

    def get_public_url(
        self,
        published_map: PublishedMap,
        base_url: str,
    ) -> str:
        """
        Get the public URL for a map.

        Args:
            published_map: PublishedMap
            base_url: Base URL of the application

        Returns:
            Public URL
        """
        return f"{base_url}/map/{published_map.slug}"


@lru_cache(maxsize=1)
def get_publishing_service() -> PublishingService:
    """Get or create the PublishingService singleton."""
    return PublishingService()
