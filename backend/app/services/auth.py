"""
Authentication service.

Handles user registration, login, and token management.
"""
import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    create_access_token,
    get_password_hash,
    verify_password,
    verify_token,
)
from app.models.user import User
from app.schemas.user import Token, UserCreate

logger = logging.getLogger(__name__)


class AuthService:
    """Service for authentication operations."""

    async def register(
        self,
        db: AsyncSession,
        user_data: UserCreate,
    ) -> User:
        """
        Register a new user.

        Args:
            db: Database session
            user_data: User registration data

        Returns:
            Created user

        Raises:
            ValueError: If email or username already exists
        """
        # Check if email already exists
        result = await db.execute(
            select(User).where(User.email == user_data.email)
        )
        if result.scalar_one_or_none():
            raise ValueError("Email already registered")

        # Check if username already exists
        result = await db.execute(
            select(User).where(User.username == user_data.username)
        )
        if result.scalar_one_or_none():
            raise ValueError("Username already taken")

        # Create user
        hashed_password = get_password_hash(user_data.password)
        user = User(
            email=user_data.email,
            username=user_data.username,
            hashed_password=hashed_password,
        )

        db.add(user)
        await db.flush()
        await db.refresh(user)

        logger.info(f"User registered: {user.email}")
        return user

    async def authenticate(
        self,
        db: AsyncSession,
        email: str,
        password: str,
    ) -> User | None:
        """
        Authenticate a user by email and password.

        Args:
            db: Database session
            email: User email
            password: Plain text password

        Returns:
            User if authentication successful, None otherwise
        """
        result = await db.execute(
            select(User).where(User.email == email)
        )
        user = result.scalar_one_or_none()

        if not user:
            logger.warning(f"Login attempt for non-existent email: {email}")
            return None

        if not verify_password(password, user.hashed_password):
            logger.warning(f"Invalid password for user: {email}")
            return None

        if not user.is_active:
            logger.warning(f"Login attempt for inactive user: {email}")
            return None

        logger.info(f"User authenticated: {email}")
        return user

    def create_tokens(self, user_id: UUID) -> Token:
        """
        Create access and refresh tokens for a user.

        Args:
            user_id: User ID

        Returns:
            Token object with access token
        """
        access_token = create_access_token(subject=str(user_id))

        return Token(
            access_token=access_token,
            token_type="bearer",
            expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    async def get_user_by_id(
        self,
        db: AsyncSession,
        user_id: UUID,
    ) -> User | None:
        """
        Get a user by ID.

        Args:
            db: Database session
            user_id: User ID

        Returns:
            User if found, None otherwise
        """
        result = await db.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_current_user(
        self,
        db: AsyncSession,
        token: str,
    ) -> User | None:
        """
        Get the current user from a JWT token.

        Args:
            db: Database session
            token: JWT access token

        Returns:
            User if token is valid and user exists, None otherwise
        """
        user_id = verify_token(token, token_type="access")
        if not user_id:
            return None

        try:
            user = await self.get_user_by_id(db, UUID(user_id))
            if user and user.is_active:
                return user
        except ValueError:
            logger.warning(f"Invalid user_id in token: {user_id}")

        return None


# Singleton instance
_auth_service: AuthService | None = None


def get_auth_service() -> AuthService:
    """Get or create the auth service singleton."""
    global _auth_service
    if _auth_service is None:
        _auth_service = AuthService()
    return _auth_service
