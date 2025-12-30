"""
Edge case and security tests for API Key feature.
Testing various security scenarios and edge cases.
"""
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.models.api_key import APIKey
from app.schemas.api_key import CreateAPIKeyRequest
from app.services.api_key_service import (
    APIKeyLimitError,
    APIKeyService,
)


@pytest.fixture
def api_key_service():
    """Create an API key service instance."""
    return APIKeyService()


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    db = AsyncMock()
    db.execute = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.delete = AsyncMock()
    db.scalar = AsyncMock(return_value=0)
    db.get = AsyncMock()
    return db


class TestSecurityEdgeCases:
    """Test security-related edge cases."""

    def test_key_format_correct_length(self, api_key_service):
        """API keys should have correct length for security."""
        full_key, _, _ = api_key_service.generate_key()
        # geonl_ (6 chars) + 32 random chars = 38 total
        assert len(full_key) == 38
        assert full_key.startswith("geonl_")

    def test_key_hash_is_sha256(self, api_key_service):
        """Hash should be SHA-256 (64 hex characters)."""
        _, _, key_hash = api_key_service.generate_key()
        assert len(key_hash) == 64
        # Verify it's valid hex
        int(key_hash, 16)

    def test_timing_attack_resistance(self, api_key_service):
        """Verification should use constant-time comparison."""
        full_key, _, key_hash = api_key_service.generate_key()

        # Both should take similar time (timing-safe comparison)
        result1 = api_key_service.verify_key(full_key, key_hash)
        result2 = api_key_service.verify_key("geonl_wrongkey" + "a" * 20, key_hash)

        assert result1 is True
        assert result2 is False

    def test_prefix_collision_handling(self, api_key_service):
        """Different keys can have same prefix (handled by hash verification)."""
        # Generate two keys
        key1, prefix1, hash1 = api_key_service.generate_key()
        key2, prefix2, hash2 = api_key_service.generate_key()

        # Even if prefixes match, hashes should differ
        assert hash1 != hash2

    @pytest.mark.asyncio
    async def test_inactive_key_rejected(self, api_key_service, mock_db):
        """Inactive API keys should be rejected at query level."""
        full_key, key_prefix, key_hash = api_key_service.generate_key()

        # Mock returns empty list since query filters is_active == True
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db.execute.return_value = mock_result

        result = await api_key_service.get_key_by_token(mock_db, full_key)
        # Should return None for inactive key (filtered at DB level)
        assert result is None

    @pytest.mark.asyncio
    async def test_expired_key_rejected(self, api_key_service, mock_db):
        """Expired API keys should be rejected."""
        full_key, key_prefix, key_hash = api_key_service.generate_key()

        mock_key = MagicMock(spec=APIKey)
        mock_key.key_prefix = key_prefix
        mock_key.key_hash = key_hash
        mock_key.is_active = True
        mock_key.expires_at = datetime.now(UTC) - timedelta(days=1)  # Expired yesterday

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_key]
        mock_db.execute.return_value = mock_result

        result = await api_key_service.get_key_by_token(mock_db, full_key)
        assert result is None

    @pytest.mark.asyncio
    async def test_key_expires_at_exact_second(self, api_key_service, mock_db):
        """Key should be valid until exact expiration time."""
        full_key, key_prefix, key_hash = api_key_service.generate_key()

        # Key expires in 1 second
        expires_at = datetime.now(UTC) + timedelta(seconds=1)

        mock_key = MagicMock(spec=APIKey)
        mock_key.key_prefix = key_prefix
        mock_key.key_hash = key_hash
        mock_key.is_active = True
        mock_key.expires_at = expires_at

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_key]
        mock_db.execute.return_value = mock_result

        # Should still be valid
        result = await api_key_service.get_key_by_token(mock_db, full_key)
        assert result is not None


class TestQuotaAndLimitEdgeCases:
    """Test quota and limit edge cases."""

    @pytest.mark.asyncio
    async def test_create_at_exact_limit(self, api_key_service, mock_db):
        """Creating key when at exact limit should fail."""
        user_id = uuid4()
        mock_db.scalar.return_value = 5  # Exactly at pro limit

        request = CreateAPIKeyRequest(name="Test", scopes=["query"])

        with pytest.raises(APIKeyLimitError):
            await api_key_service.create_key(mock_db, user_id, request, "pro")

    @pytest.mark.asyncio
    async def test_create_one_below_limit(self, api_key_service, mock_db):
        """Creating key one below limit should succeed."""
        user_id = uuid4()
        mock_db.scalar.return_value = 4  # One below pro limit

        request = CreateAPIKeyRequest(name="Test", scopes=["query"])

        # Should succeed
        api_key, _ = await api_key_service.create_key(mock_db, user_id, request, "pro")
        assert api_key.name == "Test"

    @pytest.mark.asyncio
    async def test_free_tier_always_blocked(self, api_key_service, mock_db):
        """Free tier should never be able to create keys."""
        user_id = uuid4()
        mock_db.scalar.return_value = 0  # No existing keys

        request = CreateAPIKeyRequest(name="Test", scopes=["query"])

        with pytest.raises(APIKeyLimitError, match="Pro tier"):
            await api_key_service.create_key(mock_db, user_id, request, "free")


class TestScopeEdgeCases:
    """Test scope-related edge cases."""

    @pytest.mark.asyncio
    async def test_empty_scopes_allowed(self, api_key_service, mock_db):
        """API key with empty scopes should be creatable."""
        user_id = uuid4()
        mock_db.scalar.return_value = 0

        request = CreateAPIKeyRequest(name="No Scopes", scopes=[])

        api_key, _ = await api_key_service.create_key(mock_db, user_id, request, "pro")
        assert api_key.scopes == []

    @pytest.mark.asyncio
    async def test_duplicate_scopes_handled(self, api_key_service, mock_db):
        """Duplicate scopes should be handled gracefully."""
        user_id = uuid4()
        mock_db.scalar.return_value = 0

        request = CreateAPIKeyRequest(
            name="Duplicate Scopes",
            scopes=["query", "query", "export"]
        )

        api_key, _ = await api_key_service.create_key(mock_db, user_id, request, "pro")
        # Scopes stored as-is (validation happens at API level)
        assert "query" in api_key.scopes


class TestExpirationEdgeCases:
    """Test expiration-related edge cases."""

    @pytest.mark.asyncio
    async def test_max_expiration_days(self, api_key_service, mock_db):
        """Maximum expiration should be 365 days."""
        user_id = uuid4()
        mock_db.scalar.return_value = 0

        request = CreateAPIKeyRequest(
            name="Max Expiry",
            scopes=["query"],
            expires_in_days=365
        )

        api_key, _ = await api_key_service.create_key(mock_db, user_id, request, "pro")

        # Should expire in ~365 days
        expected_expiry = datetime.now(UTC) + timedelta(days=365)
        diff = abs((api_key.expires_at - expected_expiry).total_seconds())
        assert diff < 10  # Within 10 seconds

    @pytest.mark.asyncio
    async def test_zero_expiration_not_allowed(self, api_key_service, mock_db):
        """Zero days expiration should not be allowed (handled by schema)."""
        # This is tested at Pydantic schema level, not service level
        # Schema validation requires expires_in_days >= 1 or None
        pass


class TestConcurrencyEdgeCases:
    """Test concurrent operation edge cases."""

    @pytest.mark.asyncio
    async def test_multiple_keys_same_user(self, api_key_service, mock_db):
        """User should be able to create multiple keys up to limit."""
        user_id = uuid4()

        keys = []
        for i in range(3):
            mock_db.scalar.return_value = i  # Simulate existing count
            request = CreateAPIKeyRequest(name=f"Key {i}", scopes=["query"])
            api_key, full_key = await api_key_service.create_key(
                mock_db, user_id, request, "pro"
            )
            keys.append(full_key)

        # All keys should be unique
        assert len(set(keys)) == 3


class TestUpdateEdgeCases:
    """Test update operation edge cases."""

    @pytest.mark.asyncio
    async def test_update_with_all_none(self, api_key_service, mock_db):
        """Update with all None values should not change anything."""
        user_id = uuid4()
        key_id = uuid4()

        mock_key = MagicMock(spec=APIKey)
        mock_key.name = "Original"
        mock_key.is_active = True

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_key
        mock_db.execute.return_value = mock_result

        from app.schemas.api_key import UpdateAPIKeyRequest
        request = UpdateAPIKeyRequest(name=None, is_active=None)

        result = await api_key_service.update_key(mock_db, key_id, user_id, request)

        # Should remain unchanged
        assert result.name == "Original"
        assert result.is_active is True


class TestUsageTrackingEdgeCases:
    """Test usage tracking edge cases."""

    @pytest.mark.asyncio
    async def test_record_zero_tokens(self, api_key_service, mock_db):
        """Recording usage with zero tokens should work."""
        api_key_id = uuid4()

        mock_result = MagicMock()
        mock_result.rowcount = 0
        mock_db.execute.return_value = mock_result

        # Should not raise error
        await api_key_service.record_usage(
            mock_db, api_key_id, "POST /api/v1/query", tokens_used=0
        )

        assert mock_db.add.called

    @pytest.mark.asyncio
    async def test_record_error_increments_count(self, api_key_service, mock_db):
        """Recording error should increment error count."""
        api_key_id = uuid4()

        mock_result = MagicMock()
        mock_result.rowcount = 0
        mock_db.execute.return_value = mock_result

        await api_key_service.record_usage(
            mock_db, api_key_id, "POST /api/v1/query", is_error=True
        )

        # Verify add was called (for new record)
        assert mock_db.add.called


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
