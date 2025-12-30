"""
Tests for QuotaService.
"""
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.layers import UserStorage
from app.services.layers.quota_service import (
    FREE_TIER_MAX_BYTES,
    FREE_TIER_MAX_LAYERS,
    PRO_TIER_MAX_BYTES,
    PRO_TIER_MAX_LAYERS,
    QuotaError,
    QuotaService,
    get_quota_service,
)


class TestQuotaService:
    """Tests for QuotaService functionality."""

    @pytest.fixture
    def service(self):
        """Get a QuotaService instance."""
        return QuotaService()

    @pytest.fixture
    def mock_db(self):
        """Create a mock database session."""
        db = AsyncMock()
        db.execute = AsyncMock()
        db.add = MagicMock()
        db.flush = AsyncMock()
        return db

    @pytest.fixture
    def user_id(self):
        """Get a sample user ID."""
        return uuid.uuid4()

    @pytest.fixture
    def mock_storage(self, user_id):
        """Create a mock UserStorage."""
        storage = UserStorage(
            user_id=user_id,
            layers_count=1,
            total_bytes=5 * 1024 * 1024,  # 5MB
            max_layers=FREE_TIER_MAX_LAYERS,
            max_bytes=FREE_TIER_MAX_BYTES,
        )
        return storage

    async def test_get_quota_info(self, service, mock_db, user_id, mock_storage):
        """Test getting quota info."""
        # Setup mock to return storage
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_storage
        mock_db.execute.return_value = mock_result

        quota = await service.get_quota_info(mock_db, user_id)

        assert quota.layers_used == 1
        assert quota.layers_max == FREE_TIER_MAX_LAYERS
        assert quota.storage_used_mb == 5.0
        assert quota.storage_max_mb == FREE_TIER_MAX_BYTES / (1024 * 1024)

    async def test_check_can_upload_within_quota(self, service, mock_db, user_id, mock_storage):
        """Test that upload is allowed within quota."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_storage
        mock_db.execute.return_value = mock_result

        # Try to add 2MB file (5MB + 2MB = 7MB, under 10MB limit)
        can_upload, error = await service.check_can_upload(mock_db, user_id, 2 * 1024 * 1024)

        assert can_upload is True
        assert error is None

    async def test_check_can_upload_exceeds_storage(self, service, mock_db, user_id, mock_storage):
        """Test that upload is denied when storage would be exceeded."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_storage
        mock_db.execute.return_value = mock_result

        # Try to add 6MB file (5MB + 6MB = 11MB, over 10MB limit)
        can_upload, error = await service.check_can_upload(mock_db, user_id, 6 * 1024 * 1024)

        assert can_upload is False
        assert error is not None
        assert "Storage" in error

    async def test_check_can_upload_exceeds_layers(self, service, mock_db, user_id):
        """Test that upload is denied when layer limit reached."""
        # Create storage at layer limit
        storage = UserStorage(
            user_id=user_id,
            layers_count=3,  # At limit
            total_bytes=1024,  # Small
            max_layers=FREE_TIER_MAX_LAYERS,
            max_bytes=FREE_TIER_MAX_BYTES,
        )

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = storage
        mock_db.execute.return_value = mock_result

        can_upload, error = await service.check_can_upload(mock_db, user_id, 1024)

        assert can_upload is False
        assert error is not None
        assert "Layer" in error or "limit" in error

    async def test_add_layer_usage_updates_quota(self, service, mock_db, user_id, mock_storage):
        """Test that adding layer updates quota."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_storage
        mock_db.execute.return_value = mock_result

        initial_count = mock_storage.layers_count
        initial_bytes = mock_storage.total_bytes

        quota = await service.add_layer_usage(mock_db, user_id, 1 * 1024 * 1024)

        assert mock_storage.layers_count == initial_count + 1
        assert mock_storage.total_bytes == initial_bytes + 1 * 1024 * 1024

    async def test_add_layer_usage_raises_on_quota_exceeded(self, service, mock_db, user_id):
        """Test that adding layer raises error when quota exceeded."""
        # Create storage at layer limit
        storage = UserStorage(
            user_id=user_id,
            layers_count=3,
            total_bytes=1024,
            max_layers=FREE_TIER_MAX_LAYERS,
            max_bytes=FREE_TIER_MAX_BYTES,
        )

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = storage
        mock_db.execute.return_value = mock_result

        with pytest.raises(QuotaError):
            await service.add_layer_usage(mock_db, user_id, 1024)

    async def test_remove_layer_usage(self, service, mock_db, user_id, mock_storage):
        """Test that removing layer updates quota."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_storage
        mock_db.execute.return_value = mock_result

        initial_count = mock_storage.layers_count
        initial_bytes = mock_storage.total_bytes

        quota = await service.remove_layer_usage(mock_db, user_id, 1 * 1024 * 1024)

        assert mock_storage.layers_count == initial_count - 1
        assert mock_storage.total_bytes == initial_bytes - 1 * 1024 * 1024

    async def test_remove_layer_usage_doesnt_go_negative(self, service, mock_db, user_id):
        """Test that removing layer doesn't result in negative values."""
        storage = UserStorage(
            user_id=user_id,
            layers_count=0,
            total_bytes=0,
            max_layers=FREE_TIER_MAX_LAYERS,
            max_bytes=FREE_TIER_MAX_BYTES,
        )

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = storage
        mock_db.execute.return_value = mock_result

        quota = await service.remove_layer_usage(mock_db, user_id, 1 * 1024 * 1024)

        assert storage.layers_count == 0
        assert storage.total_bytes == 0

    async def test_upgrade_to_pro(self, service, mock_db, user_id, mock_storage):
        """Test upgrading to Pro tier."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_storage
        mock_db.execute.return_value = mock_result

        quota = await service.upgrade_to_pro(mock_db, user_id)

        assert mock_storage.max_layers == PRO_TIER_MAX_LAYERS
        assert mock_storage.max_bytes == PRO_TIER_MAX_BYTES
        assert quota.layers_max == PRO_TIER_MAX_LAYERS

    async def test_creates_storage_if_not_exists(self, service, mock_db, user_id):
        """Test that storage is created if it doesn't exist."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        storage = await service.get_or_create_storage(mock_db, user_id)

        # Should have called db.add with a new UserStorage
        mock_db.add.assert_called_once()
        added_storage = mock_db.add.call_args[0][0]
        assert isinstance(added_storage, UserStorage)
        assert added_storage.user_id == user_id
        assert added_storage.layers_count == 0
        assert added_storage.total_bytes == 0


class TestQuotaServiceSingleton:
    """Tests for singleton pattern."""

    def test_get_quota_service_returns_same_instance(self):
        """Test that get_quota_service returns singleton."""
        s1 = get_quota_service()
        s2 = get_quota_service()
        assert s1 is s2
