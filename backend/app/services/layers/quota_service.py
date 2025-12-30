"""
QuotaService - Manage user storage and layer quotas.

Handles:
- Creating initial quota records for users
- Checking quota availability
- Updating usage after uploads/deletions
- Enforcing tier-based limits
"""
import logging
from functools import lru_cache
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.layers import UserStorage
from app.schemas.layers import QuotaInfo

logger = logging.getLogger(__name__)

# Tier limits
FREE_TIER_MAX_LAYERS = 3
FREE_TIER_MAX_BYTES = 10 * 1024 * 1024  # 10MB

PRO_TIER_MAX_LAYERS = 20
PRO_TIER_MAX_BYTES = 100 * 1024 * 1024  # 100MB


class QuotaError(Exception):
    """Raised when quota is exceeded."""

    def __init__(self, message: str, current: int, limit: int):
        super().__init__(message)
        self.message = message
        self.current = current
        self.limit = limit


class QuotaService:
    """
    Manage user storage and layer quotas.

    Provides methods for:
    - Checking if user can upload a file
    - Getting current quota status
    - Updating usage after upload/delete
    - Managing tier-based limits
    """

    async def get_or_create_storage(
        self,
        db: AsyncSession,
        user_id: UUID,
    ) -> UserStorage:
        """
        Get or create storage record for a user.

        Args:
            db: Database session
            user_id: User's UUID

        Returns:
            UserStorage record
        """
        result = await db.execute(
            select(UserStorage).where(UserStorage.user_id == user_id)
        )
        storage = result.scalar_one_or_none()

        if storage is None:
            storage = UserStorage(
                user_id=user_id,
                layers_count=0,
                total_bytes=0,
                max_layers=FREE_TIER_MAX_LAYERS,
                max_bytes=FREE_TIER_MAX_BYTES,
            )
            db.add(storage)
            await db.flush()
            logger.info(f"Created storage record for user {user_id}")

        return storage

    async def get_quota_info(
        self,
        db: AsyncSession,
        user_id: UUID,
    ) -> QuotaInfo:
        """
        Get current quota information for a user.

        Args:
            db: Database session
            user_id: User's UUID

        Returns:
            QuotaInfo with current usage and limits
        """
        storage = await self.get_or_create_storage(db, user_id)

        return QuotaInfo(
            layers_used=storage.layers_count,
            layers_max=storage.max_layers,
            storage_used_mb=storage.storage_used_mb,
            storage_max_mb=storage.storage_max_mb,
        )

    async def check_can_upload(
        self,
        db: AsyncSession,
        user_id: UUID,
        file_size_bytes: int,
    ) -> tuple[bool, str | None]:
        """
        Check if user can upload a file of given size.

        Args:
            db: Database session
            user_id: User's UUID
            file_size_bytes: Size of file to upload

        Returns:
            Tuple of (can_upload, error_message)
        """
        storage = await self.get_or_create_storage(db, user_id)
        return storage.can_add_layer(file_size_bytes)

    async def add_layer_usage(
        self,
        db: AsyncSession,
        user_id: UUID,
        file_size_bytes: int,
    ) -> QuotaInfo:
        """
        Add usage for a new layer.

        Args:
            db: Database session
            user_id: User's UUID
            file_size_bytes: Size of the new layer

        Returns:
            Updated QuotaInfo

        Raises:
            QuotaError: If adding would exceed quota
        """
        storage = await self.get_or_create_storage(db, user_id)

        # Check quota
        can_add, error = storage.can_add_layer(file_size_bytes)
        if not can_add:
            raise QuotaError(
                message=error or "Quota exceeded",
                current=storage.total_bytes,
                limit=storage.max_bytes,
            )

        # Update usage
        storage.layers_count += 1
        storage.total_bytes += file_size_bytes

        await db.flush()
        logger.info(
            f"Added layer usage for user {user_id}: "
            f"layers={storage.layers_count}/{storage.max_layers}, "
            f"bytes={storage.total_bytes}/{storage.max_bytes}"
        )

        return QuotaInfo(
            layers_used=storage.layers_count,
            layers_max=storage.max_layers,
            storage_used_mb=storage.storage_used_mb,
            storage_max_mb=storage.storage_max_mb,
        )

    async def remove_layer_usage(
        self,
        db: AsyncSession,
        user_id: UUID,
        file_size_bytes: int,
    ) -> QuotaInfo:
        """
        Remove usage when a layer is deleted.

        Args:
            db: Database session
            user_id: User's UUID
            file_size_bytes: Size of the deleted layer

        Returns:
            Updated QuotaInfo
        """
        storage = await self.get_or_create_storage(db, user_id)

        # Update usage (ensure non-negative)
        storage.layers_count = max(0, storage.layers_count - 1)
        storage.total_bytes = max(0, storage.total_bytes - file_size_bytes)

        await db.flush()
        logger.info(
            f"Removed layer usage for user {user_id}: "
            f"layers={storage.layers_count}/{storage.max_layers}, "
            f"bytes={storage.total_bytes}/{storage.max_bytes}"
        )

        return QuotaInfo(
            layers_used=storage.layers_count,
            layers_max=storage.max_layers,
            storage_used_mb=storage.storage_used_mb,
            storage_max_mb=storage.storage_max_mb,
        )

    async def upgrade_to_pro(
        self,
        db: AsyncSession,
        user_id: UUID,
    ) -> QuotaInfo:
        """
        Upgrade user to Pro tier limits.

        Args:
            db: Database session
            user_id: User's UUID

        Returns:
            Updated QuotaInfo with Pro limits
        """
        storage = await self.get_or_create_storage(db, user_id)

        storage.max_layers = PRO_TIER_MAX_LAYERS
        storage.max_bytes = PRO_TIER_MAX_BYTES

        await db.flush()
        logger.info(f"Upgraded user {user_id} to Pro tier")

        return QuotaInfo(
            layers_used=storage.layers_count,
            layers_max=storage.max_layers,
            storage_used_mb=storage.storage_used_mb,
            storage_max_mb=storage.storage_max_mb,
        )

    async def calculate_quota_after_upload(
        self,
        db: AsyncSession,
        user_id: UUID,
        file_size_bytes: int,
    ) -> QuotaInfo:
        """
        Calculate what quota would look like after upload (preview).

        Args:
            db: Database session
            user_id: User's UUID
            file_size_bytes: Size of the file to upload

        Returns:
            QuotaInfo showing state after upload
        """
        storage = await self.get_or_create_storage(db, user_id)

        new_layers = storage.layers_count + 1
        new_bytes = storage.total_bytes + file_size_bytes

        return QuotaInfo(
            layers_used=new_layers,
            layers_max=storage.max_layers,
            storage_used_mb=new_bytes / (1024 * 1024),
            storage_max_mb=storage.storage_max_mb,
        )


@lru_cache(maxsize=1)
def get_quota_service() -> QuotaService:
    """Get or create the QuotaService singleton."""
    return QuotaService()
