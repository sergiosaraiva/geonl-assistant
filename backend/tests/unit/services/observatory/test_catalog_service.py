"""
Unit tests for app/services/observatory/catalog_service.py - Observatory Catalog Service.
"""
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.models.observatory import DatasetTier, ObservatoryDataset, UserTier
from app.services.observatory.catalog_service import (
    CatalogService,
    DatasetNotFoundError,
    MaxDatasetsExceededError,
    TierAccessDeniedError,
    get_catalog_service,
)


@pytest.fixture
def catalog_service():
    """Create a catalog service instance."""
    return CatalogService()


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    db = AsyncMock()
    db.execute = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.get = AsyncMock()
    return db


@pytest.fixture
def free_user():
    """Create a free tier user."""
    user = MagicMock()
    user.id = uuid4()
    user.email = "free@example.com"
    user.tier = UserTier.FREE.value
    return user


@pytest.fixture
def pro_user():
    """Create a pro tier user."""
    user = MagicMock()
    user.id = uuid4()
    user.email = "pro@example.com"
    user.tier = UserTier.PRO.value
    return user


@pytest.fixture
def enterprise_user():
    """Create an enterprise tier user."""
    user = MagicMock()
    user.id = uuid4()
    user.email = "enterprise@example.com"
    user.tier = UserTier.ENTERPRISE.value
    return user


@pytest.fixture
def free_dataset():
    """Create a free tier dataset."""
    dataset = ObservatoryDataset(
        id=uuid4(),
        name="US Census Tracts",
        slug="us-census-tracts",
        description="Census tract boundaries",
        category="demographics",
        tier=DatasetTier.FREE.value,
        geometry_type="Polygon",
        is_active=True,
        schema=[],
        created_at=datetime.now(UTC),
    )
    return dataset


@pytest.fixture
def pro_dataset():
    """Create a pro tier dataset."""
    dataset = ObservatoryDataset(
        id=uuid4(),
        name="Satellite Imagery",
        slug="satellite-imagery",
        description="High-res satellite data",
        category="imagery",
        tier=DatasetTier.PRO.value,
        geometry_type="Raster",
        is_active=True,
        schema=[],
        created_at=datetime.now(UTC),
    )
    return dataset


@pytest.fixture
def enterprise_dataset():
    """Create an enterprise tier dataset."""
    dataset = ObservatoryDataset(
        id=uuid4(),
        name="Real-time Traffic",
        slug="realtime-traffic",
        description="Real-time traffic flow",
        category="transportation",
        tier=DatasetTier.ENTERPRISE.value,
        geometry_type="LineString",
        is_active=True,
        schema=[],
        created_at=datetime.now(UTC),
    )
    return dataset


class TestCatalogServiceListDatasets:
    """Tests for list_datasets method."""

    @pytest.mark.asyncio
    async def test_list_datasets_no_filters(self, catalog_service, mock_db):
        """List all datasets without filters."""
        mock_datasets = [MagicMock(), MagicMock()]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_datasets

        # Mock count query
        count_mock = MagicMock()
        count_mock.scalar.return_value = 2

        mock_db.execute.side_effect = [count_mock, mock_result]

        datasets, total = await catalog_service.list_datasets(mock_db)

        assert len(datasets) == 2
        assert total == 2
        assert mock_db.execute.call_count == 2

    @pytest.mark.asyncio
    async def test_list_datasets_filter_by_category(self, catalog_service, mock_db):
        """Filter datasets by category."""
        mock_datasets = [MagicMock()]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_datasets

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.execute.side_effect = [count_mock, mock_result]

        datasets, total = await catalog_service.list_datasets(
            mock_db,
            category="demographics"
        )

        assert len(datasets) == 1
        assert total == 1

    @pytest.mark.asyncio
    async def test_list_datasets_filter_by_tier(self, catalog_service, mock_db):
        """Filter datasets by tier."""
        mock_datasets = [MagicMock()]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_datasets

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.execute.side_effect = [count_mock, mock_result]

        datasets, total = await catalog_service.list_datasets(
            mock_db,
            tier=DatasetTier.FREE.value
        )

        assert len(datasets) == 1

    @pytest.mark.asyncio
    async def test_list_datasets_filter_by_tags(self, catalog_service, mock_db):
        """Filter datasets by tags."""
        mock_datasets = [MagicMock()]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_datasets

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.execute.side_effect = [count_mock, mock_result]

        datasets, total = await catalog_service.list_datasets(
            mock_db,
            tags=["census", "demographics"]
        )

        assert len(datasets) == 1

    @pytest.mark.asyncio
    async def test_list_datasets_search(self, catalog_service, mock_db):
        """Search datasets by text."""
        mock_datasets = [MagicMock()]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_datasets

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.execute.side_effect = [count_mock, mock_result]

        datasets, total = await catalog_service.list_datasets(
            mock_db,
            search="census"
        )

        assert len(datasets) == 1

    @pytest.mark.asyncio
    async def test_list_datasets_pagination(self, catalog_service, mock_db):
        """Test pagination parameters."""
        mock_datasets = [MagicMock(), MagicMock()]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_datasets

        count_mock = MagicMock()
        count_mock.scalar.return_value = 10

        mock_db.execute.side_effect = [count_mock, mock_result]

        datasets, total = await catalog_service.list_datasets(
            mock_db,
            limit=2,
            offset=0
        )

        assert len(datasets) == 2
        assert total == 10

    @pytest.mark.asyncio
    async def test_list_datasets_exclude_premium_for_free_user(
        self, catalog_service, mock_db, free_user
    ):
        """Free user should only see free datasets when include_premium=False."""
        mock_datasets = [MagicMock()]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_datasets

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.get.return_value = free_user
        mock_db.execute.side_effect = [count_mock, mock_result]

        datasets, total = await catalog_service.list_datasets(
            mock_db,
            user_id=free_user.id,
            include_premium=False
        )

        assert len(datasets) == 1

    @pytest.mark.asyncio
    async def test_list_datasets_geometry_type_filter(self, catalog_service, mock_db):
        """Filter datasets by geometry type."""
        mock_datasets = [MagicMock()]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_datasets

        count_mock = MagicMock()
        count_mock.scalar.return_value = 1

        mock_db.execute.side_effect = [count_mock, mock_result]

        datasets, total = await catalog_service.list_datasets(
            mock_db,
            geometry_type="Point"
        )

        assert len(datasets) == 1


class TestCatalogServiceGetDataset:
    """Tests for get_dataset method."""

    @pytest.mark.asyncio
    async def test_get_dataset_by_id(self, catalog_service, mock_db, free_dataset):
        """Get dataset by ID."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = free_dataset
        mock_db.execute.return_value = mock_result

        dataset = await catalog_service.get_dataset(mock_db, dataset_id=free_dataset.id)

        assert dataset == free_dataset

    @pytest.mark.asyncio
    async def test_get_dataset_by_slug(self, catalog_service, mock_db, free_dataset):
        """Get dataset by slug."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = free_dataset
        mock_db.execute.return_value = mock_result

        dataset = await catalog_service.get_dataset(mock_db, slug=free_dataset.slug)

        assert dataset == free_dataset

    @pytest.mark.asyncio
    async def test_get_dataset_not_found(self, catalog_service, mock_db):
        """Raise error when dataset not found."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        with pytest.raises(DatasetNotFoundError):
            await catalog_service.get_dataset(mock_db, dataset_id=uuid4())

    @pytest.mark.asyncio
    async def test_get_dataset_neither_id_nor_slug(self, catalog_service, mock_db):
        """Raise ValueError when neither ID nor slug provided."""
        with pytest.raises(ValueError, match="Either dataset_id or slug must be provided"):
            await catalog_service.get_dataset(mock_db)


class TestCatalogServiceEnableDataset:
    """Tests for enable_dataset method."""

    @pytest.mark.asyncio
    async def test_enable_dataset_success(
        self, catalog_service, mock_db, free_user, free_dataset
    ):
        """Free user can enable free dataset."""
        # Mock get_dataset
        dataset_result = MagicMock()
        dataset_result.scalar_one_or_none.return_value = free_dataset

        # Mock user fetch
        mock_db.get.return_value = free_user

        # Mock enabled count check
        count_result = MagicMock()
        count_result.scalar.return_value = 0

        # Mock existing access check
        existing_result = MagicMock()
        existing_result.scalar_one_or_none.return_value = None

        mock_db.execute.side_effect = [dataset_result, count_result, existing_result]

        dataset = await catalog_service.enable_dataset(
            mock_db, free_user.id, dataset_id=free_dataset.id
        )

        assert dataset == free_dataset
        assert mock_db.add.called
        assert mock_db.flush.called

    @pytest.mark.asyncio
    async def test_enable_dataset_tier_access_denied(
        self, catalog_service, mock_db, free_user, pro_dataset
    ):
        """Free user cannot enable pro dataset."""
        dataset_result = MagicMock()
        dataset_result.scalar_one_or_none.return_value = pro_dataset

        mock_db.get.return_value = free_user
        mock_db.execute.return_value = dataset_result

        with pytest.raises(TierAccessDeniedError) as exc_info:
            await catalog_service.enable_dataset(
                mock_db, free_user.id, dataset_id=pro_dataset.id
            )

        assert exc_info.value.required_tier == DatasetTier.PRO.value

    @pytest.mark.asyncio
    async def test_enable_dataset_max_datasets_exceeded(
        self, catalog_service, mock_db, free_user, free_dataset
    ):
        """Free user cannot enable more than max allowed datasets."""
        dataset_result = MagicMock()
        dataset_result.scalar_one_or_none.return_value = free_dataset

        mock_db.get.return_value = free_user

        # Mock count query - user already at limit (10 for free tier)
        count_result = MagicMock()
        count_result.scalar.return_value = 10

        mock_db.execute.side_effect = [dataset_result, count_result]

        with pytest.raises(MaxDatasetsExceededError) as exc_info:
            await catalog_service.enable_dataset(
                mock_db, free_user.id, dataset_id=free_dataset.id
            )

        assert exc_info.value.max_allowed == 10

    @pytest.mark.asyncio
    async def test_enable_dataset_already_enabled(
        self, catalog_service, mock_db, free_user, free_dataset
    ):
        """Enabling already-enabled dataset should succeed (idempotent)."""
        dataset_result = MagicMock()
        dataset_result.scalar_one_or_none.return_value = free_dataset

        mock_db.get.return_value = free_user

        count_result = MagicMock()
        count_result.scalar.return_value = 5

        # Mock existing access - already enabled
        existing_result = MagicMock()
        existing_result.scalar_one_or_none.return_value = MagicMock()

        mock_db.execute.side_effect = [dataset_result, count_result, existing_result]

        dataset = await catalog_service.enable_dataset(
            mock_db, free_user.id, dataset_id=free_dataset.id
        )

        assert dataset == free_dataset
        # Should not add again
        assert not mock_db.add.called

    @pytest.mark.asyncio
    async def test_enable_dataset_pro_user_can_access_pro(
        self, catalog_service, mock_db, pro_user, pro_dataset
    ):
        """Pro user can enable pro dataset."""
        dataset_result = MagicMock()
        dataset_result.scalar_one_or_none.return_value = pro_dataset

        mock_db.get.return_value = pro_user

        count_result = MagicMock()
        count_result.scalar.return_value = 0

        existing_result = MagicMock()
        existing_result.scalar_one_or_none.return_value = None

        mock_db.execute.side_effect = [dataset_result, count_result, existing_result]

        dataset = await catalog_service.enable_dataset(
            mock_db, pro_user.id, dataset_id=pro_dataset.id
        )

        assert dataset == pro_dataset

    @pytest.mark.asyncio
    async def test_enable_dataset_enterprise_unlimited(
        self, catalog_service, mock_db, enterprise_user, enterprise_dataset
    ):
        """Enterprise user has unlimited dataset enables."""
        dataset_result = MagicMock()
        dataset_result.scalar_one_or_none.return_value = enterprise_dataset

        mock_db.get.return_value = enterprise_user

        # No count check needed for enterprise (unlimited = -1)
        existing_result = MagicMock()
        existing_result.scalar_one_or_none.return_value = None

        mock_db.execute.side_effect = [dataset_result, existing_result]

        dataset = await catalog_service.enable_dataset(
            mock_db, enterprise_user.id, dataset_id=enterprise_dataset.id
        )

        assert dataset == enterprise_dataset

    @pytest.mark.asyncio
    async def test_enable_dataset_user_not_found(
        self, catalog_service, mock_db, free_dataset
    ):
        """Raise error when user not found."""
        dataset_result = MagicMock()
        dataset_result.scalar_one_or_none.return_value = free_dataset

        mock_db.get.return_value = None
        mock_db.execute.return_value = dataset_result

        with pytest.raises(DatasetNotFoundError, match="User .* not found"):
            await catalog_service.enable_dataset(
                mock_db, uuid4(), dataset_id=free_dataset.id
            )

    @pytest.mark.asyncio
    async def test_enable_dataset_by_slug(
        self, catalog_service, mock_db, free_user, free_dataset
    ):
        """Enable dataset by slug instead of ID."""
        dataset_result = MagicMock()
        dataset_result.scalar_one_or_none.return_value = free_dataset

        mock_db.get.return_value = free_user

        count_result = MagicMock()
        count_result.scalar.return_value = 0

        existing_result = MagicMock()
        existing_result.scalar_one_or_none.return_value = None

        mock_db.execute.side_effect = [dataset_result, count_result, existing_result]

        dataset = await catalog_service.enable_dataset(
            mock_db, free_user.id, slug=free_dataset.slug
        )

        assert dataset == free_dataset


class TestCatalogServiceDisableDataset:
    """Tests for disable_dataset method."""

    @pytest.mark.asyncio
    async def test_disable_dataset_by_id(
        self, catalog_service, mock_db, free_user, free_dataset
    ):
        """Disable dataset by ID."""
        dataset_result = MagicMock()
        dataset_result.scalar_one_or_none.return_value = free_dataset
        mock_db.execute.return_value = dataset_result

        await catalog_service.disable_dataset(
            mock_db, free_user.id, dataset_id=free_dataset.id
        )

        # Should execute delete
        assert mock_db.execute.call_count == 2  # One for get, one for delete

    @pytest.mark.asyncio
    async def test_disable_dataset_by_slug(
        self, catalog_service, mock_db, free_user, free_dataset
    ):
        """Disable dataset by slug."""
        dataset_result = MagicMock()
        dataset_result.scalar_one_or_none.return_value = free_dataset
        mock_db.execute.return_value = dataset_result

        await catalog_service.disable_dataset(
            mock_db, free_user.id, slug=free_dataset.slug
        )

        assert mock_db.execute.call_count == 2

    @pytest.mark.asyncio
    async def test_disable_dataset_not_found(self, catalog_service, mock_db, free_user):
        """Raise error when dataset not found."""
        dataset_result = MagicMock()
        dataset_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = dataset_result

        with pytest.raises(DatasetNotFoundError):
            await catalog_service.disable_dataset(
                mock_db, free_user.id, dataset_id=uuid4()
            )


class TestCatalogServiceGetEnabledDatasets:
    """Tests for get_enabled_datasets method."""

    @pytest.mark.asyncio
    async def test_get_enabled_datasets(
        self, catalog_service, mock_db, free_user, free_dataset
    ):
        """Get all enabled datasets for user."""
        mock_access = MagicMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(free_dataset, mock_access)]
        mock_db.execute.return_value = mock_result

        enabled = await catalog_service.get_enabled_datasets(mock_db, free_user.id)

        assert len(enabled) == 1
        assert enabled[0][0] == free_dataset

    @pytest.mark.asyncio
    async def test_get_enabled_datasets_empty(self, catalog_service, mock_db, free_user):
        """Get empty list when no datasets enabled."""
        mock_result = MagicMock()
        mock_result.fetchall.return_value = []
        mock_db.execute.return_value = mock_result

        enabled = await catalog_service.get_enabled_datasets(mock_db, free_user.id)

        assert len(enabled) == 0


class TestCatalogServiceIsDatasetEnabled:
    """Tests for is_dataset_enabled method."""

    @pytest.mark.asyncio
    async def test_is_dataset_enabled_true(
        self, catalog_service, mock_db, free_user, free_dataset
    ):
        """Check if dataset is enabled - returns True."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = MagicMock()
        mock_db.execute.return_value = mock_result

        is_enabled = await catalog_service.is_dataset_enabled(
            mock_db, free_user.id, free_dataset.id
        )

        assert is_enabled is True

    @pytest.mark.asyncio
    async def test_is_dataset_enabled_false(
        self, catalog_service, mock_db, free_user, free_dataset
    ):
        """Check if dataset is enabled - returns False."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        is_enabled = await catalog_service.is_dataset_enabled(
            mock_db, free_user.id, free_dataset.id
        )

        assert is_enabled is False


class TestCatalogServiceGetEnabledTableNames:
    """Tests for get_enabled_table_names method."""

    @pytest.mark.asyncio
    async def test_get_enabled_table_names(self, catalog_service, mock_db, free_user):
        """Get table names for enabled datasets."""
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [
            ("demographics", "us-census-tracts"),
            ("transportation", "road-networks"),
        ]
        mock_db.execute.return_value = mock_result

        table_names = await catalog_service.get_enabled_table_names(
            mock_db, free_user.id
        )

        assert "observatory_demographics_us_census_tracts" in table_names
        assert "observatory_transportation_road_networks" in table_names
        assert isinstance(table_names, frozenset)

    @pytest.mark.asyncio
    async def test_get_enabled_table_names_empty(self, catalog_service, mock_db, free_user):
        """Get empty set when no datasets enabled."""
        mock_result = MagicMock()
        mock_result.fetchall.return_value = []
        mock_db.execute.return_value = mock_result

        table_names = await catalog_service.get_enabled_table_names(
            mock_db, free_user.id
        )

        assert len(table_names) == 0
        assert isinstance(table_names, frozenset)

    @pytest.mark.asyncio
    async def test_get_enabled_table_names_sanitizes_names(
        self, catalog_service, mock_db, free_user
    ):
        """Table names should be sanitized (dashes to underscores)."""
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [
            ("real-time data", "traffic-flow-sensors"),
        ]
        mock_db.execute.return_value = mock_result

        table_names = await catalog_service.get_enabled_table_names(
            mock_db, free_user.id
        )

        # Should replace dashes and spaces with underscores
        assert "observatory_real_time_data_traffic_flow_sensors" in table_names


class TestCatalogServiceCanUserAccessDataset:
    """Tests for can_user_access_dataset method."""

    @pytest.mark.asyncio
    async def test_can_access_free_dataset_as_free_user(
        self, catalog_service, mock_db, free_user, free_dataset
    ):
        """Free user can access free dataset."""
        mock_db.get.side_effect = [free_dataset, free_user]

        can_access, reason = await catalog_service.can_user_access_dataset(
            mock_db, free_user.id, free_dataset.id
        )

        assert can_access is True
        assert reason is None

    @pytest.mark.asyncio
    async def test_cannot_access_pro_dataset_as_free_user(
        self, catalog_service, mock_db, free_user, pro_dataset
    ):
        """Free user cannot access pro dataset."""
        mock_db.get.side_effect = [pro_dataset, free_user]

        can_access, reason = await catalog_service.can_user_access_dataset(
            mock_db, free_user.id, pro_dataset.id
        )

        assert can_access is False
        assert "Requires pro tier" in reason

    @pytest.mark.asyncio
    async def test_can_access_pro_dataset_as_pro_user(
        self, catalog_service, mock_db, pro_user, pro_dataset
    ):
        """Pro user can access pro dataset."""
        mock_db.get.side_effect = [pro_dataset, pro_user]

        can_access, reason = await catalog_service.can_user_access_dataset(
            mock_db, pro_user.id, pro_dataset.id
        )

        assert can_access is True
        assert reason is None

    @pytest.mark.asyncio
    async def test_cannot_access_enterprise_dataset_as_pro_user(
        self, catalog_service, mock_db, pro_user, enterprise_dataset
    ):
        """Pro user cannot access enterprise dataset."""
        mock_db.get.side_effect = [enterprise_dataset, pro_user]

        can_access, reason = await catalog_service.can_user_access_dataset(
            mock_db, pro_user.id, enterprise_dataset.id
        )

        assert can_access is False
        assert "Requires enterprise tier" in reason

    @pytest.mark.asyncio
    async def test_can_access_any_dataset_as_enterprise_user(
        self, catalog_service, mock_db, enterprise_user, enterprise_dataset
    ):
        """Enterprise user can access any dataset."""
        mock_db.get.side_effect = [enterprise_dataset, enterprise_user]

        can_access, reason = await catalog_service.can_user_access_dataset(
            mock_db, enterprise_user.id, enterprise_dataset.id
        )

        assert can_access is True
        assert reason is None

    @pytest.mark.asyncio
    async def test_cannot_access_nonexistent_dataset(
        self, catalog_service, mock_db, free_user
    ):
        """Return False for nonexistent dataset."""
        mock_db.get.side_effect = [None, free_user]

        can_access, reason = await catalog_service.can_user_access_dataset(
            mock_db, free_user.id, uuid4()
        )

        assert can_access is False
        assert reason == "Dataset not found"

    @pytest.mark.asyncio
    async def test_cannot_access_nonexistent_user(
        self, catalog_service, mock_db, free_dataset
    ):
        """Return False for nonexistent user."""
        mock_db.get.side_effect = [free_dataset, None]

        can_access, reason = await catalog_service.can_user_access_dataset(
            mock_db, uuid4(), free_dataset.id
        )

        assert can_access is False
        assert reason == "User not found"


class TestCatalogServiceGetCategories:
    """Tests for get_categories method."""

    @pytest.mark.asyncio
    async def test_get_categories(self, catalog_service, mock_db):
        """Get all unique categories."""
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [
            ("demographics",),
            ("transportation",),
            ("environment",),
        ]
        mock_db.execute.return_value = mock_result

        categories = await catalog_service.get_categories(mock_db)

        assert len(categories) == 3
        assert "demographics" in categories
        assert "transportation" in categories

    @pytest.mark.asyncio
    async def test_get_categories_filters_none(self, catalog_service, mock_db):
        """None values should be filtered out."""
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [
            ("demographics",),
            (None,),
            ("transportation",),
        ]
        mock_db.execute.return_value = mock_result

        categories = await catalog_service.get_categories(mock_db)

        assert len(categories) == 2
        assert None not in categories


class TestCatalogServiceGetTiers:
    """Tests for get_tiers method."""

    @pytest.mark.asyncio
    async def test_get_tiers(self, catalog_service, mock_db):
        """Get all unique tiers."""
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [
            ("free",),
            ("pro",),
            ("enterprise",),
        ]
        mock_db.execute.return_value = mock_result

        tiers = await catalog_service.get_tiers(mock_db)

        assert len(tiers) == 3
        assert "free" in tiers
        assert "pro" in tiers
        assert "enterprise" in tiers


class TestCatalogServiceSingleton:
    """Tests for singleton pattern."""

    def test_get_catalog_service_returns_same_instance(self):
        """get_catalog_service should return singleton."""
        s1 = get_catalog_service()
        s2 = get_catalog_service()
        assert s1 is s2

    def test_get_catalog_service_returns_catalog_service_instance(self):
        """get_catalog_service should return CatalogService instance."""
        service = get_catalog_service()
        assert isinstance(service, CatalogService)
