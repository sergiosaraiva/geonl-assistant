"""
CatalogService - Browse, search, and manage observatory dataset access.

Handles:
- Listing and searching datasets
- Filtering by category, tier, tags
- Enabling/disabling datasets for users
- Tier-based access control
"""
import logging
from functools import lru_cache
from uuid import UUID

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.observatory import (
    DatasetTier,
    ObservatoryDataset,
    TIER_PERMISSIONS,
    UserObservatoryAccess,
    UserTier,
)
from app.models.user import User

logger = logging.getLogger(__name__)


class CatalogServiceError(Exception):
    """Base exception for CatalogService errors."""
    pass


class DatasetNotFoundError(CatalogServiceError):
    """Raised when a dataset is not found."""
    pass


class TierAccessDeniedError(CatalogServiceError):
    """Raised when user's tier doesn't allow access to a dataset."""

    def __init__(self, message: str, required_tier: str):
        super().__init__(message)
        self.required_tier = required_tier


class MaxDatasetsExceededError(CatalogServiceError):
    """Raised when user has reached maximum enabled datasets for their tier."""

    def __init__(self, message: str, max_allowed: int):
        super().__init__(message)
        self.max_allowed = max_allowed


class CatalogService:
    """
    Manage observatory dataset catalog and user access.

    Provides methods for:
    - Listing and searching datasets
    - Enabling/disabling datasets for users
    - Checking tier-based access permissions
    """

    @staticmethod
    def _escape_like_pattern(pattern: str) -> str:
        """
        Escape special characters in LIKE patterns.

        Prevents users from using SQL LIKE wildcards (% and _) to match
        unintended patterns in search queries.

        Args:
            pattern: Raw user input pattern

        Returns:
            Escaped pattern safe for LIKE queries
        """
        return pattern.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    async def list_datasets(
        self,
        db: AsyncSession,
        user_id: UUID | None = None,
        category: str | None = None,
        tier: str | None = None,
        geometry_type: str | None = None,
        tags: list[str] | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
        include_premium: bool = True,
    ) -> tuple[list[ObservatoryDataset], int]:
        """
        List datasets with optional filtering.

        Args:
            db: Database session
            user_id: Optional user ID to check tier access
            category: Filter by category
            tier: Filter by tier (free, pro, enterprise)
            geometry_type: Filter by geometry type
            tags: Filter by any matching tags
            search: Search term for name, description, tags
            limit: Maximum results to return
            offset: Number of results to skip
            include_premium: Whether to include premium datasets user can't access

        Returns:
            Tuple of (datasets list, total count)
        """
        # Get user tier if user_id provided
        user_tier = UserTier.FREE
        if user_id:
            user = await db.get(User, user_id)
            if user:
                user_tier = UserTier(user.tier)

        allowed_tiers = TIER_PERMISSIONS[user_tier]["allowed_dataset_tiers"]

        # Build base query
        query = select(ObservatoryDataset).where(
            ObservatoryDataset.is_active == True  # noqa: E712
        )

        # Apply filters
        if category:
            query = query.where(ObservatoryDataset.category == category)

        if tier:
            query = query.where(ObservatoryDataset.tier == tier)
        elif not include_premium:
            # Only show datasets user can access
            tier_values = [t.value for t in allowed_tiers]
            query = query.where(ObservatoryDataset.tier.in_(tier_values))

        if geometry_type:
            query = query.where(ObservatoryDataset.geometry_type == geometry_type)

        if tags:
            # Match any of the provided tags
            query = query.where(ObservatoryDataset.tags.overlap(tags))

        if search:
            # Escape LIKE wildcards to prevent pattern injection
            escaped_search = self._escape_like_pattern(search.lower())
            search_pattern = f"%{escaped_search}%"
            query = query.where(
                or_(
                    func.lower(ObservatoryDataset.name).like(search_pattern, escape="\\"),
                    func.lower(ObservatoryDataset.description).like(search_pattern, escape="\\"),
                    func.lower(ObservatoryDataset.slug).like(search_pattern, escape="\\"),
                    # Search in tags array
                    func.array_to_string(ObservatoryDataset.tags, " ").ilike(search_pattern, escape="\\"),
                )
            )

        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar() or 0

        # Apply pagination and ordering
        query = query.order_by(
            ObservatoryDataset.tier,  # Free first
            ObservatoryDataset.category,
            ObservatoryDataset.name,
        ).offset(offset).limit(limit)

        result = await db.execute(query)
        datasets = list(result.scalars().all())

        return datasets, total

    async def get_dataset(
        self,
        db: AsyncSession,
        dataset_id: UUID | None = None,
        slug: str | None = None,
    ) -> ObservatoryDataset:
        """
        Get a single dataset by ID or slug.

        Args:
            db: Database session
            dataset_id: Dataset UUID
            slug: Dataset slug

        Returns:
            ObservatoryDataset

        Raises:
            DatasetNotFoundError: If dataset not found
            ValueError: If neither dataset_id nor slug provided
        """
        if not dataset_id and not slug:
            raise ValueError("Either dataset_id or slug must be provided")

        query = select(ObservatoryDataset).where(
            ObservatoryDataset.is_active == True  # noqa: E712
        )

        if dataset_id:
            query = query.where(ObservatoryDataset.id == dataset_id)
        else:
            query = query.where(ObservatoryDataset.slug == slug)

        result = await db.execute(query)
        dataset = result.scalar_one_or_none()

        if not dataset:
            raise DatasetNotFoundError(
                f"Dataset {'with ID ' + str(dataset_id) if dataset_id else slug} not found"
            )

        return dataset

    async def get_categories(self, db: AsyncSession) -> list[str]:
        """
        Get all unique dataset categories.

        Args:
            db: Database session

        Returns:
            List of category names
        """
        query = (
            select(ObservatoryDataset.category)
            .where(ObservatoryDataset.is_active == True)  # noqa: E712
            .distinct()
            .order_by(ObservatoryDataset.category)
        )

        result = await db.execute(query)
        return [row[0] for row in result.fetchall() if row[0]]

    async def get_tiers(self, db: AsyncSession) -> list[str]:
        """
        Get all unique dataset tiers that have active datasets.

        Args:
            db: Database session

        Returns:
            List of tier values
        """
        query = (
            select(ObservatoryDataset.tier)
            .where(ObservatoryDataset.is_active == True)  # noqa: E712
            .distinct()
            .order_by(ObservatoryDataset.tier)
        )

        result = await db.execute(query)
        return [row[0] for row in result.fetchall() if row[0]]

    async def enable_dataset(
        self,
        db: AsyncSession,
        user_id: UUID,
        dataset_id: UUID | None = None,
        slug: str | None = None,
    ) -> ObservatoryDataset:
        """
        Enable a dataset for a user.

        Args:
            db: Database session
            user_id: User's UUID
            dataset_id: Dataset UUID
            slug: Dataset slug (alternative to dataset_id)

        Returns:
            Enabled ObservatoryDataset

        Raises:
            DatasetNotFoundError: If dataset not found
            TierAccessDeniedError: If user's tier doesn't allow access
            MaxDatasetsExceededError: If user has reached max enabled datasets
        """
        # Get the dataset
        dataset = await self.get_dataset(db, dataset_id, slug)

        # Get user and check tier permissions
        user = await db.get(User, user_id)
        if not user:
            raise DatasetNotFoundError(f"User {user_id} not found")

        user_tier = UserTier(user.tier)
        allowed_tiers = TIER_PERMISSIONS[user_tier]["allowed_dataset_tiers"]
        dataset_tier = DatasetTier(dataset.tier)

        if dataset_tier not in allowed_tiers:
            raise TierAccessDeniedError(
                f"Dataset '{dataset.name}' requires {dataset.tier} tier or higher",
                required_tier=dataset.tier,
            )

        # Check max datasets limit
        max_datasets = TIER_PERMISSIONS[user_tier]["max_enabled_datasets"]
        if max_datasets != -1:  # -1 means unlimited
            count_query = select(func.count()).where(
                UserObservatoryAccess.user_id == user_id
            )
            current_count = (await db.execute(count_query)).scalar() or 0

            if current_count >= max_datasets:
                raise MaxDatasetsExceededError(
                    f"Maximum enabled datasets ({max_datasets}) reached for {user.tier} tier",
                    max_allowed=max_datasets,
                )

        # Check if already enabled
        existing = await db.execute(
            select(UserObservatoryAccess).where(
                UserObservatoryAccess.user_id == user_id,
                UserObservatoryAccess.dataset_id == dataset.id,
            )
        )
        if existing.scalar_one_or_none():
            logger.info(f"Dataset {dataset.id} already enabled for user {user_id}")
            return dataset

        # Enable the dataset
        access = UserObservatoryAccess(user_id=user_id, dataset_id=dataset.id)
        db.add(access)
        await db.flush()

        logger.info(f"User {user_id} enabled dataset {dataset.id} ({dataset.name})")
        return dataset

    async def disable_dataset(
        self,
        db: AsyncSession,
        user_id: UUID,
        dataset_id: UUID | None = None,
        slug: str | None = None,
    ) -> None:
        """
        Disable a dataset for a user.

        Args:
            db: Database session
            user_id: User's UUID
            dataset_id: Dataset UUID
            slug: Dataset slug (alternative to dataset_id)
        """
        # Get the dataset to verify it exists
        dataset = await self.get_dataset(db, dataset_id, slug)

        await db.execute(
            delete(UserObservatoryAccess).where(
                UserObservatoryAccess.user_id == user_id,
                UserObservatoryAccess.dataset_id == dataset.id,
            )
        )

        logger.info(f"User {user_id} disabled dataset {dataset.id} ({dataset.name})")

    async def get_enabled_datasets(
        self,
        db: AsyncSession,
        user_id: UUID,
    ) -> list[tuple[ObservatoryDataset, UserObservatoryAccess]]:
        """
        Get all datasets enabled by a user.

        Args:
            db: Database session
            user_id: User's UUID

        Returns:
            List of (dataset, access) tuples
        """
        query = (
            select(ObservatoryDataset, UserObservatoryAccess)
            .join(UserObservatoryAccess)
            .where(
                UserObservatoryAccess.user_id == user_id,
                ObservatoryDataset.is_active == True,  # noqa: E712
            )
            .order_by(ObservatoryDataset.category, ObservatoryDataset.name)
        )

        result = await db.execute(query)
        return list(result.fetchall())

    async def is_dataset_enabled(
        self,
        db: AsyncSession,
        user_id: UUID,
        dataset_id: UUID,
    ) -> bool:
        """
        Check if a dataset is enabled for a user.

        Args:
            db: Database session
            user_id: User's UUID
            dataset_id: Dataset UUID

        Returns:
            True if enabled
        """
        query = select(UserObservatoryAccess).where(
            UserObservatoryAccess.user_id == user_id,
            UserObservatoryAccess.dataset_id == dataset_id,
        )
        result = await db.execute(query)
        return result.scalar_one_or_none() is not None

    async def get_enabled_table_names(
        self,
        db: AsyncSession,
        user_id: UUID,
    ) -> frozenset[str]:
        """
        Get PostGIS table names for all enabled observatory datasets.

        This method is used by the SQL validator to build the dynamic
        table allowlist.

        Args:
            db: Database session
            user_id: User's UUID

        Returns:
            Frozenset of table names (e.g., {"observatory_demographics_census_tracts"})
        """
        query = (
            select(ObservatoryDataset.category, ObservatoryDataset.slug)
            .join(UserObservatoryAccess)
            .where(
                UserObservatoryAccess.user_id == user_id,
                ObservatoryDataset.is_active == True,  # noqa: E712
            )
        )

        result = await db.execute(query)
        table_names = set()

        for row in result.fetchall():
            category, slug = row
            # Build table name: observatory_{category}_{slug}
            safe_category = category.lower().replace("-", "_").replace(" ", "_")
            safe_slug = slug.lower().replace("-", "_").replace(" ", "_")
            table_names.add(f"observatory_{safe_category}_{safe_slug}")

        return frozenset(table_names)

    async def can_user_access_dataset(
        self,
        db: AsyncSession,
        user_id: UUID,
        dataset_id: UUID,
    ) -> tuple[bool, str | None]:
        """
        Check if a user can access a specific dataset based on their tier.

        Args:
            db: Database session
            user_id: User's UUID
            dataset_id: Dataset UUID

        Returns:
            Tuple of (can_access, reason_if_denied)
        """
        # Get dataset
        dataset = await db.get(ObservatoryDataset, dataset_id)
        if not dataset:
            return False, "Dataset not found"

        # Get user
        user = await db.get(User, user_id)
        if not user:
            return False, "User not found"

        user_tier = UserTier(user.tier)
        allowed_tiers = TIER_PERMISSIONS[user_tier]["allowed_dataset_tiers"]
        dataset_tier = DatasetTier(dataset.tier)

        if dataset_tier not in allowed_tiers:
            return False, f"Requires {dataset.tier} tier or higher"

        return True, None


@lru_cache(maxsize=1)
def get_catalog_service() -> CatalogService:
    """Get or create the CatalogService singleton."""
    return CatalogService()
