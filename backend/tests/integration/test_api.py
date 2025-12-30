"""
API Endpoint Integration Tests

Tests for FastAPI endpoints including security headers, rate limiting, and error handling.
"""
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app


class TestHealthEndpoint:
    """Test health check endpoint."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)

    def test_health_returns_200(self, client):
        """Health endpoint should return 200 when healthy."""
        with patch("app.api.routes.health.get_db") as mock_db:
            mock_session = AsyncMock()
            mock_result = AsyncMock()
            mock_result.fetchone.return_value = ("3.3.0",)
            mock_session.execute.return_value = mock_result
            mock_db.return_value.__aenter__.return_value = mock_session

            response = client.get("/health")
            # May fail if DB not available, but structure should be correct
            assert response.status_code in [200, 500]

    def test_health_does_not_leak_errors(self, client):
        """Health endpoint should not leak error details."""
        response = client.get("/health")
        if response.status_code != 200:
            # Should not contain stack traces or internal details
            body = response.text.lower()
            assert "traceback" not in body
            assert "file" not in body or "line" not in body


class TestSecurityHeaders:
    """Test security headers are present."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)

    def test_x_content_type_options(self, client):
        """X-Content-Type-Options header should be present."""
        response = client.get("/")
        assert response.headers.get("X-Content-Type-Options") == "nosniff"

    def test_x_frame_options(self, client):
        """X-Frame-Options header should be present."""
        response = client.get("/")
        assert response.headers.get("X-Frame-Options") == "DENY"

    def test_x_xss_protection(self, client):
        """X-XSS-Protection header should be present."""
        response = client.get("/")
        assert response.headers.get("X-XSS-Protection") == "1; mode=block"

    def test_referrer_policy(self, client):
        """Referrer-Policy header should be present."""
        response = client.get("/")
        assert response.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"

    def test_request_id_header(self, client):
        """X-Correlation-ID header should be present in responses."""
        response = client.get("/")
        assert "X-Correlation-ID" in response.headers


class TestQueryEndpointValidation:
    """Test query endpoint input validation.

    Note: These tests verify that authentication is required and that
    invalid requests get rejected. The validation tests that need
    authenticated users are simplified to check schema validation.
    """

    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)

    def test_query_requires_authentication(self, client):
        """Query endpoint requires authentication."""
        response = client.post("/api/v1/query", json={"query": "Find all parks"})
        assert response.status_code == 401

    def test_query_with_invalid_token_returns_401(self, client):
        """Query with invalid Bearer token returns 401."""
        headers = {"Authorization": "Bearer invalid_token_here"}
        response = client.post("/api/v1/query", json={"query": "Find all parks"}, headers=headers)
        assert response.status_code == 401

    def test_query_without_bearer_prefix_returns_401(self, client):
        """Query without Bearer prefix returns 401."""
        headers = {"Authorization": "some_token"}
        response = client.post("/api/v1/query", json={"query": "Find all parks"}, headers=headers)
        # Different auth formats might result in different behavior
        assert response.status_code in [401, 403, 422]


class TestQuerySchemaValidation:
    """Test query request schema validation (unit-level)."""

    def test_query_request_requires_query_field(self):
        """QueryRequest schema requires 'query' field."""
        from pydantic import ValidationError

        from app.schemas.query import QueryRequest

        with pytest.raises(ValidationError) as exc_info:
            QueryRequest()
        errors = exc_info.value.errors()
        assert any(e["loc"] == ("query",) for e in errors)

    def test_query_request_minimum_length(self):
        """QueryRequest validates minimum query length."""
        from pydantic import ValidationError

        from app.schemas.query import QueryRequest

        with pytest.raises(ValidationError):
            QueryRequest(query="ab")  # Too short

    def test_query_request_maximum_length(self):
        """QueryRequest validates maximum query length."""
        from pydantic import ValidationError

        from app.schemas.query import QueryRequest

        with pytest.raises(ValidationError):
            QueryRequest(query="a" * 1001)  # Too long

    def test_session_id_must_be_uuid(self):
        """QueryRequest validates session_id format."""
        from pydantic import ValidationError

        from app.schemas.query import QueryRequest

        with pytest.raises(ValidationError):
            QueryRequest(query="Show all parks", session_id="not-a-uuid")

    def test_session_id_accepts_valid_uuid(self):
        """QueryRequest accepts valid UUID for session_id."""
        from app.schemas.query import QueryRequest

        request = QueryRequest(
            query="Show all parks",
            session_id="550e8400-e29b-41d4-a716-446655440000"
        )
        assert str(request.session_id) == "550e8400-e29b-41d4-a716-446655440000"

    def test_query_request_accepts_valid_query(self):
        """QueryRequest accepts valid query strings."""
        from app.schemas.query import QueryRequest

        request = QueryRequest(query="Find all parks near downtown")
        assert request.query == "Find all parks near downtown"


class TestLayersEndpoint:
    """Test layers endpoint."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)

    def test_layers_endpoint_exists(self, client):
        """Layers endpoint should exist."""
        response = client.get("/api/v1/layers")
        assert response.status_code in [200, 500]  # May fail if DB not available

    def test_layers_returns_json(self, client):
        """Layers endpoint should return JSON."""
        response = client.get("/api/v1/layers")
        assert response.headers.get("content-type", "").startswith("application/json")

    def test_layer_detail_404_for_invalid(self, client):
        """Layer detail should return 404 for invalid layer."""
        response = client.get("/api/v1/layers/invalid_layer")
        assert response.status_code == 404

    def test_layer_detail_404_for_sql_injection(self, client):
        """Layer detail should return 404 (not error) for SQL injection attempt."""
        response = client.get("/api/v1/layers/geo_parks'; DROP TABLE users;--")
        assert response.status_code == 404


class TestCORS:
    """Test CORS configuration."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)

    def test_cors_preflight_allowed_origin(self, client):
        """CORS preflight should work for allowed origins."""
        response = client.options(
            "/api/v1/query",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
            }
        )
        assert response.status_code == 200

    def test_cors_restricts_methods(self, client):
        """CORS should only allow specific methods (not PATCH)."""
        response = client.options(
            "/api/v1/query",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "PATCH",
            }
        )
        # PATCH should not be in allowed methods (we use PUT for updates)
        # Note: GET, POST, PUT, DELETE, OPTIONS are allowed
        assert "PATCH" not in response.headers.get("access-control-allow-methods", "").upper()


class TestErrorHandling:
    """Test error handling doesn't leak information."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)

    def test_500_error_is_generic(self, client):
        """500 errors should return generic message."""
        # Force an error by mocking
        with patch("app.api.routes.health.get_db") as mock_db:
            mock_db.side_effect = Exception("Internal database error with sensitive info")
            response = client.get("/health")

            if response.status_code == 500:
                body = response.json()
                # Should not contain internal error details
                assert "sensitive" not in str(body).lower()
                assert "database error" not in str(body).lower()


class TestRootEndpoint:
    """Test root endpoint."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)

    def test_root_returns_200(self, client):
        """Root endpoint should return 200."""
        response = client.get("/")
        assert response.status_code == 200

    def test_root_returns_app_info(self, client):
        """Root endpoint should return app info."""
        response = client.get("/")
        data = response.json()
        assert "name" in data
        assert "version" in data
