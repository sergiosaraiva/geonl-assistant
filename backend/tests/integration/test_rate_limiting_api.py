"""
Integration tests for API key rate limiting.
"""
from datetime import UTC, datetime
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.api.deps import check_api_key_rate_limit
from app.models.api_key import APIKey
from app.models.user import User
from app.services.rate_limiter import get_rate_limiter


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
    return user


@pytest.fixture
def mock_api_key(mock_user):
    """Create a mock API key object."""
    key = MagicMock(spec=APIKey)
    key.id = uuid4()
    key.user_id = mock_user.id
    key.name = "Test API Key"
    key.key_prefix = "geonl_test123"
    key.key_hash = "mockhash123"
    key.scopes = ["query", "export", "layers:read"]
    key.rate_limit_per_minute = 3  # Low limit for testing
    key.is_active = True
    key.last_used_at = None
    key.expires_at = None
    key.created_at = datetime.now(UTC)
    return key


@pytest.fixture(autouse=True)
async def clear_rate_limiter():
    """Clear rate limiter before each test."""
    limiter = get_rate_limiter()
    await limiter.clear_all()
    yield
    await limiter.clear_all()


class TestRateLimitDependency:
    """Tests for check_api_key_rate_limit dependency function."""

    @pytest.mark.asyncio
    async def test_jwt_auth_bypasses_rate_limit(self, mock_user):
        """JWT-authenticated users should bypass API key rate limiting."""
        # JWT users don't have _api_key attribute
        result = await check_api_key_rate_limit(mock_user)
        assert result == mock_user

    @pytest.mark.asyncio
    async def test_api_key_requests_under_limit_allowed(self, mock_user, mock_api_key):
        """API key requests under limit should be allowed."""
        # Attach API key to user
        mock_user._api_key = mock_api_key

        # Make requests up to limit
        for i in range(3):
            result = await check_api_key_rate_limit(mock_user)
            assert result == mock_user, f"Request {i+1} should be allowed"

    @pytest.mark.asyncio
    async def test_api_key_request_over_limit_blocked(self, mock_user, mock_api_key):
        """API key request exceeding limit should raise HTTPException 429."""
        from fastapi import HTTPException

        mock_user._api_key = mock_api_key

        # Exhaust limit
        for _ in range(3):
            await check_api_key_rate_limit(mock_user)

        # Next request should be blocked
        with pytest.raises(HTTPException) as exc_info:
            await check_api_key_rate_limit(mock_user)

        assert exc_info.value.status_code == 429
        assert "Rate limit exceeded" in exc_info.value.detail
        assert "Retry-After" in exc_info.value.headers
        assert "X-RateLimit-Limit" in exc_info.value.headers
        assert "X-RateLimit-Remaining" in exc_info.value.headers
        assert "X-RateLimit-Reset" in exc_info.value.headers

    @pytest.mark.asyncio
    async def test_rate_limit_headers_correct(self, mock_user, mock_api_key):
        """Rate limit headers should have correct values."""
        from fastapi import HTTPException

        mock_user._api_key = mock_api_key

        # Exhaust limit
        for _ in range(3):
            await check_api_key_rate_limit(mock_user)

        # Get rate limited response
        with pytest.raises(HTTPException) as exc_info:
            await check_api_key_rate_limit(mock_user)

        assert exc_info.value.headers["X-RateLimit-Limit"] == "3"
        assert exc_info.value.headers["X-RateLimit-Remaining"] == "0"
        assert int(exc_info.value.headers["Retry-After"]) > 0

    @pytest.mark.asyncio
    async def test_different_api_keys_independent(self, mock_user):
        """Different API keys should have independent rate limits."""
        # Create two API keys with different prefixes
        key1 = MagicMock(spec=APIKey)
        key1.key_prefix = "geonl_key1"
        key1.rate_limit_per_minute = 2

        key2 = MagicMock(spec=APIKey)
        key2.key_prefix = "geonl_key2"
        key2.rate_limit_per_minute = 2

        user1 = MagicMock(spec=User)
        user1.id = uuid4()
        user1._api_key = key1

        user2 = MagicMock(spec=User)
        user2.id = uuid4()
        user2._api_key = key2

        # Exhaust key1 limit
        for _ in range(2):
            await check_api_key_rate_limit(user1)

        # key1 should be blocked
        from fastapi import HTTPException

        with pytest.raises(HTTPException):
            await check_api_key_rate_limit(user1)

        # key2 should still work
        result = await check_api_key_rate_limit(user2)
        assert result == user2

    @pytest.mark.asyncio
    async def test_custom_rate_limits_respected(self, mock_user):
        """API keys with custom rate limits should be respected."""
        # Create key with limit of 1
        key = MagicMock(spec=APIKey)
        key.key_prefix = "geonl_limited"
        key.rate_limit_per_minute = 1

        mock_user._api_key = key

        # First request should succeed
        await check_api_key_rate_limit(mock_user)

        # Second request should be blocked
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc_info:
            await check_api_key_rate_limit(mock_user)

        assert exc_info.value.status_code == 429

    @pytest.mark.asyncio
    async def test_rate_limit_logging(self, mock_user, mock_api_key, caplog):
        """Rate limiting should log appropriate messages."""
        import logging

        from fastapi import HTTPException

        caplog.set_level(logging.WARNING)

        mock_user._api_key = mock_api_key

        # Exhaust limit
        for _ in range(3):
            await check_api_key_rate_limit(mock_user)

        # Try to exceed limit
        with pytest.raises(HTTPException):
            await check_api_key_rate_limit(mock_user)

        # Check that warning was logged
        assert any("Rate limit exceeded" in record.message for record in caplog.records)
