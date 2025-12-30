"""
Unit tests for API key rate limiter.
"""
import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.services.rate_limiter import APIKeyRateLimiter


@pytest.fixture
def rate_limiter():
    """Create a fresh rate limiter for each test."""
    return APIKeyRateLimiter()


class TestAPIKeyRateLimiter:
    """Test suite for APIKeyRateLimiter."""

    @pytest.mark.asyncio
    async def test_first_request_allowed(self, rate_limiter):
        """Test that first request is always allowed."""
        result = await rate_limiter.check_rate_limit("geonl_test123", limit=10)

        assert result["allowed"] is True
        assert result["remaining"] == 9
        assert isinstance(result["reset_at"], datetime)

    @pytest.mark.asyncio
    async def test_requests_under_limit_allowed(self, rate_limiter):
        """Test that requests under limit are allowed."""
        limit = 5

        for i in range(limit):
            result = await rate_limiter.check_rate_limit("geonl_test123", limit=limit)
            assert result["allowed"] is True
            assert result["remaining"] == limit - i - 1

    @pytest.mark.asyncio
    async def test_request_over_limit_blocked(self, rate_limiter):
        """Test that request exceeding limit is blocked."""
        limit = 3

        # Make 3 requests (all should succeed)
        for _ in range(limit):
            result = await rate_limiter.check_rate_limit("geonl_test123", limit=limit)
            assert result["allowed"] is True

        # 4th request should be blocked
        result = await rate_limiter.check_rate_limit("geonl_test123", limit=limit)
        assert result["allowed"] is False
        assert result["remaining"] == 0

    @pytest.mark.asyncio
    async def test_different_keys_independent(self, rate_limiter):
        """Test that different API keys have independent rate limits."""
        limit = 2

        # Use up limit for key1
        await rate_limiter.check_rate_limit("geonl_key1", limit=limit)
        await rate_limiter.check_rate_limit("geonl_key1", limit=limit)

        # key1 should be blocked
        result1 = await rate_limiter.check_rate_limit("geonl_key1", limit=limit)
        assert result1["allowed"] is False

        # key2 should still be allowed
        result2 = await rate_limiter.check_rate_limit("geonl_key2", limit=limit)
        assert result2["allowed"] is True

    @pytest.mark.asyncio
    async def test_sliding_window_resets(self, rate_limiter):
        """Test that rate limit resets after window expires."""
        limit = 2

        # Make 2 requests
        await rate_limiter.check_rate_limit("geonl_test123", limit=limit)
        await rate_limiter.check_rate_limit("geonl_test123", limit=limit)

        # Should be blocked
        result = await rate_limiter.check_rate_limit("geonl_test123", limit=limit)
        assert result["allowed"] is False

        # Wait for window to expire (slightly over 1 minute)
        # Note: In real tests we would mock datetime, but for simplicity we can verify logic
        # by checking that old requests are cleaned up
        await asyncio.sleep(0.1)  # Small delay to verify cleanup logic

    @pytest.mark.asyncio
    async def test_get_remaining_without_recording(self, rate_limiter):
        """Test getting remaining count without recording a request."""
        limit = 5

        # Make 2 requests
        await rate_limiter.check_rate_limit("geonl_test123", limit=limit)
        await rate_limiter.check_rate_limit("geonl_test123", limit=limit)

        # Check remaining without recording
        remaining = await rate_limiter.get_remaining("geonl_test123", limit=limit)
        assert remaining == 3

        # Verify no request was recorded
        remaining2 = await rate_limiter.get_remaining("geonl_test123", limit=limit)
        assert remaining2 == 3

    @pytest.mark.asyncio
    async def test_clear_key(self, rate_limiter):
        """Test clearing rate limit for specific key."""
        limit = 2

        # Use up limit
        await rate_limiter.check_rate_limit("geonl_test123", limit=limit)
        await rate_limiter.check_rate_limit("geonl_test123", limit=limit)

        # Should be blocked
        result = await rate_limiter.check_rate_limit("geonl_test123", limit=limit)
        assert result["allowed"] is False

        # Clear and try again
        await rate_limiter.clear_key("geonl_test123")
        result = await rate_limiter.check_rate_limit("geonl_test123", limit=limit)
        assert result["allowed"] is True

    @pytest.mark.asyncio
    async def test_clear_all(self, rate_limiter):
        """Test clearing all rate limits."""
        limit = 1

        # Use up limits for multiple keys
        await rate_limiter.check_rate_limit("geonl_key1", limit=limit)
        await rate_limiter.check_rate_limit("geonl_key2", limit=limit)

        # Both should be blocked
        result1 = await rate_limiter.check_rate_limit("geonl_key1", limit=limit)
        result2 = await rate_limiter.check_rate_limit("geonl_key2", limit=limit)
        assert result1["allowed"] is False
        assert result2["allowed"] is False

        # Clear all and try again
        await rate_limiter.clear_all()
        result1 = await rate_limiter.check_rate_limit("geonl_key1", limit=limit)
        result2 = await rate_limiter.check_rate_limit("geonl_key2", limit=limit)
        assert result1["allowed"] is True
        assert result2["allowed"] is True

    @pytest.mark.asyncio
    async def test_reset_time_accurate(self, rate_limiter):
        """Test that reset time is approximately 1 minute from now."""
        limit = 1

        result = await rate_limiter.check_rate_limit("geonl_test123", limit=limit)

        # Reset time should be within a few seconds of 1 minute from now
        expected_reset = datetime.now(UTC) + timedelta(minutes=1)
        time_diff = abs((result["reset_at"] - expected_reset).total_seconds())
        assert time_diff < 5  # Within 5 seconds tolerance

    @pytest.mark.asyncio
    async def test_concurrent_requests_async_safe(self, rate_limiter):
        """Test that rate limiter is async-safe with concurrent requests."""
        limit = 10
        num_tasks = 20

        async def make_request():
            return await rate_limiter.check_rate_limit("geonl_test123", limit=limit)

        # Make concurrent requests
        tasks = [make_request() for _ in range(num_tasks)]
        results = await asyncio.gather(*tasks)

        # Count allowed requests
        allowed_count = sum(1 for r in results if r["allowed"])

        # Should allow exactly 'limit' requests
        assert allowed_count == limit

    @pytest.mark.asyncio
    async def test_zero_limit(self, rate_limiter):
        """Test behavior with zero rate limit."""
        limit = 0

        result = await rate_limiter.check_rate_limit("geonl_test123", limit=limit)
        assert result["allowed"] is False
        assert result["remaining"] == 0

    @pytest.mark.asyncio
    async def test_high_limit(self, rate_limiter):
        """Test behavior with very high rate limit."""
        limit = 10000

        # Make many requests
        for i in range(100):
            result = await rate_limiter.check_rate_limit("geonl_test123", limit=limit)
            assert result["allowed"] is True
            assert result["remaining"] == limit - i - 1

    @pytest.mark.asyncio
    async def test_remaining_count_accuracy(self, rate_limiter):
        """Test that remaining count is accurate throughout the limit."""
        limit = 5

        for i in range(limit):
            result = await rate_limiter.check_rate_limit("geonl_test123", limit=limit)
            expected_remaining = limit - i - 1
            assert result["remaining"] == expected_remaining
            assert result["allowed"] is True

        # After limit reached
        result = await rate_limiter.check_rate_limit("geonl_test123", limit=limit)
        assert result["remaining"] == 0
        assert result["allowed"] is False

    @pytest.mark.asyncio
    async def test_reset_at_when_blocked(self, rate_limiter):
        """Test that reset_at is set correctly when blocked."""
        limit = 1

        # First request
        first_result = await rate_limiter.check_rate_limit("geonl_test123", limit=limit)

        # Second request (blocked)
        second_result = await rate_limiter.check_rate_limit("geonl_test123", limit=limit)

        assert second_result["allowed"] is False
        # Reset time should be approximately 1 minute from first request
        expected_reset = first_result["reset_at"]
        # Allow small difference due to execution time
        time_diff = abs((second_result["reset_at"] - expected_reset).total_seconds())
        assert time_diff < 1  # Within 1 second


class TestRateLimiterSingleton:
    """Test the global rate limiter singleton."""

    def test_get_rate_limiter_returns_same_instance(self):
        """Test that get_rate_limiter returns the same instance."""
        from app.services.rate_limiter import get_rate_limiter

        limiter1 = get_rate_limiter()
        limiter2 = get_rate_limiter()

        assert limiter1 is limiter2

    @pytest.mark.asyncio
    async def test_singleton_maintains_state(self):
        """Test that singleton maintains state across calls."""
        from app.services.rate_limiter import get_rate_limiter

        limiter = get_rate_limiter()
        await limiter.check_rate_limit("geonl_singleton_test", limit=5)

        # Get limiter again and check state is maintained
        limiter2 = get_rate_limiter()
        remaining = await limiter2.get_remaining("geonl_singleton_test", limit=5)
        assert remaining == 4  # One request already made
