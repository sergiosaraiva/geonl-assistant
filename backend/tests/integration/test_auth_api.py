"""
Integration tests for authentication API endpoints.
"""
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token, get_password_hash
from app.main import app


@pytest.fixture
def client():
    """Create a test client."""
    return TestClient(app)


@pytest.fixture
def mock_user():
    """Create a mock user object without API key (JWT auth)."""
    from app.models.user import User

    user = MagicMock(spec=User)
    user.id = uuid4()
    user.email = "test@example.com"
    user.username = "testuser"
    user.is_active = True
    user.is_superuser = False
    user.created_at = datetime.now(UTC)
    user.hashed_password = get_password_hash("TestPassword123!")
    # Ensure no _api_key attribute (JWT auth bypasses rate limiting)
    if hasattr(user, '_api_key'):
        delattr(user, '_api_key')
    return user


class TestRegisterEndpoint:
    """Tests for POST /api/v1/auth/register."""

    def test_register_success(self, client):
        """Valid registration should return 201 with user data."""
        with patch("app.api.routes.auth.get_db") as mock_get_db, \
             patch("app.services.auth.AuthService.register") as mock_register:

            # Setup mock
            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db

            mock_user = MagicMock()
            mock_user.id = uuid4()
            mock_user.email = "newuser@example.com"
            mock_user.username = "newuser"
            mock_user.is_active = True
            mock_user.created_at = datetime.now(UTC)
            mock_register.return_value = mock_user

            response = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "newuser@example.com",
                    "username": "newuser",
                    "password": "SecurePass123!",
                },
            )

            assert response.status_code == 201
            data = response.json()
            assert data["email"] == "newuser@example.com"
            assert data["username"] == "newuser"
            assert "id" in data

    def test_register_missing_email(self, client):
        """Registration without email should return 422."""
        response = client.post(
            "/api/v1/auth/register",
            json={
                "username": "testuser",
                "password": "SecurePass123!",
            },
        )

        assert response.status_code == 422

    def test_register_invalid_email(self, client):
        """Registration with invalid email should return 422."""
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": "not-an-email",
                "username": "testuser",
                "password": "SecurePass123!",
            },
        )

        assert response.status_code == 422

    def test_register_short_password(self, client):
        """Registration with short password should return 422."""
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": "test@example.com",
                "username": "testuser",
                "password": "short",
            },
        )

        assert response.status_code == 422

    def test_register_short_username(self, client):
        """Registration with short username should return 422."""
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": "test@example.com",
                "username": "ab",
                "password": "SecurePass123!",
            },
        )

        assert response.status_code == 422

    def test_register_duplicate_email(self, client):
        """Registration with existing email should return 400."""
        with patch("app.api.routes.auth.get_db") as mock_get_db, \
             patch("app.services.auth.AuthService.register") as mock_register:

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_register.side_effect = ValueError("Email already registered")

            response = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "existing@example.com",
                    "username": "newuser",
                    "password": "SecurePass123!",
                },
            )

            assert response.status_code == 400
            assert "Email already registered" in response.json()["detail"]


class TestLoginEndpoint:
    """Tests for POST /api/v1/auth/login."""

    def test_login_success(self, client, mock_user):
        """Valid credentials should return access token."""
        with patch("app.api.routes.auth.get_db") as mock_get_db, \
             patch("app.services.auth.AuthService.authenticate") as mock_auth:

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_auth.return_value = mock_user

            response = client.post(
                "/api/v1/auth/login",
                json={
                    "email": "test@example.com",
                    "password": "TestPassword123!",
                },
            )

            assert response.status_code == 200
            data = response.json()
            assert "access_token" in data
            assert data["token_type"] == "bearer"
            assert "expires_in" in data

    def test_login_wrong_email(self, client):
        """Non-existent email should return 401."""
        with patch("app.api.routes.auth.get_db") as mock_get_db, \
             patch("app.services.auth.AuthService.authenticate") as mock_auth:

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_auth.return_value = None

            response = client.post(
                "/api/v1/auth/login",
                json={
                    "email": "nonexistent@example.com",
                    "password": "AnyPassword123!",
                },
            )

            assert response.status_code == 401
            assert "Invalid email or password" in response.json()["detail"]

    def test_login_wrong_password(self, client):
        """Wrong password should return 401."""
        with patch("app.api.routes.auth.get_db") as mock_get_db, \
             patch("app.services.auth.AuthService.authenticate") as mock_auth:

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_auth.return_value = None

            response = client.post(
                "/api/v1/auth/login",
                json={
                    "email": "test@example.com",
                    "password": "WrongPassword!",
                },
            )

            assert response.status_code == 401

    def test_login_missing_credentials(self, client):
        """Missing credentials should return 422."""
        response = client.post("/api/v1/auth/login", json={})

        assert response.status_code == 422


class TestMeEndpoint:
    """Tests for GET /api/v1/auth/me."""

    def test_me_with_valid_token(self, client, mock_user):
        """Valid token should return user info."""
        token = create_access_token(subject=str(mock_user.id))

        with patch("app.api.deps.get_db") as mock_get_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_get_user.return_value = mock_user

            response = client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["email"] == mock_user.email
            assert data["username"] == mock_user.username

    def test_me_without_token(self, client):
        """Request without token should return 401."""
        response = client.get("/api/v1/auth/me")

        assert response.status_code == 401
        assert "Not authenticated" in response.json()["detail"]

    def test_me_with_invalid_token(self, client):
        """Invalid token should return 401."""
        with patch("app.api.deps.get_db") as mock_get_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_get_user.return_value = None

            response = client.get(
                "/api/v1/auth/me",
                headers={"Authorization": "Bearer invalid-token"},
            )

            assert response.status_code == 401
            assert "Invalid or expired token" in response.json()["detail"]

    def test_me_with_expired_token(self, client):
        """Expired token should return 401."""
        from datetime import timedelta

        # Create an expired token
        expired_token = create_access_token(
            subject=str(uuid4()),
            expires_delta=timedelta(seconds=-1)
        )

        with patch("app.api.deps.get_db") as mock_get_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_get_user.return_value = None  # Token verification fails

            response = client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {expired_token}"},
            )

            assert response.status_code == 401


class TestProtectedQueryEndpoint:
    """Tests for authentication on the query endpoint."""

    def test_query_without_auth_returns_401(self, client):
        """Query endpoint without auth should return 401."""
        response = client.post(
            "/api/v1/query",
            json={"query": "Find all parks"},
        )

        assert response.status_code == 401

    def test_query_with_invalid_token_returns_401(self, client):
        """Query endpoint with invalid token should return 401."""
        with patch("app.api.deps.get_db") as mock_get_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user:

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_get_user.return_value = None

            response = client.post(
                "/api/v1/query",
                json={"query": "Find all parks"},
                headers={"Authorization": "Bearer invalid-token"},
            )

            assert response.status_code == 401

    def test_query_with_valid_token_processes(self, client, mock_user):
        """Query endpoint with valid token should process query."""
        token = create_access_token(subject=str(mock_user.id))

        with patch("app.api.deps.get_db") as mock_get_db, \
             patch("app.api.routes.query.get_db") as mock_query_db, \
             patch("app.services.auth.AuthService.get_current_user") as mock_get_user, \
             patch("app.services.orchestrator.QueryOrchestrator.execute") as mock_execute, \
             patch("app.services.query_history.QueryHistoryService.save_query") as mock_save:

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_query_db.return_value = mock_db
            mock_get_user.return_value = mock_user
            mock_save.return_value = AsyncMock()

            # Mock the orchestrator response
            from app.schemas.query import QueryResponse
            mock_execute.return_value = QueryResponse(
                success=True,
                query="Find all parks",
                generated_sql="SELECT * FROM geo_parks LIMIT 100",
                result_count=5,
                geojson={"type": "FeatureCollection", "features": []},
                explanation="Found 5 parks",
                suggestions=["Show larger parks"],
                execution_time_ms=100,
            )

            response = client.post(
                "/api/v1/query",
                json={"query": "Find all parks"},
                headers={"Authorization": f"Bearer {token}"},
            )

            # Should either succeed or fail with proper error, not 401
            assert response.status_code != 401


class TestAuthSecurityHeaders:
    """Tests for security headers on auth endpoints."""

    def test_login_has_security_headers(self, client):
        """Login response should include security headers."""
        with patch("app.api.routes.auth.get_db") as mock_get_db, \
             patch("app.services.auth.AuthService.authenticate") as mock_auth:

            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db
            mock_auth.return_value = None  # Failed login

            response = client.post(
                "/api/v1/auth/login",
                json={"email": "test@example.com", "password": "testpassword"},
            )

            # Should have security headers even on error responses
            assert "x-content-type-options" in response.headers
            assert "x-frame-options" in response.headers

    def test_register_has_security_headers(self, client):
        """Register response should include security headers."""
        response = client.post(
            "/api/v1/auth/register",
            json={"email": "test", "username": "t", "password": "t"},
        )

        assert "x-content-type-options" in response.headers
        assert "x-frame-options" in response.headers
