"""
Integration tests for API key scope enforcement on saved queries endpoints.
"""
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_api_key_user, get_current_user_optional
from app.core.database import get_db
from app.main import app
from app.models.api_key import APIKey
from app.schemas.query import QueryResponse


@pytest.fixture
def mock_user():
    """Create a mock user object."""
    user = MagicMock()
    user.id = uuid4()
    user.email = "test@example.com"
    user.username = "testuser"
    user.is_active = True
    user.created_at = datetime.now(UTC)
    return user


@pytest.fixture
def mock_api_key_read_only(mock_user):
    """Create a mock API key with read-only saved_queries scope."""
    api_key = MagicMock(spec=APIKey)
    api_key.id = uuid4()
    api_key.key_prefix = "sk_test_abc"
    api_key.user_id = mock_user.id
    api_key.scopes = ["saved_queries:read"]
    api_key.rate_limit_per_minute = 60
    return api_key


@pytest.fixture
def mock_api_key_write_only(mock_user):
    """Create a mock API key with write-only saved_queries scope."""
    api_key = MagicMock(spec=APIKey)
    api_key.id = uuid4()
    api_key.key_prefix = "sk_test_def"
    api_key.user_id = mock_user.id
    api_key.scopes = ["saved_queries:write"]
    api_key.rate_limit_per_minute = 60
    return api_key


@pytest.fixture
def mock_api_key_full_access(mock_user):
    """Create a mock API key with both read and write saved_queries scopes."""
    api_key = MagicMock(spec=APIKey)
    api_key.id = uuid4()
    api_key.key_prefix = "sk_test_ghi"
    api_key.user_id = mock_user.id
    api_key.scopes = ["saved_queries:read", "saved_queries:write"]
    api_key.rate_limit_per_minute = 60
    return api_key


@pytest.fixture
def mock_api_key_no_scope(mock_user):
    """Create a mock API key without saved_queries scope."""
    api_key = MagicMock(spec=APIKey)
    api_key.id = uuid4()
    api_key.key_prefix = "sk_test_jkl"
    api_key.user_id = mock_user.id
    api_key.scopes = ["query", "export"]  # No saved_queries scopes
    api_key.rate_limit_per_minute = 60
    return api_key


@pytest.fixture
def sample_query_intent():
    """Sample query intent for testing."""
    return {
        "action": "select",
        "target_layer": "geo_parks",
        "columns": ["*"],
        "filters": [],
        "limit": 100,
    }


@pytest.fixture
def mock_saved_query(mock_user, sample_query_intent):
    """Create a mock saved query object."""
    query = MagicMock()
    query.id = uuid4()
    query.user_id = mock_user.id
    query.name = "Test Query"
    query.description = "A test query"
    query.natural_query = "Find all parks"
    query.query_intent = sample_query_intent
    query.is_public = False
    query.share_token = None
    query.tags = ["parks", "test"]
    query.run_count = 0
    query.last_run_at = None
    query.created_at = datetime.now(UTC)
    query.updated_at = datetime.now(UTC)
    query.user = mock_user
    return query


def create_mock_db():
    """Create a mock database session."""
    mock_db = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.rollback = AsyncMock()
    mock_db.close = AsyncMock()
    return mock_db


def create_api_key_user_override(mock_user, mock_api_key):
    """Create a dependency override for API key authentication."""
    mock_user._api_key = mock_api_key

    async def override():
        return mock_user

    return override


class TestListSavedQueriesScopes:
    """Tests for GET /api/v1/queries/saved scope enforcement."""

    def test_list_with_read_scope_success(self, mock_user, mock_api_key_read_only):
        """List queries with saved_queries:read scope should succeed."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_read_only

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                from unittest.mock import patch

                with patch("app.services.saved_query_service.SavedQueryService.get_user_queries") as mock_get:
                    mock_get.return_value = ([], 0)

                    response = client.get(
                        "/api/v1/queries/saved",
                        headers={"X-API-Key": "sk_test_abc123"},
                    )

                    assert response.status_code == 200
                    data = response.json()
                    assert data["queries"] == []
        finally:
            app.dependency_overrides.clear()

    def test_list_with_write_scope_fails(self, mock_user, mock_api_key_write_only):
        """List queries with only saved_queries:write scope should fail."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_write_only

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                response = client.get(
                    "/api/v1/queries/saved",
                    headers={"X-API-Key": "sk_test_def123"},
                )

                assert response.status_code == 403
                assert "saved_queries:read" in response.json()["detail"]
        finally:
            app.dependency_overrides.clear()

    def test_list_without_scope_fails(self, mock_user, mock_api_key_no_scope):
        """List queries without saved_queries scope should fail."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_no_scope

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                response = client.get(
                    "/api/v1/queries/saved",
                    headers={"X-API-Key": "sk_test_jkl123"},
                )

                assert response.status_code == 403
                assert "saved_queries:read" in response.json()["detail"]
        finally:
            app.dependency_overrides.clear()


class TestGetSavedQueryScopes:
    """Tests for GET /api/v1/queries/saved/{query_id} scope enforcement."""

    def test_get_with_read_scope_success(self, mock_user, mock_api_key_read_only, mock_saved_query):
        """Get query with saved_queries:read scope should succeed."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_read_only

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                from unittest.mock import patch

                with patch("app.services.saved_query_service.SavedQueryService.get_query") as mock_get:
                    mock_get.return_value = mock_saved_query

                    response = client.get(
                        f"/api/v1/queries/saved/{mock_saved_query.id}",
                        headers={"X-API-Key": "sk_test_abc123"},
                    )

                    assert response.status_code == 200
                    data = response.json()
                    assert data["name"] == "Test Query"
        finally:
            app.dependency_overrides.clear()

    def test_get_without_scope_fails(self, mock_user, mock_api_key_no_scope):
        """Get query without saved_queries scope should fail."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_no_scope

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                response = client.get(
                    f"/api/v1/queries/saved/{uuid4()}",
                    headers={"X-API-Key": "sk_test_jkl123"},
                )

                assert response.status_code == 403
                assert "saved_queries:read" in response.json()["detail"]
        finally:
            app.dependency_overrides.clear()


class TestSaveQueryScopes:
    """Tests for POST /api/v1/queries/saved scope enforcement."""

    def test_save_with_write_scope_success(self, mock_user, mock_api_key_write_only, sample_query_intent):
        """Save query with saved_queries:write scope should succeed."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_write_only

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                from unittest.mock import patch

                with patch("app.services.saved_query_service.SavedQueryService.save_query") as mock_save:
                    mock_query = MagicMock()
                    mock_query.id = uuid4()
                    mock_query.name = "My Parks Query"
                    mock_query.description = "Find all parks"
                    mock_query.natural_query = "Find all parks"
                    mock_query.query_intent = sample_query_intent
                    mock_query.is_public = False
                    mock_query.share_token = None
                    mock_query.tags = ["parks"]
                    mock_query.run_count = 0
                    mock_query.last_run_at = None
                    mock_query.created_at = datetime.now(UTC)
                    mock_query.updated_at = datetime.now(UTC)

                    mock_save.return_value = mock_query

                    response = client.post(
                        "/api/v1/queries/saved",
                        headers={"X-API-Key": "sk_test_def123"},
                        json={
                            "name": "My Parks Query",
                            "description": "Find all parks",
                            "natural_query": "Find all parks",
                            "query_intent": sample_query_intent,
                            "tags": ["parks"],
                        },
                    )

                    assert response.status_code == 201
                    data = response.json()
                    assert data["name"] == "My Parks Query"
        finally:
            app.dependency_overrides.clear()

    def test_save_with_read_scope_fails(self, mock_user, mock_api_key_read_only, sample_query_intent):
        """Save query with only saved_queries:read scope should fail."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_read_only

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                response = client.post(
                    "/api/v1/queries/saved",
                    headers={"X-API-Key": "sk_test_abc123"},
                    json={
                        "name": "My Query",
                        "natural_query": "Find all parks",
                        "query_intent": sample_query_intent,
                    },
                )

                assert response.status_code == 403
                assert "saved_queries:write" in response.json()["detail"]
        finally:
            app.dependency_overrides.clear()


class TestUpdateSavedQueryScopes:
    """Tests for PUT /api/v1/queries/saved/{query_id} scope enforcement."""

    def test_update_with_write_scope_success(self, mock_user, mock_api_key_write_only, mock_saved_query):
        """Update query with saved_queries:write scope should succeed."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_write_only

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                from unittest.mock import patch

                with patch("app.services.saved_query_service.SavedQueryService.update_query") as mock_update:
                    updated_query = mock_saved_query
                    updated_query.name = "Updated Name"
                    mock_update.return_value = updated_query

                    response = client.put(
                        f"/api/v1/queries/saved/{mock_saved_query.id}",
                        headers={"X-API-Key": "sk_test_def123"},
                        json={"name": "Updated Name"},
                    )

                    assert response.status_code == 200
                    data = response.json()
                    assert data["name"] == "Updated Name"
        finally:
            app.dependency_overrides.clear()

    def test_update_with_read_scope_fails(self, mock_user, mock_api_key_read_only, mock_saved_query):
        """Update query with only saved_queries:read scope should fail."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_read_only

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                response = client.put(
                    f"/api/v1/queries/saved/{mock_saved_query.id}",
                    headers={"X-API-Key": "sk_test_abc123"},
                    json={"name": "New Name"},
                )

                assert response.status_code == 403
                assert "saved_queries:write" in response.json()["detail"]
        finally:
            app.dependency_overrides.clear()


class TestDeleteSavedQueryScopes:
    """Tests for DELETE /api/v1/queries/saved/{query_id} scope enforcement."""

    def test_delete_with_write_scope_success(self, mock_user, mock_api_key_write_only, mock_saved_query):
        """Delete query with saved_queries:write scope should succeed."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_write_only

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                from unittest.mock import patch

                with patch("app.services.saved_query_service.SavedQueryService.delete_query") as mock_delete:
                    mock_delete.return_value = None

                    response = client.delete(
                        f"/api/v1/queries/saved/{mock_saved_query.id}",
                        headers={"X-API-Key": "sk_test_def123"},
                    )

                    assert response.status_code == 204
        finally:
            app.dependency_overrides.clear()

    def test_delete_with_read_scope_fails(self, mock_user, mock_api_key_read_only, mock_saved_query):
        """Delete query with only saved_queries:read scope should fail."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_read_only

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                response = client.delete(
                    f"/api/v1/queries/saved/{mock_saved_query.id}",
                    headers={"X-API-Key": "sk_test_abc123"},
                )

                assert response.status_code == 403
                assert "saved_queries:write" in response.json()["detail"]
        finally:
            app.dependency_overrides.clear()


class TestRunSavedQueryScopes:
    """Tests for POST /api/v1/queries/saved/{query_id}/run scope enforcement."""

    def test_run_with_read_scope_success(self, mock_user, mock_api_key_read_only, mock_saved_query):
        """Run query with saved_queries:read scope should succeed."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_read_only

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                from unittest.mock import patch

                with patch("app.services.saved_query_service.SavedQueryService.get_query") as mock_get, \
                     patch("app.services.saved_query_service.SavedQueryService.record_run") as mock_record, \
                     patch("app.services.orchestrator.QueryOrchestrator.execute_from_intent") as mock_execute:

                    mock_get.return_value = mock_saved_query
                    mock_record.return_value = None

                    mock_response = QueryResponse(
                        success=True,
                        query="Find all parks",
                        generated_sql="SELECT * FROM geo_parks LIMIT 100",
                        result_count=5,
                        geojson={"type": "FeatureCollection", "features": []},
                        explanation="Found 5 parks",
                        suggestions=[],
                        execution_time_ms=100,
                    )
                    mock_execute.return_value = mock_response

                    response = client.post(
                        f"/api/v1/queries/saved/{mock_saved_query.id}/run",
                        headers={"X-API-Key": "sk_test_abc123"},
                    )

                    assert response.status_code == 200
                    data = response.json()
                    assert data["success"] is True
        finally:
            app.dependency_overrides.clear()

    def test_run_without_scope_fails(self, mock_user, mock_api_key_no_scope, mock_saved_query):
        """Run query without saved_queries scope should fail."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_no_scope

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                response = client.post(
                    f"/api/v1/queries/saved/{mock_saved_query.id}/run",
                    headers={"X-API-Key": "sk_test_jkl123"},
                )

                assert response.status_code == 403
                assert "saved_queries:read" in response.json()["detail"]
        finally:
            app.dependency_overrides.clear()


class TestShareQueryScopes:
    """Tests for POST /api/v1/queries/saved/{query_id}/share scope enforcement."""

    def test_share_with_write_scope_success(self, mock_user, mock_api_key_write_only, mock_saved_query):
        """Share query with saved_queries:write scope should succeed."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_write_only

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                from unittest.mock import patch

                with patch("app.services.saved_query_service.SavedQueryService.share_query") as mock_share, \
                     patch("app.services.saved_query_service.SavedQueryService.get_query") as mock_get:

                    share_token = uuid4()
                    share_url = f"http://localhost:3000/query/{share_token}"
                    mock_share.return_value = share_url

                    shared_query = mock_saved_query
                    shared_query.share_token = share_token
                    shared_query.is_public = True
                    mock_get.return_value = shared_query

                    response = client.post(
                        f"/api/v1/queries/saved/{mock_saved_query.id}/share",
                        headers={"X-API-Key": "sk_test_def123"},
                    )

                    assert response.status_code == 200
                    data = response.json()
                    assert "share_url" in data
        finally:
            app.dependency_overrides.clear()

    def test_share_with_read_scope_fails(self, mock_user, mock_api_key_read_only, mock_saved_query):
        """Share query with only saved_queries:read scope should fail."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_read_only

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                response = client.post(
                    f"/api/v1/queries/saved/{mock_saved_query.id}/share",
                    headers={"X-API-Key": "sk_test_abc123"},
                )

                assert response.status_code == 403
                assert "saved_queries:write" in response.json()["detail"]
        finally:
            app.dependency_overrides.clear()


class TestDuplicateQueryScopes:
    """Tests for POST /api/v1/queries/saved/{query_id}/duplicate scope enforcement."""

    def test_duplicate_with_write_scope_success(self, mock_user, mock_api_key_write_only, mock_saved_query):
        """Duplicate query with saved_queries:write scope should succeed."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_write_only

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                from unittest.mock import patch

                with patch("app.services.saved_query_service.SavedQueryService.duplicate_query") as mock_dup:
                    duplicated_query = mock_saved_query
                    duplicated_query.id = uuid4()
                    duplicated_query.name = "Test Query (copy)"
                    mock_dup.return_value = duplicated_query

                    response = client.post(
                        f"/api/v1/queries/saved/{mock_saved_query.id}/duplicate",
                        headers={"X-API-Key": "sk_test_def123"},
                    )

                    assert response.status_code == 200
                    data = response.json()
                    assert "(copy)" in data["name"]
        finally:
            app.dependency_overrides.clear()

    def test_duplicate_with_read_scope_fails(self, mock_user, mock_api_key_read_only, mock_saved_query):
        """Duplicate query with only saved_queries:read scope should fail."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_read_only

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                response = client.post(
                    f"/api/v1/queries/saved/{mock_saved_query.id}/duplicate",
                    headers={"X-API-Key": "sk_test_abc123"},
                )

                assert response.status_code == 403
                assert "saved_queries:write" in response.json()["detail"]
        finally:
            app.dependency_overrides.clear()


class TestPublicQueryScopes:
    """Tests for public query endpoints scope enforcement."""

    def test_run_public_query_with_read_scope_success(self, mock_user, mock_api_key_read_only, mock_saved_query):
        """Run public query with saved_queries:read scope should succeed."""
        share_token = uuid4()
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_read_only

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                from unittest.mock import patch

                with patch("app.services.saved_query_service.SavedQueryService.get_public_query") as mock_get, \
                     patch("app.services.saved_query_service.SavedQueryService.record_run") as mock_record, \
                     patch("app.services.orchestrator.QueryOrchestrator.execute_from_intent") as mock_execute:

                    public_query = mock_saved_query
                    public_query.share_token = share_token
                    public_query.is_public = True

                    mock_get.return_value = public_query
                    mock_record.return_value = None

                    mock_response = QueryResponse(
                        success=True,
                        query="Find all parks",
                        generated_sql="SELECT * FROM geo_parks LIMIT 100",
                        result_count=5,
                        geojson={"type": "FeatureCollection", "features": []},
                        explanation="Found 5 parks",
                        suggestions=[],
                        execution_time_ms=100,
                    )
                    mock_execute.return_value = mock_response

                    response = client.post(
                        f"/api/v1/queries/public/{share_token}/run",
                        headers={"X-API-Key": "sk_test_abc123"},
                    )

                    assert response.status_code == 200
                    data = response.json()
                    assert data["success"] is True
        finally:
            app.dependency_overrides.clear()

    def test_run_public_query_without_scope_fails(self, mock_user, mock_api_key_no_scope):
        """Run public query without saved_queries scope should fail."""
        share_token = uuid4()
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_no_scope

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                response = client.post(
                    f"/api/v1/queries/public/{share_token}/run",
                    headers={"X-API-Key": "sk_test_jkl123"},
                )

                assert response.status_code == 403
                assert "saved_queries:read" in response.json()["detail"]
        finally:
            app.dependency_overrides.clear()

    def test_import_public_query_with_write_scope_success(self, mock_user, mock_api_key_write_only, mock_saved_query):
        """Import public query with saved_queries:write scope should succeed."""
        share_token = uuid4()
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_write_only

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                from unittest.mock import patch

                with patch("app.services.saved_query_service.SavedQueryService.get_public_query") as mock_get_public, \
                     patch("app.services.saved_query_service.SavedQueryService.save_query") as mock_save:

                    public_query = mock_saved_query
                    public_query.share_token = share_token
                    public_query.is_public = True

                    mock_get_public.return_value = public_query

                    imported_query = MagicMock()
                    imported_query.id = uuid4()
                    imported_query.name = "Test Query (imported)"
                    imported_query.description = "A test query"
                    imported_query.natural_query = "Find all parks"
                    imported_query.query_intent = mock_saved_query.query_intent
                    imported_query.is_public = False
                    imported_query.share_token = None
                    imported_query.tags = ["parks", "test"]
                    imported_query.run_count = 0
                    imported_query.last_run_at = None
                    imported_query.created_at = datetime.now(UTC)
                    imported_query.updated_at = datetime.now(UTC)
                    mock_save.return_value = imported_query

                    response = client.post(
                        f"/api/v1/queries/public/{share_token}/import",
                        headers={"X-API-Key": "sk_test_def123"},
                    )

                    assert response.status_code == 201
                    data = response.json()
                    assert "(imported)" in data["name"]
        finally:
            app.dependency_overrides.clear()

    def test_import_public_query_with_read_scope_fails(self, mock_user, mock_api_key_read_only):
        """Import public query with only saved_queries:read scope should fail."""
        share_token = uuid4()
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_read_only

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                response = client.post(
                    f"/api/v1/queries/public/{share_token}/import",
                    headers={"X-API-Key": "sk_test_abc123"},
                )

                assert response.status_code == 403
                assert "saved_queries:write" in response.json()["detail"]
        finally:
            app.dependency_overrides.clear()


class TestFullAccessScopes:
    """Tests for API keys with full saved_queries access (both read and write)."""

    def test_full_access_can_read(self, mock_user, mock_api_key_full_access):
        """API key with both scopes can perform read operations."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_full_access

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                from unittest.mock import patch

                with patch("app.services.saved_query_service.SavedQueryService.get_user_queries") as mock_get:
                    mock_get.return_value = ([], 0)

                    response = client.get(
                        "/api/v1/queries/saved",
                        headers={"X-API-Key": "sk_test_ghi123"},
                    )

                    assert response.status_code == 200
        finally:
            app.dependency_overrides.clear()

    def test_full_access_can_write(self, mock_user, mock_api_key_full_access, sample_query_intent):
        """API key with both scopes can perform write operations."""
        mock_db = create_mock_db()
        mock_user._api_key = mock_api_key_full_access

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_current_user_optional] = lambda: None
        app.dependency_overrides[get_api_key_user] = lambda: mock_user

        try:
            with TestClient(app) as client:
                from unittest.mock import patch

                with patch("app.services.saved_query_service.SavedQueryService.save_query") as mock_save:
                    mock_query = MagicMock()
                    mock_query.id = uuid4()
                    mock_query.name = "My Query"
                    mock_query.description = "Test"
                    mock_query.natural_query = "Find all parks"
                    mock_query.query_intent = sample_query_intent
                    mock_query.is_public = False
                    mock_query.share_token = None
                    mock_query.tags = []
                    mock_query.run_count = 0
                    mock_query.last_run_at = None
                    mock_query.created_at = datetime.now(UTC)
                    mock_query.updated_at = datetime.now(UTC)

                    mock_save.return_value = mock_query

                    response = client.post(
                        "/api/v1/queries/saved",
                        headers={"X-API-Key": "sk_test_ghi123"},
                        json={
                            "name": "My Query",
                            "natural_query": "Find all parks",
                            "query_intent": sample_query_intent,
                        },
                    )

                    assert response.status_code == 201
        finally:
            app.dependency_overrides.clear()
