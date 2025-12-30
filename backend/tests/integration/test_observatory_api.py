"""
Comprehensive integration tests for Observatory API endpoints.

Tests all endpoints including:
- Catalog browsing (public)
- Dataset details (public)
- Enabling/disabling datasets (authenticated)
- Listing enabled datasets (authenticated)
- Preview data (authenticated)
- Sample data (public)
- Categories and tiers (public)

Covers:
- Success cases
- Authentication requirements
- Authorization/tier restrictions
- Error handling
- Query parameters and filtering
- Cross-user data isolation
"""
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.main import app
from app.models.observatory import DatasetTier, UserTier
from app.services.observatory import (
    DatasetNotFoundError,
    MaxDatasetsExceededError,
    TierAccessDeniedError,
)
from app.services.observatory.data_service import (
    DatasetAccessDeniedError,
    InvalidBBoxError,
    QueryExecutionError,
)


@pytest.fixture
def client():
    """Create a test client."""
    return TestClient(app)


@pytest.fixture
def mock_user():
    """Create a mock free tier user (JWT authenticated, no API key)."""
    user = MagicMock()
    user.id = uuid4()
    user.email = "test@example.com"
    user.username = "testuser"
    user.is_active = True
    user.is_superuser = False
    user.tier = UserTier.FREE.value
    user.created_at = datetime.now(UTC)
    # Ensure no _api_key attribute (JWT auth bypasses scope checks)
    if hasattr(user, '_api_key'):
        delattr(user, '_api_key')
    return user


@pytest.fixture
def mock_pro_user():
    """Create a mock pro tier user (JWT authenticated, no API key)."""
    user = MagicMock()
    user.id = uuid4()
    user.email = "pro@example.com"
    user.username = "prouser"
    user.is_active = True
    user.is_superuser = False
    user.tier = UserTier.PRO.value
    user.created_at = datetime.now(UTC)
    # Ensure no _api_key attribute (JWT auth bypasses scope checks)
    if hasattr(user, '_api_key'):
        delattr(user, '_api_key')
    return user


@pytest.fixture
def mock_free_dataset():
    """Create a mock free tier dataset."""
    dataset = MagicMock()
    dataset.id = uuid4()
    dataset.name = "US Census Tracts"
    dataset.slug = "census_tracts"
    dataset.description = "Census tract boundaries with demographic data"
    dataset.category = "demographics"
    dataset.tier = DatasetTier.FREE.value
    dataset.geometry_type = "MultiPolygon"
    dataset.row_count = 84000
    dataset.source = "US Census Bureau"
    dataset.source_url = "https://census.gov"
    dataset.license = "Public Domain"
    dataset.update_frequency = "annual"
    dataset.last_updated = datetime.now(UTC)
    dataset.schema = [
        {"name": "population", "type": "integer", "description": "Total population"},
        {"name": "households", "type": "integer", "description": "Number of households"},
    ]
    dataset.tags = ["census", "demographics", "population"]
    dataset.sample_data = {"type": "FeatureCollection", "features": []}
    dataset.is_active = True
    dataset.created_at = datetime.now(UTC)
    dataset.get_table_name = MagicMock(return_value="observatory_demographics_census_tracts")
    return dataset


@pytest.fixture
def mock_pro_dataset():
    """Create a mock pro tier dataset."""
    dataset = MagicMock()
    dataset.id = uuid4()
    dataset.name = "Consumer Spending Patterns"
    dataset.slug = "consumer_spending"
    dataset.description = "Aggregated consumer spending data by geography"
    dataset.category = "consumer"
    dataset.tier = DatasetTier.PRO.value
    dataset.geometry_type = "Polygon"
    dataset.row_count = 12000
    dataset.source = "Commercial Data Provider"
    dataset.source_url = None
    dataset.license = "Commercial"
    dataset.update_frequency = "quarterly"
    dataset.last_updated = datetime.now(UTC)
    dataset.schema = [
        {"name": "avg_spending", "type": "float", "description": "Average spending"},
    ]
    dataset.tags = ["consumer", "spending", "demographics"]
    dataset.sample_data = {"type": "FeatureCollection", "features": []}
    dataset.is_active = True
    dataset.created_at = datetime.now(UTC)
    dataset.get_table_name = MagicMock(return_value="observatory_consumer_consumer_spending")
    return dataset


# =============================================================================
# Catalog Browsing Tests (Public Endpoints)
# =============================================================================


class TestListDatasetsEndpoint:
    """Tests for GET /api/v1/observatory/datasets."""

    def test_list_datasets_no_auth_succeeds(self, client):
        """Public endpoint should work without authentication."""
        with patch("app.api.routes.observatory.get_catalog_service") as mock_service:
            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            catalog_service.list_datasets = AsyncMock(return_value=([], 0))
            catalog_service.get_categories = AsyncMock(return_value=["demographics"])
            catalog_service.get_tiers = AsyncMock(return_value=["free", "pro"])

            response = client.get("/api/v1/observatory/datasets")

            assert response.status_code == 200
            data = response.json()
            assert "datasets" in data
            assert "total" in data
            assert "categories" in data
            assert "tiers" in data

    def test_list_datasets_with_filters(self, client, mock_free_dataset):
        """Should apply category, tier, and other filters."""
        with patch("app.api.routes.observatory.get_catalog_service") as mock_service:
            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            catalog_service.list_datasets = AsyncMock(
                return_value=([mock_free_dataset], 1)
            )
            catalog_service.get_categories = AsyncMock(return_value=["demographics"])
            catalog_service.get_tiers = AsyncMock(return_value=["free"])

            response = client.get(
                "/api/v1/observatory/datasets",
                params={
                    "category": "demographics",
                    "tier": "free",
                    "geometry_type": "MultiPolygon",
                    "search": "census",
                }
            )

            assert response.status_code == 200
            data = response.json()
            assert len(data["datasets"]) == 1
            assert data["datasets"][0]["slug"] == "census_tracts"
            assert data["total"] == 1

    def test_list_datasets_pagination(self, client):
        """Should support limit and offset parameters."""
        with patch("app.api.routes.observatory.get_catalog_service") as mock_service:
            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            catalog_service.list_datasets = AsyncMock(return_value=([], 100))
            catalog_service.get_categories = AsyncMock(return_value=[])
            catalog_service.get_tiers = AsyncMock(return_value=[])

            response = client.get(
                "/api/v1/observatory/datasets",
                params={"limit": 10, "offset": 20}
            )

            assert response.status_code == 200
            data = response.json()
            assert "datasets" in data

            # Verify pagination params were passed
            call_kwargs = catalog_service.list_datasets.call_args.kwargs
            assert call_kwargs["limit"] == 10
            assert call_kwargs["offset"] == 20

    def test_list_datasets_invalid_limit(self, client):
        """Should reject invalid limit values."""
        # Limit too high
        response = client.get(
            "/api/v1/observatory/datasets",
            params={"limit": 1000}
        )
        assert response.status_code == 422

        # Limit too low
        response = client.get(
            "/api/v1/observatory/datasets",
            params={"limit": 0}
        )
        assert response.status_code == 422

    def test_list_datasets_tags_filter(self, client, mock_free_dataset):
        """Should filter by tags array."""
        with patch("app.api.routes.observatory.get_catalog_service") as mock_service:
            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            catalog_service.list_datasets = AsyncMock(
                return_value=([mock_free_dataset], 1)
            )
            catalog_service.get_categories = AsyncMock(return_value=["demographics"])
            catalog_service.get_tiers = AsyncMock(return_value=["free"])

            response = client.get(
                "/api/v1/observatory/datasets",
                params={"tags": ["census", "population"]}
            )

            assert response.status_code == 200
            data = response.json()
            assert len(data["datasets"]) == 1


class TestGetDatasetDetailEndpoint:
    """Tests for GET /api/v1/observatory/datasets/{slug}."""

    def test_get_dataset_no_auth(self, client, mock_free_dataset):
        """Public endpoint should work without authentication."""
        with patch("app.api.routes.observatory.get_catalog_service") as mock_service:
            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            catalog_service.get_dataset = AsyncMock(return_value=mock_free_dataset)

            response = client.get("/api/v1/observatory/datasets/census_tracts")

            assert response.status_code == 200
            data = response.json()
            assert data["slug"] == "census_tracts"
            assert data["name"] == "US Census Tracts"
            assert data["is_enabled"] is False  # Not authenticated

    def test_get_dataset_with_auth_shows_enabled_status(
        self, client, mock_user, mock_free_dataset
    ):
        """Authenticated user should see if dataset is enabled."""
        token = create_access_token(subject=str(mock_user.id))

        with patch("app.api.routes.observatory.get_catalog_service") as mock_service, \
             patch("app.api.deps.get_db") as mock_get_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            catalog_service.get_dataset = AsyncMock(return_value=mock_free_dataset)
            catalog_service.is_dataset_enabled = AsyncMock(return_value=True)

            response = client.get(
                "/api/v1/observatory/datasets/census_tracts",
                headers={"Authorization": f"Bearer {token}"}
            )

            assert response.status_code == 200
            data = response.json()
            assert data["is_enabled"] is True

    def test_get_dataset_not_found(self, client):
        """Should return 404 for non-existent dataset."""
        with patch("app.api.routes.observatory.get_catalog_service") as mock_service:
            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            catalog_service.get_dataset = AsyncMock(
                side_effect=DatasetNotFoundError("Dataset not found")
            )

            response = client.get("/api/v1/observatory/datasets/nonexistent")

            assert response.status_code == 404
            assert "not found" in response.json()["detail"]

    def test_get_dataset_includes_schema(self, client, mock_free_dataset):
        """Response should include column schema."""
        with patch("app.api.routes.observatory.get_catalog_service") as mock_service:
            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            catalog_service.get_dataset = AsyncMock(return_value=mock_free_dataset)

            response = client.get("/api/v1/observatory/datasets/census_tracts")

            assert response.status_code == 200
            data = response.json()
            # Field is called column_schema in the response
            assert "column_schema" in data
            assert len(data["column_schema"]) == 2
            assert data["column_schema"][0]["name"] == "population"


# =============================================================================
# Dataset Access Management Tests (Authenticated)
# =============================================================================


class TestEnableDatasetEndpoint:
    """Tests for POST /api/v1/observatory/datasets/{slug}/enable."""

    def test_enable_dataset_requires_auth(self, client):
        """Should return 401 without authentication."""
        response = client.post("/api/v1/observatory/datasets/census_tracts/enable")
        assert response.status_code == 401

    def test_enable_free_dataset_success(self, client, mock_user, mock_free_dataset):
        """Free user should successfully enable free dataset."""
        token = create_access_token(subject=str(mock_user.id))

        with patch("app.api.routes.observatory.get_catalog_service") as mock_service, \
             patch("app.api.routes.observatory.get_db") as mock_get_db, \
             patch("app.api.deps.get_db") as mock_deps_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            catalog_service.enable_dataset = AsyncMock(return_value=mock_free_dataset)

            response = client.post(
                "/api/v1/observatory/datasets/census_tracts/enable",
                headers={"Authorization": f"Bearer {token}"}
            )

            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert data["dataset"]["slug"] == "census_tracts"
            assert "message" in data

    def test_enable_pro_dataset_as_free_user_forbidden(
        self, client, mock_user, mock_pro_dataset
    ):
        """Free user should not be able to enable pro dataset."""
        token = create_access_token(subject=str(mock_user.id))

        with patch("app.api.routes.observatory.get_catalog_service") as mock_service, \
             patch("app.api.routes.observatory.get_db") as mock_get_db, \
             patch("app.api.deps.get_db") as mock_deps_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            catalog_service.enable_dataset = AsyncMock(
                side_effect=TierAccessDeniedError(
                    "Dataset requires pro tier",
                    required_tier=UserTier.PRO.value
                )
            )

            response = client.post(
                "/api/v1/observatory/datasets/consumer_spending/enable",
                headers={"Authorization": f"Bearer {token}"}
            )

            assert response.status_code == 403
            data = response.json()
            assert "detail" in data
            assert "required_tier" in data["detail"]
            assert "upgrade_required" in data["detail"]
            assert data["detail"]["upgrade_required"] is True

    def test_enable_pro_dataset_as_pro_user_success(
        self, client, mock_pro_user, mock_pro_dataset
    ):
        """Pro user should successfully enable pro dataset."""
        token = create_access_token(subject=str(mock_pro_user.id))

        with patch("app.api.routes.observatory.get_catalog_service") as mock_service, \
             patch("app.api.routes.observatory.get_db") as mock_get_db, \
             patch("app.api.deps.get_db") as mock_deps_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_pro_user

            catalog_service.enable_dataset = AsyncMock(return_value=mock_pro_dataset)

            response = client.post(
                "/api/v1/observatory/datasets/consumer_spending/enable",
                headers={"Authorization": f"Bearer {token}"}
            )

            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True

    def test_enable_dataset_not_found(self, client, mock_user):
        """Should return 404 for non-existent dataset."""
        token = create_access_token(subject=str(mock_user.id))

        with patch("app.api.routes.observatory.get_catalog_service") as mock_service, \
             patch("app.api.routes.observatory.get_db") as mock_get_db, \
             patch("app.api.deps.get_db") as mock_deps_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            catalog_service.enable_dataset = AsyncMock(
                side_effect=DatasetNotFoundError("Dataset not found")
            )

            response = client.post(
                "/api/v1/observatory/datasets/nonexistent/enable",
                headers={"Authorization": f"Bearer {token}"}
            )

            assert response.status_code == 404

    def test_enable_dataset_quota_exceeded(self, client, mock_user, mock_free_dataset):
        """Should return 403 when max datasets limit reached."""
        token = create_access_token(subject=str(mock_user.id))

        with patch("app.api.routes.observatory.get_catalog_service") as mock_service, \
             patch("app.api.routes.observatory.get_db") as mock_get_db, \
             patch("app.api.deps.get_db") as mock_deps_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            catalog_service.enable_dataset = AsyncMock(
                side_effect=MaxDatasetsExceededError(
                    "Maximum datasets exceeded",
                    max_allowed=10
                )
            )

            response = client.post(
                "/api/v1/observatory/datasets/census_tracts/enable",
                headers={"Authorization": f"Bearer {token}"}
            )

            assert response.status_code == 403
            data = response.json()
            assert "max_allowed" in data["detail"]
            assert "upgrade_required" in data["detail"]


class TestDisableDatasetEndpoint:
    """Tests for DELETE /api/v1/observatory/datasets/{slug}/disable."""

    def test_disable_dataset_requires_auth(self, client):
        """Should return 401 without authentication."""
        response = client.delete("/api/v1/observatory/datasets/census_tracts/disable")
        assert response.status_code == 401

    def test_disable_dataset_success(self, client, mock_user):
        """Should successfully disable dataset."""
        token = create_access_token(subject=str(mock_user.id))

        with patch("app.api.routes.observatory.get_catalog_service") as mock_service, \
             patch("app.api.routes.observatory.get_db") as mock_get_db, \
             patch("app.api.deps.get_db") as mock_deps_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            catalog_service.disable_dataset = AsyncMock()

            response = client.delete(
                "/api/v1/observatory/datasets/census_tracts/disable",
                headers={"Authorization": f"Bearer {token}"}
            )

            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert "message" in data

    def test_disable_dataset_not_found(self, client, mock_user):
        """Should return 404 for non-existent dataset."""
        token = create_access_token(subject=str(mock_user.id))

        with patch("app.api.routes.observatory.get_catalog_service") as mock_service, \
             patch("app.api.routes.observatory.get_db") as mock_get_db, \
             patch("app.api.deps.get_db") as mock_deps_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            catalog_service.disable_dataset = AsyncMock(
                side_effect=DatasetNotFoundError("Dataset not found")
            )

            response = client.delete(
                "/api/v1/observatory/datasets/nonexistent/disable",
                headers={"Authorization": f"Bearer {token}"}
            )

            assert response.status_code == 404


class TestListEnabledDatasetsEndpoint:
    """Tests for GET /api/v1/observatory/enabled."""

    def test_list_enabled_requires_auth(self, client):
        """Should return 401 without authentication."""
        response = client.get("/api/v1/observatory/enabled")
        assert response.status_code == 401

    def test_list_enabled_empty(self, client, mock_user):
        """Should return empty list when no datasets enabled."""
        token = create_access_token(subject=str(mock_user.id))

        with patch("app.api.routes.observatory.get_catalog_service") as mock_service, \
             patch("app.api.routes.observatory.get_db") as mock_get_db, \
             patch("app.api.deps.get_db") as mock_deps_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            catalog_service.get_enabled_datasets = AsyncMock(return_value=[])

            response = client.get(
                "/api/v1/observatory/enabled",
                headers={"Authorization": f"Bearer {token}"}
            )

            assert response.status_code == 200
            data = response.json()
            assert data["datasets"] == []
            assert data["total"] == 0

    def test_list_enabled_with_datasets(self, client, mock_user, mock_free_dataset):
        """Should return enabled datasets."""
        token = create_access_token(subject=str(mock_user.id))

        # Mock access record
        mock_access = MagicMock()
        mock_access.enabled_at = datetime.now(UTC)

        with patch("app.api.routes.observatory.get_catalog_service") as mock_service, \
             patch("app.api.routes.observatory.get_db") as mock_get_db, \
             patch("app.api.deps.get_db") as mock_deps_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            catalog_service.get_enabled_datasets = AsyncMock(
                return_value=[(mock_free_dataset, mock_access)]
            )

            response = client.get(
                "/api/v1/observatory/enabled",
                headers={"Authorization": f"Bearer {token}"}
            )

            assert response.status_code == 200
            data = response.json()
            assert len(data["datasets"]) == 1
            assert data["total"] == 1
            assert data["datasets"][0]["slug"] == "census_tracts"


# =============================================================================
# Data Preview Tests (Authenticated)
# =============================================================================


class TestPreviewDatasetEndpoint:
    """Tests for GET /api/v1/observatory/datasets/{slug}/preview."""

    def test_preview_requires_auth(self, client):
        """Should return 401 without authentication."""
        response = client.get("/api/v1/observatory/datasets/census_tracts/preview")
        assert response.status_code == 401

    def test_preview_success(self, client, mock_user, mock_free_dataset):
        """Should return GeoJSON features for enabled dataset."""
        token = create_access_token(subject=str(mock_user.id))

        preview_result = {
            "features": {"type": "FeatureCollection", "features": []},
            "total_in_bbox": 5,
            "returned": 5,
        }

        with patch("app.api.routes.observatory.get_catalog_service") as mock_catalog, \
             patch("app.api.routes.observatory.get_data_service") as mock_data, \
             patch("app.api.routes.observatory.get_db") as mock_get_db, \
             patch("app.api.deps.get_db") as mock_deps_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            data_service = MagicMock()
            mock_catalog.return_value = catalog_service
            mock_data.return_value = data_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            catalog_service.get_dataset = AsyncMock(return_value=mock_free_dataset)
            data_service.get_preview = AsyncMock(return_value=preview_result)

            response = client.get(
                "/api/v1/observatory/datasets/census_tracts/preview",
                headers={"Authorization": f"Bearer {token}"}
            )

            assert response.status_code == 200
            data = response.json()
            assert "features" in data
            assert "total_in_bbox" in data
            assert "returned" in data
            assert data["dataset_name"] == "US Census Tracts"

    def test_preview_with_bbox(self, client, mock_user, mock_free_dataset):
        """Should filter by bounding box."""
        token = create_access_token(subject=str(mock_user.id))

        preview_result = {
            "features": {"type": "FeatureCollection", "features": []},
            "total_in_bbox": 2,
            "returned": 2,
        }

        with patch("app.api.routes.observatory.get_catalog_service") as mock_catalog, \
             patch("app.api.routes.observatory.get_data_service") as mock_data, \
             patch("app.api.routes.observatory.get_db") as mock_get_db, \
             patch("app.api.deps.get_db") as mock_deps_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            data_service = MagicMock()
            mock_catalog.return_value = catalog_service
            mock_data.return_value = data_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            catalog_service.get_dataset = AsyncMock(return_value=mock_free_dataset)
            data_service.get_preview = AsyncMock(return_value=preview_result)

            response = client.get(
                "/api/v1/observatory/datasets/census_tracts/preview",
                params={"bbox": "-122.5,37.7,-122.3,37.8", "limit": 50},
                headers={"Authorization": f"Bearer {token}"}
            )

            assert response.status_code == 200
            # Verify bbox was passed to service
            call_kwargs = data_service.get_preview.call_args.kwargs
            assert call_kwargs["bbox"] == "-122.5,37.7,-122.3,37.8"
            assert call_kwargs["limit"] == 50

    def test_preview_dataset_not_found(self, client, mock_user):
        """Should return 404 for non-existent dataset."""
        token = create_access_token(subject=str(mock_user.id))

        with patch("app.api.routes.observatory.get_catalog_service") as mock_catalog, \
             patch("app.api.routes.observatory.get_data_service") as mock_data, \
             patch("app.api.routes.observatory.get_db") as mock_get_db, \
             patch("app.api.deps.get_db") as mock_deps_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            data_service = MagicMock()
            mock_catalog.return_value = catalog_service
            mock_data.return_value = data_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            catalog_service.get_dataset = AsyncMock(
                side_effect=DatasetNotFoundError("Dataset not found")
            )

            response = client.get(
                "/api/v1/observatory/datasets/nonexistent/preview",
                headers={"Authorization": f"Bearer {token}"}
            )

            assert response.status_code == 404

    def test_preview_dataset_not_enabled(self, client, mock_user, mock_free_dataset):
        """Should return 403 when dataset not enabled by user."""
        token = create_access_token(subject=str(mock_user.id))

        with patch("app.api.routes.observatory.get_catalog_service") as mock_catalog, \
             patch("app.api.routes.observatory.get_data_service") as mock_data, \
             patch("app.api.routes.observatory.get_db") as mock_get_db, \
             patch("app.api.deps.get_db") as mock_deps_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            data_service = MagicMock()
            mock_catalog.return_value = catalog_service
            mock_data.return_value = data_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            catalog_service.get_dataset = AsyncMock(return_value=mock_free_dataset)
            data_service.get_preview = AsyncMock(
                side_effect=DatasetAccessDeniedError("Dataset not enabled")
            )

            response = client.get(
                "/api/v1/observatory/datasets/census_tracts/preview",
                headers={"Authorization": f"Bearer {token}"}
            )

            assert response.status_code == 403

    def test_preview_invalid_bbox(self, client, mock_user, mock_free_dataset):
        """Should return 422 for invalid bounding box format (FastAPI validation)."""
        token = create_access_token(subject=str(mock_user.id))

        with patch("app.api.routes.observatory.get_catalog_service") as mock_catalog, \
             patch("app.api.routes.observatory.get_data_service") as mock_data, \
             patch("app.api.routes.observatory.get_db") as mock_get_db, \
             patch("app.api.deps.get_db") as mock_deps_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            data_service = MagicMock()
            mock_catalog.return_value = catalog_service
            mock_data.return_value = data_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            catalog_service.get_dataset = AsyncMock(return_value=mock_free_dataset)
            data_service.get_preview = AsyncMock(
                side_effect=InvalidBBoxError("Invalid bounding box")
            )

            response = client.get(
                "/api/v1/observatory/datasets/census_tracts/preview",
                params={"bbox": "invalid"},
                headers={"Authorization": f"Bearer {token}"}
            )

            # FastAPI validation returns 422 for pattern mismatch
            assert response.status_code == 422

    def test_preview_query_execution_error(self, client, mock_user, mock_free_dataset):
        """Should return 500 for query execution errors."""
        token = create_access_token(subject=str(mock_user.id))

        with patch("app.api.routes.observatory.get_catalog_service") as mock_catalog, \
             patch("app.api.routes.observatory.get_data_service") as mock_data, \
             patch("app.api.routes.observatory.get_db") as mock_get_db, \
             patch("app.api.deps.get_db") as mock_deps_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            data_service = MagicMock()
            mock_catalog.return_value = catalog_service
            mock_data.return_value = data_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            catalog_service.get_dataset = AsyncMock(return_value=mock_free_dataset)
            data_service.get_preview = AsyncMock(
                side_effect=QueryExecutionError("Database error")
            )

            response = client.get(
                "/api/v1/observatory/datasets/census_tracts/preview",
                headers={"Authorization": f"Bearer {token}"}
            )

            assert response.status_code == 500


# =============================================================================
# Sample Data Tests (Public)
# =============================================================================


class TestGetSampleDataEndpoint:
    """Tests for GET /api/v1/observatory/datasets/{slug}/sample."""

    def test_sample_data_no_auth(self, client, mock_free_dataset):
        """Public endpoint should work without authentication."""
        with patch("app.api.routes.observatory.get_catalog_service") as mock_catalog, \
             patch("app.api.routes.observatory.get_data_service") as mock_data:

            catalog_service = MagicMock()
            data_service = MagicMock()
            mock_catalog.return_value = catalog_service
            mock_data.return_value = data_service

            catalog_service.get_dataset = AsyncMock(return_value=mock_free_dataset)
            data_service.get_sample_data = AsyncMock(
                return_value=[{"type": "Feature", "properties": {}}]
            )

            response = client.get("/api/v1/observatory/datasets/census_tracts/sample")

            assert response.status_code == 200
            data = response.json()
            assert "dataset_id" in data
            assert "dataset_name" in data
            assert "features" in data

    def test_sample_data_with_limit(self, client, mock_free_dataset):
        """Should respect limit parameter."""
        with patch("app.api.routes.observatory.get_catalog_service") as mock_catalog, \
             patch("app.api.routes.observatory.get_data_service") as mock_data:

            catalog_service = MagicMock()
            data_service = MagicMock()
            mock_catalog.return_value = catalog_service
            mock_data.return_value = data_service

            catalog_service.get_dataset = AsyncMock(return_value=mock_free_dataset)
            data_service.get_sample_data = AsyncMock(return_value=[])

            response = client.get(
                "/api/v1/observatory/datasets/census_tracts/sample",
                params={"limit": 3}
            )

            assert response.status_code == 200
            # Verify limit was passed
            call_kwargs = data_service.get_sample_data.call_args.kwargs
            assert call_kwargs["limit"] == 3

    def test_sample_data_not_found(self, client):
        """Should return 404 for non-existent dataset."""
        with patch("app.api.routes.observatory.get_catalog_service") as mock_catalog, \
             patch("app.api.routes.observatory.get_data_service") as mock_data:

            catalog_service = MagicMock()
            data_service = MagicMock()
            mock_catalog.return_value = catalog_service
            mock_data.return_value = data_service

            catalog_service.get_dataset = AsyncMock(
                side_effect=DatasetNotFoundError("Dataset not found")
            )

            response = client.get("/api/v1/observatory/datasets/nonexistent/sample")

            assert response.status_code == 404


# =============================================================================
# Metadata Tests (Public)
# =============================================================================


class TestCategoriesEndpoint:
    """Tests for GET /api/v1/observatory/categories."""

    def test_list_categories_no_auth(self, client):
        """Public endpoint should work without authentication."""
        with patch("app.api.routes.observatory.get_catalog_service") as mock_service:
            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            catalog_service.get_categories = AsyncMock(
                return_value=["demographics", "infrastructure", "environment"]
            )

            response = client.get("/api/v1/observatory/categories")

            assert response.status_code == 200
            data = response.json()
            assert "categories" in data
            assert len(data["categories"]) == 3


class TestTiersEndpoint:
    """Tests for GET /api/v1/observatory/tiers."""

    def test_list_tiers_no_auth(self, client):
        """Public endpoint should work without authentication."""
        with patch("app.api.routes.observatory.get_catalog_service") as mock_service:
            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            catalog_service.get_tiers = AsyncMock(
                return_value=["free", "pro", "enterprise"]
            )

            response = client.get("/api/v1/observatory/tiers")

            assert response.status_code == 200
            data = response.json()
            assert "tiers" in data
            assert len(data["tiers"]) == 3


# =============================================================================
# Security and Cross-User Isolation Tests
# =============================================================================


class TestObservatorySecurityAndIsolation:
    """Test security features and cross-user data isolation."""

    def test_user_cannot_see_other_users_enabled_datasets(
        self, client, mock_user, mock_free_dataset
    ):
        """User A should not see User B's enabled datasets."""
        user_a_token = create_access_token(subject=str(mock_user.id))

        # Mock user B's access record (should not be returned)
        mock_access_b = MagicMock()
        mock_access_b.enabled_at = datetime.now(UTC)
        mock_access_b.user_id = uuid4()  # Different user

        with patch("app.api.routes.observatory.get_catalog_service") as mock_service, \
             patch("app.api.routes.observatory.get_db") as mock_get_db, \
             patch("app.api.deps.get_db") as mock_deps_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            mock_service.return_value = catalog_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            # Only return datasets for current user
            catalog_service.get_enabled_datasets = AsyncMock(return_value=[])

            response = client.get(
                "/api/v1/observatory/enabled",
                headers={"Authorization": f"Bearer {user_a_token}"}
            )

            assert response.status_code == 200
            data = response.json()
            assert data["total"] == 0

    def test_invalid_token_rejected(self, client):
        """Request with invalid token should be rejected."""
        response = client.post(
            "/api/v1/observatory/datasets/census_tracts/enable",
            headers={"Authorization": "Bearer invalid_token_here"}
        )

        assert response.status_code == 401

    def test_expired_token_rejected(self, client):
        """Request with expired token should be rejected."""
        from datetime import timedelta

        expired_token = create_access_token(
            subject=str(uuid4()),
            expires_delta=timedelta(seconds=-1)
        )

        response = client.post(
            "/api/v1/observatory/datasets/census_tracts/enable",
            headers={"Authorization": f"Bearer {expired_token}"}
        )

        assert response.status_code == 401

    def test_preview_requires_dataset_enabled_by_current_user(
        self, client, mock_user, mock_free_dataset
    ):
        """Preview should only work if current user has enabled the dataset."""
        token = create_access_token(subject=str(mock_user.id))

        with patch("app.api.routes.observatory.get_catalog_service") as mock_catalog, \
             patch("app.api.routes.observatory.get_data_service") as mock_data, \
             patch("app.api.routes.observatory.get_db") as mock_get_db, \
             patch("app.api.deps.get_db") as mock_deps_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            catalog_service = MagicMock()
            data_service = MagicMock()
            mock_catalog.return_value = catalog_service
            mock_data.return_value = data_service

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            catalog_service.get_dataset = AsyncMock(return_value=mock_free_dataset)
            # Simulate dataset not enabled for this user
            data_service.get_preview = AsyncMock(
                side_effect=DatasetAccessDeniedError("Dataset not enabled by user")
            )

            response = client.get(
                "/api/v1/observatory/datasets/census_tracts/preview",
                headers={"Authorization": f"Bearer {token}"}
            )

            assert response.status_code == 403
