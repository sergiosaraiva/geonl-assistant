"""
Rate limiter for API key-based requests.

Implements a sliding window rate limiter in memory for per-API-key rate limiting.
"""
import asyncio
import logging
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import TypedDict

logger = logging.getLogger(__name__)

# Maximum age for unused keys before cleanup (1 hour)
MAX_KEY_AGE = timedelta(hours=1)

# Cleanup interval - run cleanup every N requests
CLEANUP_INTERVAL = 100


class RateLimitInfo(TypedDict):
    """Rate limit information for a key."""

    allowed: bool
    remaining: int
    reset_at: datetime


class APIKeyRateLimiter:
    """
    In-memory rate limiter for API keys using sliding window algorithm.

    Async-safe implementation that tracks requests per API key per minute.
    Includes periodic cleanup of stale keys to prevent memory leaks.
    """

    def __init__(self):
        """Initialize rate limiter with empty tracking dictionaries."""
        self._requests: dict[str, list[datetime]] = defaultdict(list)
        self._lock = asyncio.Lock()
        self._request_count = 0  # Counter for triggering cleanup

    async def check_rate_limit(self, key_prefix: str, limit: int) -> RateLimitInfo:
        """
        Check if request is allowed under rate limit and record it if so.

        Args:
            key_prefix: API key prefix to track (e.g., "geonl_abc12345")
            limit: Maximum requests allowed per minute

        Returns:
            RateLimitInfo with allowed status, remaining requests, and reset time
        """
        now = datetime.now(UTC)
        window_start = now - timedelta(minutes=1)

        async with self._lock:
            # Periodic cleanup of stale keys
            self._request_count += 1
            if self._request_count >= CLEANUP_INTERVAL:
                self._cleanup_stale_keys(now)
                self._request_count = 0

            # Clean old requests outside the window for this key
            self._requests[key_prefix] = [
                t for t in self._requests[key_prefix] if t > window_start
            ]

            current_count = len(self._requests[key_prefix])

            # Check limit
            if current_count >= limit:
                # Find when oldest request expires to determine reset time
                oldest = min(self._requests[key_prefix]) if self._requests[key_prefix] else now
                reset_at = oldest + timedelta(minutes=1)

                logger.warning(
                    f"Rate limit exceeded for key {key_prefix}: "
                    f"{current_count}/{limit} requests in window"
                )

                return RateLimitInfo(
                    allowed=False,
                    remaining=0,
                    reset_at=reset_at,
                )

            # Record request
            self._requests[key_prefix].append(now)

            remaining = max(0, limit - current_count - 1)
            reset_at = now + timedelta(minutes=1)

            logger.debug(
                f"Rate limit check passed for key {key_prefix}: "
                f"{current_count + 1}/{limit} requests, {remaining} remaining"
            )

            return RateLimitInfo(
                allowed=True,
                remaining=remaining,
                reset_at=reset_at,
            )

    def _cleanup_stale_keys(self, now: datetime) -> None:
        """
        Remove keys that haven't been used recently to prevent memory leaks.

        Called periodically during check_rate_limit. Must be called with lock held.

        Args:
            now: Current timestamp
        """
        cutoff = now - MAX_KEY_AGE
        stale_keys = []

        for key_prefix, timestamps in self._requests.items():
            # Key is stale if it has no recent requests
            if not timestamps or max(timestamps) < cutoff:
                stale_keys.append(key_prefix)

        for key in stale_keys:
            del self._requests[key]

        if stale_keys:
            logger.info(f"Cleaned up {len(stale_keys)} stale rate limit keys")

    async def get_remaining(self, key_prefix: str, limit: int) -> int:
        """
        Get remaining requests in current window without recording a request.

        Args:
            key_prefix: API key prefix to check
            limit: Maximum requests allowed per minute

        Returns:
            Number of remaining requests in current window
        """
        now = datetime.now(UTC)
        window_start = now - timedelta(minutes=1)

        async with self._lock:
            current_count = len(
                [t for t in self._requests[key_prefix] if t > window_start]
            )
            return max(0, limit - current_count)

    async def clear_key(self, key_prefix: str) -> None:
        """
        Clear rate limit tracking for a specific key.

        Useful for testing or manual rate limit resets.

        Args:
            key_prefix: API key prefix to clear
        """
        async with self._lock:
            if key_prefix in self._requests:
                del self._requests[key_prefix]
                logger.info(f"Cleared rate limit tracking for key {key_prefix}")

    async def clear_all(self) -> None:
        """
        Clear all rate limit tracking.

        Useful for testing or system maintenance.
        """
        async with self._lock:
            self._requests.clear()
            logger.info("Cleared all rate limit tracking")


# Global singleton instance
_rate_limiter: APIKeyRateLimiter | None = None


def get_rate_limiter() -> APIKeyRateLimiter:
    """
    Get the global rate limiter instance.

    Returns:
        Singleton APIKeyRateLimiter instance
    """
    global _rate_limiter
    if _rate_limiter is None:
        _rate_limiter = APIKeyRateLimiter()
    return _rate_limiter
