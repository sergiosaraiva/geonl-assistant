"""
Pytest configuration and shared fixtures.
"""
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest


@pytest.fixture
def mock_db_session():
    """Create a mock database session for testing."""
    session = AsyncMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.close = AsyncMock()
    return session


@pytest.fixture
def sample_query_intent():
    """Sample QueryIntent for testing."""
    from app.schemas.query import QueryIntent
    return QueryIntent(
        action="select",
        target_layer="geo_parks",
        columns=["*"],
        filters=[],
        limit=100,
    )


@pytest.fixture
def mock_user():
    """Create a mock user for testing (JWT authenticated, no API key)."""
    user = MagicMock()
    user.id = uuid4()
    user.email = "test@example.com"
    user.username = "testuser"
    user.is_active = True
    user.is_superuser = False
    user.tier = "free"
    # No _api_key attribute means this is a JWT-authenticated user
    return user


@pytest.fixture
def mock_api_key_user():
    """Create a mock user with API key for testing."""
    user = MagicMock()
    user.id = uuid4()
    user.email = "test@example.com"
    user.username = "testuser"
    user.is_active = True
    user.is_superuser = False
    user.tier = "free"

    # Mock API key
    api_key = MagicMock()
    api_key.id = uuid4()
    api_key.key_prefix = "geonl_test123"
    api_key.rate_limit_per_minute = 60
    api_key.scopes = ["query", "export", "layers:read"]
    user._api_key = api_key

    return user


@pytest.fixture
def mock_rate_limiter():
    """Create a mock rate limiter that always allows requests."""
    from app.services.rate_limiter import RateLimitInfo

    limiter = AsyncMock()
    limiter.check_rate_limit = AsyncMock(return_value=RateLimitInfo(
        allowed=True,
        remaining=59,
        reset_at=datetime.now(UTC) + timedelta(minutes=1),
    ))
    return limiter


@pytest.fixture
def auth_headers():
    """Create auth headers with a valid JWT token."""
    from app.core.security import create_access_token

    token = create_access_token(subject=str(uuid4()))
    return {"Authorization": f"Bearer {token}"}
