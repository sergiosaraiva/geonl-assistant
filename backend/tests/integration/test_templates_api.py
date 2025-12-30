"""
Integration tests for templates API endpoints.

Uses FastAPI's dependency override system for clean mocking.
"""
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_current_user, get_current_user_optional
from app.core.security import get_password_hash
from app.main import app
from app.models.user import User


@pytest.fixture
def mock_user():
    """Create a mock user object."""
    user = MagicMock(spec=User)
    user.id = uuid4()
    user.email = "test@example.com"
    user.username = "testuser"
    user.is_active = True
    user.is_superuser = False
    user.created_at = datetime.now(UTC)
    user.tier = "pro"
    user.hashed_password = get_password_hash("TestPassword123!")
    return user


@pytest.fixture
def client(mock_user):
    """Create a test client with auth dependency overrides."""
    # Override auth dependencies to return mock user
    async def override_get_current_user():
        return mock_user

    async def override_get_current_user_optional():
        return mock_user

    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_current_user_optional] = override_get_current_user_optional

    yield TestClient(app)

    # Clean up overrides
    app.dependency_overrides.clear()


@pytest.fixture
def client_no_auth():
    """Create a test client without auth (for unauthenticated tests)."""
    # Override optional user to return None
    async def override_get_current_user_optional():
        return None

    app.dependency_overrides[get_current_user_optional] = override_get_current_user_optional

    yield TestClient(app)

    app.dependency_overrides.clear()


class MockTemplate:
    """Simple mock template object for testing."""

    def __init__(self, user_id):
        self.id = uuid4()
        self.name = "Site Selection Analysis"
        self.slug = "site-selection"
        self.description = "Find optimal locations for your business"
        self.short_description = "Find optimal locations"
        self.category = "retail_real_estate"
        self.tags = ["retail", "location"]
        self.definition = {
            "steps": [
                {
                    "id": "step1",
                    "type": "input",
                    "title": "Business Type",
                    "field": "business_type",
                    "validation": {"required": True},
                },
            ],
            "workflow": {
                "goal_template": "Find locations for {business_type}",
                "required_layers": ["geo_restaurants"],
                "operations": [],
            },
            "outputs": {
                "primary": "map",
                "include_table": True,
                "include_export": True,
            },
        }
        self.icon = "MapPin"
        self.thumbnail_url = None
        self.color = "#3B82F6"
        self.is_active = True
        self.is_public = True
        self.is_system = True
        self.use_count = 100
        self.featured_order = 1
        self.created_by = user_id
        self.created_at = datetime.now(UTC)
        self.updated_at = datetime.now(UTC)


class MockExecution:
    """Simple mock template execution object for testing."""

    def __init__(self, user_id, template_id):
        self.id = uuid4()
        self.template_id = template_id
        self.user_id = user_id
        self.inputs = {"business_type": "Restaurant"}
        self.status = "pending"
        self.workflow_id = None
        self.result_summary = None
        self.error_message = None
        self.started_at = datetime.now(UTC)
        self.completed_at = None


@pytest.fixture
def mock_template(mock_user):
    """Create a mock template object."""
    return MockTemplate(mock_user.id)


@pytest.fixture
def mock_execution(mock_user, mock_template):
    """Create a mock template execution object."""
    return MockExecution(mock_user.id, mock_template.id)


class TestListTemplatesEndpoint:
    """Tests for GET /api/v1/templates."""

    def test_list_templates_public(self, client, mock_template):
        """Should return public templates."""
        with patch("app.api.routes.templates.get_template_service") as mock_get_service:
            mock_service = MagicMock()
            mock_service.list_templates = AsyncMock(return_value=(
                [mock_template],
                1,
                ["retail_real_estate"]
            ))
            mock_get_service.return_value = mock_service

            response = client.get("/api/v1/templates")

            assert response.status_code == 200
            data = response.json()
            assert "templates" in data
            assert data["total"] == 1
            assert len(data["templates"]) == 1
            assert data["templates"][0]["name"] == "Site Selection Analysis"

    def test_list_templates_with_category_filter(self, client, mock_template):
        """Should filter templates by category."""
        with patch("app.api.routes.templates.get_template_service") as mock_get_service:
            mock_service = MagicMock()
            mock_service.list_templates = AsyncMock(return_value=(
                [mock_template], 1, ["retail_real_estate"]
            ))
            mock_get_service.return_value = mock_service

            response = client.get("/api/v1/templates?category=retail_real_estate")

            assert response.status_code == 200
            data = response.json()
            assert data["total"] == 1

    def test_list_templates_with_search(self, client, mock_template):
        """Should search templates by name/description."""
        with patch("app.api.routes.templates.get_template_service") as mock_get_service:
            mock_service = MagicMock()
            mock_service.list_templates = AsyncMock(return_value=(
                [mock_template], 1, ["retail_real_estate"]
            ))
            mock_get_service.return_value = mock_service

            response = client.get("/api/v1/templates?search=site")

            assert response.status_code == 200
            assert mock_service.list_templates.called


class TestGetFeaturedTemplatesEndpoint:
    """Tests for GET /api/v1/templates/featured."""

    def test_get_featured_templates(self, client, mock_template):
        """Should return featured templates."""
        with patch("app.api.routes.templates.get_template_service") as mock_get_service:
            mock_service = MagicMock()
            mock_service.get_featured_templates = AsyncMock(return_value=[mock_template])
            mock_get_service.return_value = mock_service

            response = client.get("/api/v1/templates/featured")

            assert response.status_code == 200
            data = response.json()
            assert len(data) == 1
            assert data[0]["slug"] == "site-selection"


class TestGetCategoriesEndpoint:
    """Tests for GET /api/v1/templates/categories."""

    def test_get_categories(self, client):
        """Should return all template categories."""
        response = client.get("/api/v1/templates/categories")

        assert response.status_code == 200
        data = response.json()
        assert "retail_real_estate" in data
        assert "logistics_operations" in data


class TestGetTemplateEndpoint:
    """Tests for GET /api/v1/templates/{slug}."""

    def test_get_template_by_slug(self, client, mock_template):
        """Should return template details by slug."""
        with patch("app.api.routes.templates.get_template_service") as mock_get_service:
            mock_service = MagicMock()
            mock_service.get_template = AsyncMock(return_value=mock_template)
            mock_get_service.return_value = mock_service

            response = client.get("/api/v1/templates/site-selection")

            assert response.status_code == 200
            data = response.json()
            assert data["name"] == "Site Selection Analysis"
            assert data["slug"] == "site-selection"
            assert "definition" in data

    def test_get_template_not_found(self, client):
        """Should return 404 for non-existent template."""
        from app.services.templates.template_service import TemplateNotFoundError

        with patch("app.api.routes.templates.get_template_service") as mock_get_service:
            mock_service = MagicMock()
            mock_service.get_template = AsyncMock(side_effect=TemplateNotFoundError("Not found"))
            mock_get_service.return_value = mock_service

            response = client.get("/api/v1/templates/nonexistent")

            assert response.status_code == 404


class TestCreateTemplateEndpoint:
    """Tests for POST /api/v1/templates."""

    def test_create_template_success(self, client, mock_template):
        """Should create new template with valid request."""
        with patch("app.api.routes.templates.get_template_service") as mock_get_service:
            mock_service = MagicMock()
            mock_service.create_template = AsyncMock(return_value=mock_template)
            mock_get_service.return_value = mock_service

            response = client.post(
                "/api/v1/templates",
                json={
                    "name": "My Custom Template",
                    "slug": "my-custom-template",
                    "description": "A custom template",
                    "category": "retail_real_estate",
                    "tags": ["custom"],
                    "definition": {
                        "steps": [
                            {
                                "id": "step1",
                                "type": "input",
                                "title": "Name",
                                "field": "name",
                            }
                        ],
                        "workflow": {
                            "goal_template": "Test {name}",
                            "required_layers": [],
                            "operations": [],
                        },
                        "outputs": {
                            "primary": "map",
                            "include_table": True,
                            "include_export": True,
                        },
                    },
                    "is_public": False,
                },
            )

            assert response.status_code == 201

    def test_create_template_without_auth(self, client_no_auth):
        """Should return 401 without authentication."""
        # Clear all overrides to test without auth
        app.dependency_overrides.clear()

        with TestClient(app) as raw_client:
            response = raw_client.post(
                "/api/v1/templates",
                json={
                    "name": "Test",
                    "slug": "test",
                    "category": "retail_real_estate",
                    "tags": [],
                    "definition": {},
                    "is_public": False,
                },
            )

            assert response.status_code == 401

    def test_create_template_duplicate_slug(self, client):
        """Should return 409 for duplicate slug."""
        from app.services.templates.template_service import TemplateSlugExistsError

        with patch("app.api.routes.templates.get_template_service") as mock_get_service:
            mock_service = MagicMock()
            mock_service.create_template = AsyncMock(side_effect=TemplateSlugExistsError("Slug exists"))
            mock_get_service.return_value = mock_service

            response = client.post(
                "/api/v1/templates",
                json={
                    "name": "Test",
                    "slug": "existing-slug",
                    "category": "retail_real_estate",
                    "tags": [],
                    "definition": {
                        "steps": [
                            {
                                "id": "step1",
                                "type": "input",
                                "title": "Name",
                                "field": "name",
                            }
                        ],
                        "workflow": {
                            "goal_template": "Test",
                            "required_layers": [],
                            "operations": [],
                        },
                        "outputs": {
                            "primary": "map",
                            "include_table": True,
                            "include_export": True,
                        },
                    },
                    "is_public": False,
                },
            )

            assert response.status_code == 409
            assert "exists" in response.json()["detail"].lower()


class TestUpdateTemplateEndpoint:
    """Tests for PATCH /api/v1/templates/{template_id}."""

    def test_update_template_success(self, client, mock_template):
        """Should update template with valid request."""
        with patch("app.api.routes.templates.get_template_service") as mock_get_service:
            mock_template.name = "Updated Name"
            mock_service = MagicMock()
            mock_service.update_template = AsyncMock(return_value=mock_template)
            mock_get_service.return_value = mock_service

            response = client.patch(
                f"/api/v1/templates/{mock_template.id}",
                json={"name": "Updated Name"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["name"] == "Updated Name"

    def test_update_template_permission_denied(self, client, mock_template):
        """Should return 403 for unauthorized update."""
        from app.services.templates.template_service import TemplatePermissionError

        with patch("app.api.routes.templates.get_template_service") as mock_get_service:
            mock_service = MagicMock()
            mock_service.update_template = AsyncMock(side_effect=TemplatePermissionError("Permission denied"))
            mock_get_service.return_value = mock_service

            response = client.patch(
                f"/api/v1/templates/{mock_template.id}",
                json={"name": "Updated Name"},
            )

            assert response.status_code == 403


class TestDeleteTemplateEndpoint:
    """Tests for DELETE /api/v1/templates/{template_id}."""

    def test_delete_template_success(self, client, mock_template):
        """Should delete template and return 204."""
        with patch("app.api.routes.templates.get_template_service") as mock_get_service:
            mock_service = MagicMock()
            mock_service.delete_template = AsyncMock(return_value=None)
            mock_get_service.return_value = mock_service

            response = client.delete(f"/api/v1/templates/{mock_template.id}")

            assert response.status_code == 204


class TestDuplicateTemplateEndpoint:
    """Tests for POST /api/v1/templates/{template_id}/duplicate."""

    def test_duplicate_template_success(self, client, mock_user, mock_template):
        """Should duplicate template with new slug."""
        with patch("app.api.routes.templates.get_template_service") as mock_get_service:
            # Create a duplicate template object
            duplicate = MockTemplate(mock_user.id)
            duplicate.id = uuid4()
            duplicate.name = "Copy of Site Selection Analysis"
            duplicate.slug = "site-selection-copy-12345"
            duplicate.is_public = False
            duplicate.is_system = False
            duplicate.use_count = 0
            duplicate.featured_order = None

            mock_service = MagicMock()
            mock_service.duplicate_template = AsyncMock(return_value=duplicate)
            mock_get_service.return_value = mock_service

            response = client.post(f"/api/v1/templates/{mock_template.id}/duplicate")

            # Duplicate returns 200 OK (not 201 Created)
            assert response.status_code == 200
            data = response.json()
            assert data["name"].startswith("Copy of")
            assert data["is_public"] is False


class TestExecuteTemplateEndpoint:
    """Tests for POST /api/v1/templates/execute."""

    def test_execute_template_success(self, client, mock_template, mock_execution):
        """Should start template execution."""
        with patch("app.api.routes.templates.get_template_service") as mock_get_service:
            mock_service = MagicMock()
            mock_service.execute_template = AsyncMock(return_value=mock_execution)
            mock_service.get_template = AsyncMock(return_value=mock_template)
            mock_get_service.return_value = mock_service

            response = client.post(
                "/api/v1/templates/execute",
                json={
                    "template_slug": "site-selection",
                    "inputs": {
                        "business_type": "Restaurant",
                    },
                },
            )

            # Execute endpoint returns 200 OK (no 201 status code set)
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "pending"

    def test_execute_template_validation_error(self, client):
        """Should return 400 for invalid inputs."""
        from app.services.templates.template_service import TemplateValidationError

        with patch("app.api.routes.templates.get_template_service") as mock_get_service:
            mock_service = MagicMock()
            mock_service.execute_template = AsyncMock(
                side_effect=TemplateValidationError("Field 'name' is required")
            )
            mock_get_service.return_value = mock_service

            response = client.post(
                "/api/v1/templates/execute",
                json={
                    "template_slug": "site-selection",
                    "inputs": {"other": "value"},
                },
            )

            assert response.status_code == 400
            assert "required" in response.json()["detail"].lower()


class TestGetExecutionEndpoint:
    """Tests for GET /api/v1/templates/executions/{execution_id}."""

    def test_get_execution_success(self, client, mock_execution, mock_template):
        """Should return execution details."""
        with patch("app.api.routes.templates.get_template_service") as mock_get_service:
            mock_service = MagicMock()
            mock_service.get_execution = AsyncMock(return_value=mock_execution)
            mock_service.get_template = AsyncMock(return_value=mock_template)
            mock_get_service.return_value = mock_service

            response = client.get(f"/api/v1/templates/executions/{mock_execution.id}")

            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "pending"

    def test_get_execution_not_found(self, client):
        """Should return 404 for non-existent execution."""
        from app.services.templates.template_service import TemplateNotFoundError

        with patch("app.api.routes.templates.get_template_service") as mock_get_service:
            mock_service = MagicMock()
            mock_service.get_execution = AsyncMock(side_effect=TemplateNotFoundError("Not found"))
            mock_get_service.return_value = mock_service

            response = client.get(f"/api/v1/templates/executions/{uuid4()}")

            assert response.status_code == 404


class TestListExecutionsEndpoint:
    """Tests for GET /api/v1/templates/executions."""

    def test_list_executions(self, client, mock_execution, mock_template):
        """Should return user's executions."""
        with patch("app.api.routes.templates.get_template_service") as mock_get_service:
            mock_service = MagicMock()
            mock_service.list_executions = AsyncMock(return_value=([mock_execution], 1))
            mock_service.get_template = AsyncMock(return_value=mock_template)
            mock_get_service.return_value = mock_service

            response = client.get("/api/v1/templates/executions")

            assert response.status_code == 200
            data = response.json()
            assert data["total"] == 1
            assert len(data["executions"]) == 1


class TestTemplateAPIKeyAuthentication:
    """Tests for API key authentication on template endpoints."""

    def test_templates_list_public_no_auth(self, mock_template):
        """Template listing should work without authentication."""
        # Clear overrides and set up for anonymous access
        app.dependency_overrides.clear()

        async def override_optional_user():
            return None

        app.dependency_overrides[get_current_user_optional] = override_optional_user

        try:
            with patch("app.api.routes.templates.get_template_service") as mock_get_service:
                mock_service = MagicMock()
                mock_service.list_templates = AsyncMock(return_value=(
                    [mock_template], 1, ["retail_real_estate"]
                ))
                mock_get_service.return_value = mock_service

                with TestClient(app) as raw_client:
                    response = raw_client.get("/api/v1/templates")

                    assert response.status_code == 200
        finally:
            app.dependency_overrides.clear()

    def test_execute_requires_authentication(self):
        """Template execution should require authentication."""
        app.dependency_overrides.clear()

        try:
            with TestClient(app) as raw_client:
                response = raw_client.post(
                    "/api/v1/templates/execute",
                    json={
                        "template_slug": "site-selection",
                        "inputs": {"business_type": "Restaurant"},
                    },
                )

                assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_create_requires_authentication(self):
        """Template creation should require authentication."""
        app.dependency_overrides.clear()

        try:
            with TestClient(app) as raw_client:
                response = raw_client.post(
                    "/api/v1/templates",
                    json={
                        "name": "Test",
                        "slug": "test",
                        "category": "retail_real_estate",
                        "tags": [],
                        "definition": {},
                        "is_public": False,
                    },
                )

                assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()
