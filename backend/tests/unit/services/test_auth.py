"""
Unit tests for app/services/auth.py - Authentication service.
"""
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.schemas.user import UserCreate
from app.services.auth import AuthService, get_auth_service


@pytest.fixture
def auth_service():
    """Create an auth service instance."""
    return AuthService()


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    db = AsyncMock()
    db.execute = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.refresh = AsyncMock()
    return db


@pytest.fixture
def valid_user_data():
    """Create valid user registration data."""
    return UserCreate(
        email="test@example.com",
        username="testuser",
        password="SecurePass123!",
    )


class TestAuthServiceRegister:
    """Tests for user registration."""

    @pytest.mark.asyncio
    async def test_register_success(self, auth_service, mock_db, valid_user_data):
        """Successful registration should create a user."""
        # Mock: no existing user with email or username
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        user = await auth_service.register(mock_db, valid_user_data)

        assert mock_db.add.called
        assert mock_db.flush.called
        assert user.email == valid_user_data.email
        assert user.username == valid_user_data.username

    @pytest.mark.asyncio
    async def test_register_duplicate_email_raises(self, auth_service, mock_db, valid_user_data):
        """Registration with existing email should raise ValueError."""
        # Mock: email already exists
        mock_result = MagicMock()
        existing_user = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing_user
        mock_db.execute.return_value = mock_result

        with pytest.raises(ValueError, match="Email already registered"):
            await auth_service.register(mock_db, valid_user_data)

    @pytest.mark.asyncio
    async def test_register_duplicate_username_raises(self, auth_service, mock_db, valid_user_data):
        """Registration with existing username should raise ValueError."""
        # Mock: first check (email) passes, second check (username) fails
        call_count = [0]

        def mock_scalar():
            call_count[0] += 1
            if call_count[0] == 1:
                return None  # Email check passes
            return MagicMock()  # Username check fails

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.side_effect = mock_scalar
        mock_db.execute.return_value = mock_result

        with pytest.raises(ValueError, match="Username already taken"):
            await auth_service.register(mock_db, valid_user_data)

    @pytest.mark.asyncio
    async def test_register_hashes_password(self, auth_service, mock_db, valid_user_data):
        """Registration should hash the password, not store plain text."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        user = await auth_service.register(mock_db, valid_user_data)

        assert user.hashed_password != valid_user_data.password
        assert user.hashed_password.startswith("$2")  # bcrypt format


class TestAuthServiceAuthenticate:
    """Tests for user authentication."""

    @pytest.mark.asyncio
    async def test_authenticate_success(self, auth_service, mock_db):
        """Valid credentials should return user."""
        from app.core.security import get_password_hash

        password = "TestPassword123!"
        mock_user = MagicMock()
        mock_user.hashed_password = get_password_hash(password)
        mock_user.is_active = True
        mock_user.email = "test@example.com"

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_user
        mock_db.execute.return_value = mock_result

        user = await auth_service.authenticate(mock_db, "test@example.com", password)

        assert user == mock_user

    @pytest.mark.asyncio
    async def test_authenticate_wrong_email(self, auth_service, mock_db):
        """Non-existent email should return None."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        user = await auth_service.authenticate(mock_db, "nonexistent@example.com", "password")

        assert user is None

    @pytest.mark.asyncio
    async def test_authenticate_wrong_password(self, auth_service, mock_db):
        """Wrong password should return None."""
        from app.core.security import get_password_hash

        mock_user = MagicMock()
        mock_user.hashed_password = get_password_hash("RealPassword123!")
        mock_user.is_active = True
        mock_user.email = "test@example.com"

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_user
        mock_db.execute.return_value = mock_result

        user = await auth_service.authenticate(mock_db, "test@example.com", "WrongPassword!")

        assert user is None

    @pytest.mark.asyncio
    async def test_authenticate_inactive_user(self, auth_service, mock_db):
        """Inactive user should return None."""
        from app.core.security import get_password_hash

        password = "TestPassword123!"
        mock_user = MagicMock()
        mock_user.hashed_password = get_password_hash(password)
        mock_user.is_active = False
        mock_user.email = "test@example.com"

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_user
        mock_db.execute.return_value = mock_result

        user = await auth_service.authenticate(mock_db, "test@example.com", password)

        assert user is None


class TestAuthServiceTokens:
    """Tests for token creation."""

    def test_create_tokens_returns_token_object(self, auth_service):
        """create_tokens should return Token with access_token."""
        user_id = uuid4()

        token = auth_service.create_tokens(user_id)

        assert token.access_token is not None
        assert token.token_type == "bearer"
        assert token.expires_in > 0

    def test_create_tokens_token_is_valid(self, auth_service):
        """Created token should be verifiable."""
        from app.core.security import verify_token

        user_id = uuid4()

        token = auth_service.create_tokens(user_id)
        verified_id = verify_token(token.access_token, token_type="access")

        assert verified_id == str(user_id)


class TestAuthServiceGetCurrentUser:
    """Tests for getting current user from token."""

    @pytest.mark.asyncio
    async def test_get_current_user_valid_token(self, auth_service, mock_db):
        """Valid token should return the user."""
        from app.core.security import create_access_token

        user_id = uuid4()
        token = create_access_token(subject=str(user_id))

        mock_user = MagicMock()
        mock_user.id = user_id
        mock_user.is_active = True

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_user
        mock_db.execute.return_value = mock_result

        user = await auth_service.get_current_user(mock_db, token)

        assert user == mock_user

    @pytest.mark.asyncio
    async def test_get_current_user_invalid_token(self, auth_service, mock_db):
        """Invalid token should return None."""
        user = await auth_service.get_current_user(mock_db, "invalid-token")

        assert user is None

    @pytest.mark.asyncio
    async def test_get_current_user_inactive_user(self, auth_service, mock_db):
        """Token for inactive user should return None."""
        from app.core.security import create_access_token

        user_id = uuid4()
        token = create_access_token(subject=str(user_id))

        mock_user = MagicMock()
        mock_user.id = user_id
        mock_user.is_active = False

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_user
        mock_db.execute.return_value = mock_result

        user = await auth_service.get_current_user(mock_db, token)

        assert user is None

    @pytest.mark.asyncio
    async def test_get_current_user_deleted_user(self, auth_service, mock_db):
        """Token for deleted user should return None."""
        from app.core.security import create_access_token

        user_id = uuid4()
        token = create_access_token(subject=str(user_id))

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None  # User not found
        mock_db.execute.return_value = mock_result

        user = await auth_service.get_current_user(mock_db, token)

        assert user is None


class TestAuthServiceSingleton:
    """Tests for auth service singleton pattern."""

    def test_get_auth_service_returns_same_instance(self):
        """get_auth_service should return the same instance."""
        service1 = get_auth_service()
        service2 = get_auth_service()

        assert service1 is service2

    def test_get_auth_service_returns_auth_service_instance(self):
        """get_auth_service should return AuthService instance."""
        service = get_auth_service()

        assert isinstance(service, AuthService)
