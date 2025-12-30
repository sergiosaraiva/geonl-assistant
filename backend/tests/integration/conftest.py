"""
Shared fixtures for integration tests.

Provides fixtures for:
- Async HTTP client with database user creation
- WebSocket test client
- Authentication headers and tokens
- Test users (created in database)
"""
import asyncio
import pytest
from datetime import UTC, datetime
from uuid import uuid4
from typing import AsyncGenerator
import random
import string

import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from app.core.security import create_access_token, get_password_hash
from app.models.user import User


# Configure event loop for the entire test session
@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for the test session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function", autouse=True)
async def reset_db_engine():
    """Reset database engine connections before each test.

    This ensures that asyncpg connections are created in the correct event loop.
    """
    from app.core.database import engine
    # Dispose all existing connections to ensure they're recreated in the current event loop
    await engine.dispose()
    yield
    # Clean up connections after test
    await engine.dispose()


def _generate_random_suffix() -> str:
    """Generate a random suffix for unique test data."""
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=8))


# =============================================================================
# Database Session Fixture
# =============================================================================


@pytest_asyncio.fixture
async def db_session():
    """Create async database session for integration tests."""
    from app.core.database import get_db

    async for session in get_db():
        yield session


# =============================================================================
# Test User Creation Fixtures (using sync psycopg2 to avoid event loop issues)
# =============================================================================

import psycopg2
import os
from urllib.parse import urlparse


def _get_sync_connection():
    """Get a synchronous database connection."""
    url = os.getenv('DATABASE_URL', 'postgresql://postgres:postgres@localhost:5432/geonl')
    if url.startswith('postgresql+asyncpg://'):
        url = url.replace('postgresql+asyncpg://', 'postgresql://')

    result = urlparse(url)
    return psycopg2.connect(
        host=result.hostname or 'localhost',
        port=result.port or 5432,
        dbname=result.path[1:] if result.path else 'geonl',
        user=result.username or 'postgres',
        password=result.password or 'postgres'
    )


def _create_user_sync(suffix: str) -> User:
    """Create a user synchronously in the database."""
    user_id = uuid4()
    email = f"test_{suffix}@example.com"
    username = f"testuser_{suffix}"
    hashed_pw = get_password_hash("TestPassword123!")
    now = datetime.now(UTC)

    conn = _get_sync_connection()
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO users (id, email, username, hashed_password, is_active, is_superuser, tier, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, (str(user_id), email, username, hashed_pw, True, False, 'free', now, now))
    conn.close()

    # Return a User-like object
    user = User(
        id=user_id,
        email=email,
        username=username,
        hashed_password=hashed_pw,
        is_active=True,
        is_superuser=False,
        tier="free",
        created_at=now,
        updated_at=now,
    )
    return user


def _delete_user_sync(user_id: str):
    """Delete a user and related data synchronously."""
    try:
        conn = _get_sync_connection()
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("DELETE FROM workspace_members WHERE user_id = %s", (user_id,))
        cur.execute("DELETE FROM workspaces WHERE owner_id = %s", (user_id,))
        cur.execute("DELETE FROM shared_content WHERE created_by = %s", (user_id,))
        cur.execute("DELETE FROM published_maps WHERE created_by = %s", (user_id,))
        cur.execute("DELETE FROM comments WHERE user_id = %s", (user_id,))
        cur.execute("DELETE FROM users WHERE id = %s", (user_id,))
        conn.close()
    except Exception:
        pass


@pytest.fixture
def test_user() -> User:
    """Create a real test user in the database."""
    suffix = _generate_random_suffix()
    user = _create_user_sync(suffix)

    yield user

    _delete_user_sync(str(user.id))


@pytest.fixture
def test_user2() -> User:
    """Create a second test user in the database."""
    suffix = _generate_random_suffix() + "_2"
    user = _create_user_sync(suffix)

    yield user

    _delete_user_sync(str(user.id))


@pytest.fixture
def test_user3() -> User:
    """Create a third test user in the database."""
    suffix = _generate_random_suffix() + "_3"
    user = _create_user_sync(suffix)

    yield user

    _delete_user_sync(str(user.id))


# =============================================================================
# HTTP Client Fixtures
# =============================================================================


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """Create async HTTP client for testing."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def app_client() -> TestClient:
    """Create sync test client for WebSocket testing."""
    return TestClient(app)


# =============================================================================
# User ID Fixtures (from database users)
# =============================================================================


@pytest.fixture
def test_user_id(test_user: User) -> str:
    """Primary test user ID."""
    return str(test_user.id)


@pytest.fixture
def test_user2_id(test_user2: User) -> str:
    """Secondary test user ID."""
    return str(test_user2.id)


@pytest.fixture
def test_user3_id(test_user3: User) -> str:
    """Tertiary test user ID."""
    return str(test_user3.id)


# =============================================================================
# User Email Fixtures
# =============================================================================


@pytest.fixture
def test_user_email(test_user: User) -> str:
    """Primary test user email."""
    return test_user.email


@pytest.fixture
def test_user2_email(test_user2: User) -> str:
    """Secondary test user email."""
    return test_user2.email


@pytest.fixture
def test_user3_email(test_user3: User) -> str:
    """Tertiary test user email."""
    return test_user3.email


# =============================================================================
# Authentication Token Fixtures
# =============================================================================


@pytest.fixture
def auth_token(test_user: User) -> str:
    """JWT token for primary test user."""
    return create_access_token(subject=str(test_user.id))


@pytest.fixture
def auth_token_user2(test_user2: User) -> str:
    """JWT token for secondary test user."""
    return create_access_token(subject=str(test_user2.id))


@pytest.fixture
def auth_token_user3(test_user3: User) -> str:
    """JWT token for tertiary test user."""
    return create_access_token(subject=str(test_user3.id))


# =============================================================================
# Authentication Headers Fixtures
# =============================================================================


@pytest.fixture
def auth_headers(auth_token: str) -> dict:
    """Auth headers for primary test user."""
    return {"Authorization": f"Bearer {auth_token}"}


@pytest.fixture
def auth_headers_user2(auth_token_user2: str) -> dict:
    """Auth headers for secondary test user."""
    return {"Authorization": f"Bearer {auth_token_user2}"}


@pytest.fixture
def auth_headers_user3(auth_token_user3: str) -> dict:
    """Auth headers for tertiary test user."""
    return {"Authorization": f"Bearer {auth_token_user3}"}


# =============================================================================
# WebSocket Manager Fixture
# =============================================================================


@pytest.fixture
def websocket_manager():
    """Get a fresh WebSocket manager for tests."""
    from app.services.collaboration.websocket_manager import CollaborationWebSocketManager
    return CollaborationWebSocketManager()
