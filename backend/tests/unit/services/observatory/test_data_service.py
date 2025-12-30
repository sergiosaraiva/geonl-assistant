"""
Unit tests for app/services/observatory/data_service.py - Observatory Data Service.
"""
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.models.observatory import ObservatoryDataset
from app.services.observatory.data_service import (
    DataService,
    DataServiceError,
    DatasetAccessDeniedError,
    InvalidBBoxError,
    QueryExecutionError,
    get_data_service,
)


@pytest.fixture
def data_service():
    """Create a data service instance."""
    return DataService()


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    db = AsyncMock()
    db.execute = AsyncMock()
    db.get = AsyncMock()
    return db


@pytest.fixture
def user_id():
    """Create a user ID."""
    return uuid4()


@pytest.fixture
def sample_dataset():
    """Create a sample dataset."""
    dataset = ObservatoryDataset(
        id=uuid4(),
        name="US Census Tracts",
        slug="us-census-tracts",
        description="Census tract boundaries",
        category="demographics",
        tier="free",
        geometry_type="Polygon",
        is_active=True,
        schema=[],
        created_at=datetime.now(UTC),
    )
    return dataset


@pytest.fixture
def sample_geojson():
    """Create sample GeoJSON response."""
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": 1,
                "geometry": {"type": "Point", "coordinates": [-122.4, 37.8]},
                "properties": {"name": "Test Feature", "value": 100},
            }
        ],
    }


class TestDataServiceGetPreview:
    """Tests for get_preview method."""

    @pytest.mark.asyncio
    async def test_get_preview_success(
        self, data_service, mock_db, user_id, sample_dataset, sample_geojson
    ):
        """Successfully get preview data."""
        # Mock _verify_dataset_access
        mock_access_result = MagicMock()
        mock_access_result.scalar_one_or_none.return_value = sample_dataset

        # Mock preview query result
        mock_preview_row = MagicMock()
        mock_preview_row.__getitem__ = lambda self, idx: sample_geojson
        mock_preview_result = MagicMock()
        mock_preview_result.fetchone.return_value = mock_preview_row

        # Mock count query result
        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 1

        mock_db.execute.side_effect = [
            mock_access_result,
            mock_preview_result,
            mock_count_result,
        ]

        result = await data_service.get_preview(
            mock_db, user_id, sample_dataset.id, limit=100
        )

        assert result["dataset_id"] == str(sample_dataset.id)
        assert result["dataset_name"] == sample_dataset.name
        assert result["features"] == sample_geojson
        assert result["total_in_bbox"] == 1
        assert result["returned"] == 1

    @pytest.mark.asyncio
    async def test_get_preview_with_bbox(
        self, data_service, mock_db, user_id, sample_dataset, sample_geojson
    ):
        """Get preview with bounding box filter."""
        mock_access_result = MagicMock()
        mock_access_result.scalar_one_or_none.return_value = sample_dataset

        mock_preview_row = MagicMock()
        mock_preview_row.__getitem__ = lambda self, idx: sample_geojson
        mock_preview_result = MagicMock()
        mock_preview_result.fetchone.return_value = mock_preview_row

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 1

        mock_db.execute.side_effect = [
            mock_access_result,
            mock_preview_result,
            mock_count_result,
        ]

        result = await data_service.get_preview(
            mock_db, user_id, sample_dataset.id, bbox="-122.5,37.7,-122.3,37.9"
        )

        assert result["total_in_bbox"] == 1
        # Verify bbox parameters were used
        assert mock_db.execute.call_count == 3

    @pytest.mark.asyncio
    async def test_get_preview_invalid_bbox(
        self, data_service, mock_db, user_id, sample_dataset
    ):
        """Invalid bbox format should raise error."""
        mock_access_result = MagicMock()
        mock_access_result.scalar_one_or_none.return_value = sample_dataset
        mock_db.execute.return_value = mock_access_result

        with pytest.raises(InvalidBBoxError):
            await data_service.get_preview(
                mock_db, user_id, sample_dataset.id, bbox="invalid"
            )

    @pytest.mark.asyncio
    async def test_get_preview_access_denied(self, data_service, mock_db, user_id):
        """Preview should fail if user doesn't have access."""
        mock_access_result = MagicMock()
        mock_access_result.scalar_one_or_none.return_value = None

        # Mock dataset exists check
        mock_db.get.return_value = MagicMock(name="Test Dataset")
        mock_db.execute.return_value = mock_access_result

        with pytest.raises(DatasetAccessDeniedError):
            await data_service.get_preview(mock_db, user_id, uuid4())

    @pytest.mark.asyncio
    async def test_get_preview_limit_enforced(
        self, data_service, mock_db, user_id, sample_dataset, sample_geojson
    ):
        """Limit should be capped at 1000."""
        mock_access_result = MagicMock()
        mock_access_result.scalar_one_or_none.return_value = sample_dataset

        mock_preview_row = MagicMock()
        mock_preview_row.__getitem__ = lambda self, idx: sample_geojson
        mock_preview_result = MagicMock()
        mock_preview_result.fetchone.return_value = mock_preview_row

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 1

        mock_db.execute.side_effect = [
            mock_access_result,
            mock_preview_result,
            mock_count_result,
        ]

        # Request 5000, should be capped at 1000
        await data_service.get_preview(mock_db, user_id, sample_dataset.id, limit=5000)

        # Check that limit param was capped
        preview_call_args = mock_db.execute.call_args_list[1][0]
        assert preview_call_args[1]["limit"] == 1000

    @pytest.mark.asyncio
    async def test_get_preview_empty_result(
        self, data_service, mock_db, user_id, sample_dataset
    ):
        """Handle empty result gracefully."""
        mock_access_result = MagicMock()
        mock_access_result.scalar_one_or_none.return_value = sample_dataset

        # Mock empty result
        mock_preview_result = MagicMock()
        mock_preview_result.fetchone.return_value = None

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 0

        mock_db.execute.side_effect = [
            mock_access_result,
            mock_preview_result,
            mock_count_result,
        ]

        result = await data_service.get_preview(mock_db, user_id, sample_dataset.id)

        assert result["features"]["type"] == "FeatureCollection"
        assert result["features"]["features"] == []
        assert result["total_in_bbox"] == 0

    @pytest.mark.asyncio
    async def test_get_preview_query_execution_error(
        self, data_service, mock_db, user_id, sample_dataset
    ):
        """Handle query execution errors."""
        mock_access_result = MagicMock()
        mock_access_result.scalar_one_or_none.return_value = sample_dataset

        # Simulate query error
        mock_db.execute.side_effect = [mock_access_result, Exception("DB Error")]

        with pytest.raises(QueryExecutionError, match="Failed to query dataset"):
            await data_service.get_preview(mock_db, user_id, sample_dataset.id)


class TestDataServiceGetSampleData:
    """Tests for get_sample_data method."""

    @pytest.mark.asyncio
    async def test_get_sample_data_success(
        self, data_service, mock_db, sample_dataset, sample_geojson
    ):
        """Get sample data without access check."""
        mock_db.get.return_value = sample_dataset

        mock_row = MagicMock()
        mock_row.__getitem__ = lambda self, idx: sample_geojson
        mock_result = MagicMock()
        mock_result.fetchone.return_value = mock_row

        mock_db.execute.return_value = mock_result

        result = await data_service.get_sample_data(mock_db, sample_dataset.id, limit=5)

        assert result == sample_geojson
        mock_db.get.assert_called_once_with(ObservatoryDataset, sample_dataset.id)

    @pytest.mark.asyncio
    async def test_get_sample_data_dataset_not_found(self, data_service, mock_db):
        """Raise error when dataset not found."""
        mock_db.get.return_value = None

        with pytest.raises(DataServiceError, match="Dataset .* not found"):
            await data_service.get_sample_data(mock_db, uuid4())

    @pytest.mark.asyncio
    async def test_get_sample_data_limit_capped(
        self, data_service, mock_db, sample_dataset, sample_geojson
    ):
        """Sample data limit should be capped at 10."""
        mock_db.get.return_value = sample_dataset

        mock_row = MagicMock()
        mock_row.__getitem__ = lambda self, idx: sample_geojson
        mock_result = MagicMock()
        mock_result.fetchone.return_value = mock_row

        mock_db.execute.return_value = mock_result

        await data_service.get_sample_data(mock_db, sample_dataset.id, limit=100)

        # Verify limit was capped at 10
        call_args = mock_db.execute.call_args[0]
        assert call_args[1]["limit"] == 10

    @pytest.mark.asyncio
    async def test_get_sample_data_query_error(
        self, data_service, mock_db, sample_dataset
    ):
        """Handle query errors gracefully - return empty."""
        mock_db.get.return_value = sample_dataset
        mock_db.execute.side_effect = Exception("Query error")

        result = await data_service.get_sample_data(mock_db, sample_dataset.id)

        assert result == {"type": "FeatureCollection", "features": []}


class TestDataServiceGetDatasetBounds:
    """Tests for get_dataset_bounds method."""

    @pytest.mark.asyncio
    async def test_get_dataset_bounds_success(
        self, data_service, mock_db, sample_dataset
    ):
        """Get bounding box successfully."""
        mock_db.get.return_value = sample_dataset

        mock_row = (-122.5, 37.7, -122.3, 37.9)
        mock_result = MagicMock()
        mock_result.fetchone.return_value = mock_row
        mock_db.execute.return_value = mock_result

        bounds = await data_service.get_dataset_bounds(mock_db, sample_dataset.id)

        assert bounds["minx"] == -122.5
        assert bounds["miny"] == 37.7
        assert bounds["maxx"] == -122.3
        assert bounds["maxy"] == 37.9

    @pytest.mark.asyncio
    async def test_get_dataset_bounds_dataset_not_found(self, data_service, mock_db):
        """Return None when dataset not found."""
        mock_db.get.return_value = None

        bounds = await data_service.get_dataset_bounds(mock_db, uuid4())

        assert bounds is None

    @pytest.mark.asyncio
    async def test_get_dataset_bounds_no_data(
        self, data_service, mock_db, sample_dataset
    ):
        """Return None when dataset has no data."""
        mock_db.get.return_value = sample_dataset

        mock_result = MagicMock()
        mock_result.fetchone.return_value = (None, None, None, None)
        mock_db.execute.return_value = mock_result

        bounds = await data_service.get_dataset_bounds(mock_db, sample_dataset.id)

        assert bounds is None

    @pytest.mark.asyncio
    async def test_get_dataset_bounds_query_error(
        self, data_service, mock_db, sample_dataset
    ):
        """Handle query errors gracefully."""
        mock_db.get.return_value = sample_dataset
        mock_db.execute.side_effect = Exception("Query error")

        bounds = await data_service.get_dataset_bounds(mock_db, sample_dataset.id)

        assert bounds is None


class TestDataServiceUpdateDatasetMetadata:
    """Tests for update_dataset_metadata method."""

    @pytest.mark.asyncio
    async def test_update_dataset_metadata_success(
        self, data_service, mock_db, sample_dataset, sample_geojson
    ):
        """Update metadata successfully."""
        mock_db.get.return_value = sample_dataset

        # Mock row count query
        count_result = MagicMock()
        count_result.scalar.return_value = 1000

        # Mock bounds query
        bounds_row = (-122.5, 37.7, -122.3, 37.9)
        bounds_result = MagicMock()
        bounds_result.fetchone.return_value = bounds_row

        # Mock bbox update
        bbox_update_result = MagicMock()

        # Mock sample data query
        sample_row = MagicMock()
        sample_row.__getitem__ = lambda self, idx: sample_geojson
        sample_result = MagicMock()
        sample_result.fetchone.return_value = sample_row

        mock_db.execute.side_effect = [
            count_result,
            bounds_result,
            bbox_update_result,
            sample_result,
        ]

        await data_service.update_dataset_metadata(mock_db, sample_dataset.id)

        assert sample_dataset.row_count == 1000
        assert sample_dataset.sample_data == sample_geojson
        mock_db.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_dataset_metadata_dataset_not_found(
        self, data_service, mock_db
    ):
        """Raise error when dataset not found."""
        mock_db.get.return_value = None

        with pytest.raises(DataServiceError, match="Dataset .* not found"):
            await data_service.update_dataset_metadata(mock_db, uuid4())

    @pytest.mark.asyncio
    async def test_update_dataset_metadata_count_error(
        self, data_service, mock_db, sample_dataset
    ):
        """Handle row count query error gracefully."""
        mock_db.get.return_value = sample_dataset

        # Simulate count error but continue with other updates
        count_result = MagicMock()
        count_result.scalar.side_effect = Exception("Count error")

        # Mock bounds query (should still execute)
        bounds_row = (-122.5, 37.7, -122.3, 37.9)
        bounds_result = MagicMock()
        bounds_result.fetchone.return_value = bounds_row

        bbox_update_result = MagicMock()

        sample_result = MagicMock()
        sample_row = MagicMock()
        sample_row.__getitem__ = lambda self, idx: {"type": "FeatureCollection", "features": []}
        sample_result.fetchone.return_value = sample_row

        mock_db.execute.side_effect = [
            count_result,
            bounds_result,
            bbox_update_result,
            sample_result,
        ]

        # Should not raise error
        await data_service.update_dataset_metadata(mock_db, sample_dataset.id)

        # Should still flush despite error
        mock_db.flush.assert_called_once()


class TestDataServiceVerifyDatasetAccess:
    """Tests for _verify_dataset_access method."""

    @pytest.mark.asyncio
    async def test_verify_dataset_access_granted(
        self, data_service, mock_db, user_id, sample_dataset
    ):
        """Access granted when user has enabled dataset."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_dataset
        mock_db.execute.return_value = mock_result

        dataset = await data_service._verify_dataset_access(
            mock_db, user_id, sample_dataset.id
        )

        assert dataset == sample_dataset

    @pytest.mark.asyncio
    async def test_verify_dataset_access_not_enabled(
        self, data_service, mock_db, user_id, sample_dataset
    ):
        """Access denied when dataset not enabled."""
        # First query: check if enabled (returns None)
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None

        # Second query: check if dataset exists (returns dataset)
        mock_db.get.return_value = sample_dataset
        mock_db.execute.return_value = mock_result

        with pytest.raises(DatasetAccessDeniedError, match="is not enabled"):
            await data_service._verify_dataset_access(
                mock_db, user_id, sample_dataset.id
            )

    @pytest.mark.asyncio
    async def test_verify_dataset_access_dataset_not_found(
        self, data_service, mock_db, user_id
    ):
        """Access denied when dataset doesn't exist."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None

        mock_db.get.return_value = None
        mock_db.execute.return_value = mock_result

        with pytest.raises(DatasetAccessDeniedError, match="not found"):
            await data_service._verify_dataset_access(mock_db, user_id, uuid4())


class TestDataServiceParseBBox:
    """Tests for _parse_bbox method."""

    def test_parse_bbox_valid(self, data_service):
        """Parse valid bbox string."""
        bbox = "-122.5,37.7,-122.3,37.9"

        result = data_service._parse_bbox(bbox)

        assert result["minx"] == -122.5
        assert result["miny"] == 37.7
        assert result["maxx"] == -122.3
        assert result["maxy"] == 37.9

    def test_parse_bbox_invalid_format(self, data_service):
        """Invalid format should raise error."""
        with pytest.raises(InvalidBBoxError, match="must have 4 values"):
            data_service._parse_bbox("-122.5,37.7,-122.3")

    def test_parse_bbox_invalid_values(self, data_service):
        """Non-numeric values should raise error."""
        with pytest.raises(InvalidBBoxError, match="Invalid bounding box format"):
            data_service._parse_bbox("-122.5,abc,-122.3,37.9")

    def test_parse_bbox_longitude_out_of_range(self, data_service):
        """Longitude out of range should raise error."""
        with pytest.raises(InvalidBBoxError, match="Longitude must be between"):
            data_service._parse_bbox("-200,37.7,-122.3,37.9")

    def test_parse_bbox_latitude_out_of_range(self, data_service):
        """Latitude out of range should raise error."""
        with pytest.raises(InvalidBBoxError, match="Latitude must be between"):
            data_service._parse_bbox("-122.5,100,-122.3,37.9")

    def test_parse_bbox_min_greater_than_max(self, data_service):
        """Min greater than max should raise error."""
        with pytest.raises(InvalidBBoxError, match="Min values must be less than max"):
            data_service._parse_bbox("-122.3,37.7,-122.5,37.9")

    def test_parse_bbox_with_spaces(self, data_service):
        """Handle bbox with spaces around commas."""
        bbox = "-122.5, 37.7, -122.3, 37.9"

        result = data_service._parse_bbox(bbox)

        assert result["minx"] == -122.5
        assert result["miny"] == 37.7

    def test_parse_bbox_integers(self, data_service):
        """Handle integer coordinates."""
        bbox = "-123,37,-122,38"

        result = data_service._parse_bbox(bbox)

        assert result["minx"] == -123.0
        assert result["miny"] == 37.0

    def test_parse_bbox_edge_cases(self, data_service):
        """Test edge case coordinates."""
        # Valid: min equals max (point bbox) - this is allowed
        bbox = "-122.5,37.7,-122.5,37.7"
        result = data_service._parse_bbox(bbox)

        assert result["minx"] == -122.5
        assert result["miny"] == 37.7
        assert result["maxx"] == -122.5
        assert result["maxy"] == 37.7

        # Valid: world bounds
        bbox = "-180,-90,180,90"
        result = data_service._parse_bbox(bbox)

        assert result["minx"] == -180
        assert result["miny"] == -90
        assert result["maxx"] == 180
        assert result["maxy"] == 90


class TestDataServiceSingleton:
    """Tests for singleton pattern."""

    def test_get_data_service_returns_same_instance(self):
        """get_data_service should return singleton."""
        s1 = get_data_service()
        s2 = get_data_service()
        assert s1 is s2

    def test_get_data_service_returns_data_service_instance(self):
        """get_data_service should return DataService instance."""
        service = get_data_service()
        assert isinstance(service, DataService)


class TestDataServiceSecurityValidation:
    """Tests for security-critical behaviors."""

    @pytest.mark.asyncio
    async def test_preview_requires_access_verification(
        self, data_service, mock_db, user_id
    ):
        """Preview must verify access before querying."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.get.return_value = None
        mock_db.execute.return_value = mock_result

        with pytest.raises(DatasetAccessDeniedError):
            await data_service.get_preview(mock_db, user_id, uuid4())

        # Should only execute access check, not data query
        assert mock_db.execute.call_count == 1

    @pytest.mark.asyncio
    async def test_sample_data_no_access_check(
        self, data_service, mock_db, sample_dataset, sample_geojson
    ):
        """Sample data (for catalog) should not require access check."""
        mock_db.get.return_value = sample_dataset

        mock_row = MagicMock()
        mock_row.__getitem__ = lambda self, idx: sample_geojson
        mock_result = MagicMock()
        mock_result.fetchone.return_value = mock_row

        mock_db.execute.return_value = mock_result

        # Should succeed without user_id
        result = await data_service.get_sample_data(mock_db, sample_dataset.id)

        assert result == sample_geojson

    def test_parse_bbox_validates_ranges(self, data_service):
        """BBox parser must validate coordinate ranges."""
        # Test all boundary violations
        invalid_cases = [
            ("-181,0,0,0", "Longitude"),  # minx too low
            ("0,0,181,0", "Longitude"),  # maxx too high
            ("0,-91,0,0", "Latitude"),  # miny too low
            ("0,0,0,91", "Latitude"),  # maxy too high
        ]

        for bbox, expected_error in invalid_cases:
            with pytest.raises(InvalidBBoxError, match=expected_error):
                data_service._parse_bbox(bbox)

    def test_table_name_from_dataset(self, sample_dataset):
        """Table name should be properly sanitized."""
        table_name = sample_dataset.get_table_name()

        # Must start with observatory_
        assert table_name.startswith("observatory_")

        # Must be lowercase
        assert table_name == table_name.lower()

        # Should include category and slug
        assert "demographics" in table_name
        assert "us_census_tracts" in table_name

        # No dashes
        assert "-" not in table_name
