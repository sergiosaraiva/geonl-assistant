"""
API dependencies for dependency injection.
"""
import logging
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.user import User
from app.services.api_key_service import get_api_key_service
from app.services.auth import get_auth_service
from app.services.rate_limiter import get_rate_limiter

logger = logging.getLogger(__name__)

# Security schemes
security = HTTPBearer(auto_error=False)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Dependency to get the current authenticated user.

    Raises HTTPException 401 if not authenticated.
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    auth_service = get_auth_service()
    user = await auth_service.get_current_user(db, credentials.credentials)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


async def get_current_user_optional(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    db: AsyncSession = Depends(get_db),
) -> User | None:
    """
    Dependency to get the current user if authenticated, None otherwise.

    Does not raise exceptions - useful for optional auth.
    """
    if not credentials:
        return None

    auth_service = get_auth_service()
    return await auth_service.get_current_user(db, credentials.credentials)


async def get_current_active_superuser(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """
    Dependency to get the current superuser.

    Raises HTTPException 403 if user is not a superuser.
    """
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Superuser access required",
        )
    return current_user


# Type aliases for cleaner endpoint signatures
CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_current_user_optional)]
SuperUser = Annotated[User, Depends(get_current_active_superuser)]


async def get_api_key_user(
    api_key: Annotated[str | None, Depends(api_key_header)],
    db: AsyncSession = Depends(get_db),
) -> User | None:
    """
    Authenticate via API key.
    Returns the user associated with the key, or None if no key provided.
    """
    if not api_key:
        return None

    service = get_api_key_service()
    key = await service.get_key_by_token(db, api_key)

    if not key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )

    # Get the user
    user = await db.get(User, key.user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive",
        )

    # Attach API key info to user for scope checking
    user._api_key = key  # type: ignore

    return user


async def get_current_user_or_api_key(
    jwt_user: Annotated[User | None, Depends(get_current_user_optional)],
    api_key_user: Annotated[User | None, Depends(get_api_key_user)],
) -> User:
    """
    Authenticate via JWT token OR API key.
    Prefers JWT if both are provided.
    """
    user = jwt_user or api_key_user

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer, ApiKey"},
        )

    return user


# Type alias for dependency injection with API key support
CurrentUserOrAPIKey = Annotated[User, Depends(get_current_user_or_api_key)]


async def check_api_key_rate_limit(
    current_user: User = Depends(get_current_user_or_api_key),
) -> User:
    """
    Check rate limit for API key authenticated requests.

    For JWT-authenticated requests, no rate limiting is applied (uses slowapi IP-based limiting).
    For API key-authenticated requests, enforces per-key rate limiting.

    Raises:
        HTTPException 429: If rate limit is exceeded for the API key

    Returns:
        The current user
    """
    # Only apply rate limiting to API key authenticated requests
    if hasattr(current_user, "_api_key"):
        api_key = current_user._api_key  # type: ignore
        limiter = get_rate_limiter()

        # Rate limiter is now async
        rate_info = await limiter.check_rate_limit(
            api_key.key_prefix, api_key.rate_limit_per_minute
        )

        if not rate_info["allowed"]:
            # Rate limiter uses UTC-aware datetimes
            reset_seconds = int((rate_info["reset_at"] - datetime.now(UTC)).total_seconds())
            logger.warning(
                f"Rate limit exceeded for API key {api_key.key_prefix} "
                f"(user {current_user.id}). Reset in {reset_seconds}s"
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded. Try again in {reset_seconds} seconds.",
                headers={
                    "Retry-After": str(max(1, reset_seconds)),
                    "X-RateLimit-Limit": str(api_key.rate_limit_per_minute),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": rate_info["reset_at"].isoformat(),
                },
            )

        logger.debug(
            f"Rate limit check passed for API key {api_key.key_prefix}: "
            f"{rate_info['remaining']} requests remaining"
        )

    return current_user


# Type alias for rate-limited API key access
RateLimitedUser = Annotated[User, Depends(check_api_key_rate_limit)]


def require_scope(scope: str):
    """
    Create a dependency that requires a specific API scope.

    JWT-authenticated users bypass scope checks (they have full access).
    API key-authenticated users must have the required scope.

    Args:
        scope: The required scope (e.g., "query", "export", "layers:read")

    Returns:
        A FastAPI dependency that validates the scope

    Raises:
        HTTPException 403 if API key doesn't have the required scope
    """

    async def scope_checker(user: CurrentUserOrAPIKey) -> User:
        """Check if user has required scope."""
        # JWT users have full access - no scope checks
        if not hasattr(user, "_api_key"):
            return user

        # API key users must have the required scope
        api_key = user._api_key  # type: ignore
        if scope not in api_key.scopes:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Scope required: {scope}",
                headers={"WWW-Authenticate": f'ApiKey scope="{scope}"'},
            )

        return user

    return scope_checker


async def track_api_key_usage(
    db: AsyncSession,
    user: User,
    endpoint: str,
    is_error: bool = False,
) -> None:
    """
    Track API key usage if the request was authenticated via API key.

    This should be called after request completion to record usage for
    analytics and billing purposes.

    Args:
        db: Database session
        user: Authenticated user (may have _api_key attribute)
        endpoint: The endpoint path (e.g., "POST /api/v1/query")
        is_error: Whether the request resulted in an error (status >= 400)
    """
    # Check if request used API key authentication
    if not hasattr(user, "_api_key"):
        return

    api_key = user._api_key
    api_key_service = get_api_key_service()

    try:
        await api_key_service.record_usage(
            db=db,
            api_key_id=api_key.id,
            endpoint=endpoint,
            tokens_used=0,  # TODO: Track actual token usage from LLM calls
            is_error=is_error,
        )
        await db.commit()
    except Exception as e:
        logger.warning(f"Failed to record API key usage: {e}")
        # Don't fail the request if usage tracking fails
        await db.rollback()
