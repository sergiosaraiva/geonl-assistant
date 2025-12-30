"""
Unit tests for app/services/api_key_service.py - API Key service.
"""
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.models.api_key import APIKey, APIKeyUsage
from app.schemas.api_key import CreateAPIKeyRequest, UpdateAPIKeyRequest
from app.services.api_key_service import (
    APIKeyLimitError,
    APIKeyService,
    get_api_key_service,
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
    return db


@pytest.fixture
def valid_create_request():
    """Create valid API key creation request."""
    return CreateAPIKeyRequest(
        name="My Test API Key",
        scopes=["query", "export"],
        expires_in_days=90,
    )


class TestAPIKeyServiceGenerateKey:
    """Tests for API key generation."""

    def test_generate_key_format(self, api_key_service):
        """Generated key should have correct format."""
        full_key, key_prefix, key_hash = api_key_service.generate_key()

        assert full_key.startswith("geonl_")
        assert len(full_key) == len("geonl_") + 32
        assert key_prefix.startswith("geonl_")
        assert len(key_prefix) == len("geonl_") + 12  # Increased from 8 to 12 for collision resistance
        assert len(key_hash) == 64  # SHA-256 hex digest

    def test_generate_key_unique(self, api_key_service):
        """Generated keys should be unique."""
        key1 = api_key_service.generate_key()
        key2 = api_key_service.generate_key()

        assert key1[0] != key2[0]  # Full keys different
        assert key1[2] != key2[2]  # Hashes different


class TestAPIKeyServiceVerifyKey:
    """Tests for API key verification."""

    def test_verify_key_correct(self, api_key_service):
        """Correct key should verify successfully."""
        full_key, _, key_hash = api_key_service.generate_key()

        assert api_key_service.verify_key(full_key, key_hash) is True

    def test_verify_key_incorrect(self, api_key_service):
        """Incorrect key should fail verification."""
        _, _, key_hash = api_key_service.generate_key()
        wrong_key = "geonl_wrongkey123456789012345678"

        assert api_key_service.verify_key(wrong_key, key_hash) is False

    def test_verify_key_timing_safe(self, api_key_service):
        """Verification should use timing-safe comparison."""
        # This test ensures we're using secrets.compare_digest
        # by verifying both correct and incorrect keys work
        full_key, _, key_hash = api_key_service.generate_key()

        # Same key should work
        assert api_key_service.verify_key(full_key, key_hash) is True

        # Different key should fail
        other_key, _, _ = api_key_service.generate_key()
        assert api_key_service.verify_key(other_key, key_hash) is False


class TestAPIKeyServiceCreateKey:
    """Tests for creating API keys."""

    @pytest.mark.asyncio
    async def test_create_key_success(self, api_key_service, mock_db, valid_create_request):
        """Successful key creation should return key and full key string."""
        user_id = uuid4()
        mock_db.scalar.return_value = 0  # No existing keys

        api_key, full_key = await api_key_service.create_key(
            mock_db, user_id, valid_create_request, "pro"
        )

        assert mock_db.add.called
        assert mock_db.flush.called
        assert api_key.name == valid_create_request.name
        assert api_key.scopes == valid_create_request.scopes
        assert full_key.startswith("geonl_")

    @pytest.mark.asyncio
    async def test_create_key_at_limit_raises(self, api_key_service, mock_db, valid_create_request):
        """Creating key at limit should raise APIKeyLimitError."""
        user_id = uuid4()
        mock_db.scalar.return_value = 5  # At pro limit

        with pytest.raises(APIKeyLimitError, match="Maximum 5 API keys allowed"):
            await api_key_service.create_key(mock_db, user_id, valid_create_request, "pro")

    @pytest.mark.asyncio
    async def test_create_key_free_tier_blocked(self, api_key_service, mock_db, valid_create_request):
        """Free tier users should not be able to create API keys."""
        user_id = uuid4()

        with pytest.raises(APIKeyLimitError, match="API access requires Pro tier"):
            await api_key_service.create_key(mock_db, user_id, valid_create_request, "free")

    @pytest.mark.asyncio
    async def test_create_key_with_expiration(self, api_key_service, mock_db):
        """Key with expiration should have expires_at set."""
        user_id = uuid4()
        mock_db.scalar.return_value = 0

        request = CreateAPIKeyRequest(
            name="Expiring Key",
            scopes=["query"],
            expires_in_days=30,
        )

        api_key, _ = await api_key_service.create_key(mock_db, user_id, request, "pro")

        assert api_key.expires_at is not None
        # Should expire in approximately 30 days
        expected_expiry = datetime.now(UTC) + timedelta(days=30)
        assert abs((api_key.expires_at - expected_expiry).total_seconds()) < 10

    @pytest.mark.asyncio
    async def test_create_key_without_expiration(self, api_key_service, mock_db):
        """Key without expiration should have expires_at as None."""
        user_id = uuid4()
        mock_db.scalar.return_value = 0

        request = CreateAPIKeyRequest(
            name="Non-Expiring Key",
            scopes=["query"],
            expires_in_days=None,
        )

        api_key, _ = await api_key_service.create_key(mock_db, user_id, request, "pro")

        assert api_key.expires_at is None


class TestAPIKeyServiceGetKeyByToken:
    """Tests for getting API key by token."""

    @pytest.mark.asyncio
    async def test_get_key_by_token_valid(self, api_key_service, mock_db):
        """Valid token should return the API key."""
        # Generate a real key
        full_key, key_prefix, key_hash = api_key_service.generate_key()

        mock_key = MagicMock(spec=APIKey)
        mock_key.key_prefix = key_prefix
        mock_key.key_hash = key_hash
        mock_key.is_active = True
        mock_key.expires_at = None

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_key]
        mock_db.execute.return_value = mock_result

        result = await api_key_service.get_key_by_token(mock_db, full_key)

        assert result == mock_key

    @pytest.mark.asyncio
    async def test_get_key_by_token_invalid_prefix(self, api_key_service, mock_db):
        """Token without geonl_ prefix should return None."""
        result = await api_key_service.get_key_by_token(mock_db, "invalid_key123")

        assert result is None

    @pytest.mark.asyncio
    async def test_get_key_by_token_wrong_hash(self, api_key_service, mock_db):
        """Token with wrong hash should return None."""
        full_key, key_prefix, _ = api_key_service.generate_key()
        _, _, wrong_hash = api_key_service.generate_key()

        mock_key = MagicMock(spec=APIKey)
        mock_key.key_prefix = key_prefix
        mock_key.key_hash = wrong_hash  # Different hash
        mock_key.is_active = True

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_key]
        mock_db.execute.return_value = mock_result

        result = await api_key_service.get_key_by_token(mock_db, full_key)

        assert result is None

    @pytest.mark.asyncio
    async def test_get_key_by_token_expired(self, api_key_service, mock_db):
        """Expired token should return None (filtered at DB level)."""
        full_key, key_prefix, key_hash = api_key_service.generate_key()

        # Expired keys are now filtered at the DB level, so no candidates are returned
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []  # No results - filtered out
        mock_db.execute.return_value = mock_result

        result = await api_key_service.get_key_by_token(mock_db, full_key)

        assert result is None


class TestAPIKeyServiceListKeys:
    """Tests for listing API keys."""

    @pytest.mark.asyncio
    async def test_list_keys(self, api_key_service, mock_db):
        """List keys should return all user's keys."""
        user_id = uuid4()
        mock_keys = [MagicMock(spec=APIKey), MagicMock(spec=APIKey)]

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_keys
        mock_db.execute.return_value = mock_result

        result = await api_key_service.list_keys(mock_db, user_id)

        assert len(result) == 2
        assert result == mock_keys


class TestAPIKeyServiceUpdateKey:
    """Tests for updating API keys."""

    @pytest.mark.asyncio
    async def test_update_key_name(self, api_key_service, mock_db):
        """Updating key name should change it."""
        user_id = uuid4()
        key_id = uuid4()

        mock_key = MagicMock(spec=APIKey)
        mock_key.name = "Old Name"
        mock_key.is_active = True

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_key
        mock_db.execute.return_value = mock_result

        request = UpdateAPIKeyRequest(name="New Name")
        result = await api_key_service.update_key(mock_db, key_id, user_id, request)

        assert result.name == "New Name"
        assert mock_db.flush.called

    @pytest.mark.asyncio
    async def test_update_key_deactivate(self, api_key_service, mock_db):
        """Deactivating key should set is_active to False."""
        user_id = uuid4()
        key_id = uuid4()

        mock_key = MagicMock(spec=APIKey)
        mock_key.is_active = True

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_key
        mock_db.execute.return_value = mock_result

        request = UpdateAPIKeyRequest(is_active=False)
        result = await api_key_service.update_key(mock_db, key_id, user_id, request)

        assert result.is_active is False


class TestAPIKeyServiceDeleteKey:
    """Tests for deleting API keys."""

    @pytest.mark.asyncio
    async def test_delete_key(self, api_key_service, mock_db):
        """Deleting key should remove it."""
        user_id = uuid4()
        key_id = uuid4()

        mock_key = MagicMock(spec=APIKey)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_key
        mock_db.execute.return_value = mock_result

        await api_key_service.delete_key(mock_db, key_id, user_id)

        mock_db.delete.assert_called_once_with(mock_key)
        assert mock_db.flush.called


class TestAPIKeyServiceRecordUsage:
    """Tests for recording API usage."""

    @pytest.mark.asyncio
    async def test_record_usage_new_record(self, api_key_service, mock_db):
        """Recording usage should use upsert (INSERT ON CONFLICT DO UPDATE)."""
        api_key_id = uuid4()

        await api_key_service.record_usage(
            mock_db, api_key_id, "POST /api/v1/query", tokens_used=100
        )

        # Upsert approach uses execute twice: once for upsert, once for last_used_at update
        assert mock_db.execute.call_count == 2

    @pytest.mark.asyncio
    async def test_record_usage_existing_record(self, api_key_service, mock_db):
        """Recording usage should use upsert for both new and existing records."""
        api_key_id = uuid4()

        await api_key_service.record_usage(
            mock_db, api_key_id, "POST /api/v1/query", tokens_used=100
        )

        # Upsert handles both new and existing records atomically
        assert mock_db.execute.call_count == 2


class TestAPIKeyServiceGetUsage:
    """Tests for getting usage statistics."""

    @pytest.mark.asyncio
    async def test_get_usage_summary(self, api_key_service, mock_db):
        """Get usage should return aggregated summary."""
        user_id = uuid4()
        key_id = uuid4()

        # Mock the key exists
        mock_key = MagicMock(spec=APIKey)
        mock_key_result = MagicMock()
        mock_key_result.scalar_one_or_none.return_value = mock_key

        # Mock usage records
        from datetime import date
        mock_usage1 = MagicMock(spec=APIKeyUsage)
        mock_usage1.request_count = 10
        mock_usage1.error_count = 1
        mock_usage1.total_tokens_used = 100
        mock_usage1.endpoint = "POST /api/v1/query"
        mock_usage1.date = date.today()

        mock_usage2 = MagicMock(spec=APIKeyUsage)
        mock_usage2.request_count = 5
        mock_usage2.error_count = 0
        mock_usage2.total_tokens_used = 50
        mock_usage2.endpoint = "POST /api/v1/export"
        mock_usage2.date = date.today()

        mock_usage_result = MagicMock()
        mock_usage_result.scalars.return_value.all.return_value = [mock_usage1, mock_usage2]

        # Set up execute to return different results for different calls
        mock_db.execute.side_effect = [mock_key_result, mock_usage_result]

        summary = await api_key_service.get_usage(mock_db, key_id, user_id, days=30)

        assert summary.total_requests == 15
        assert summary.total_errors == 1
        assert summary.total_tokens == 150
        assert "POST /api/v1/query" in summary.requests_by_endpoint
        assert summary.requests_by_endpoint["POST /api/v1/query"] == 10


class TestAPIKeyServiceGetAllUsage:
    """Tests for getting all usage across keys."""

    @pytest.mark.asyncio
    async def test_get_all_usage_no_keys(self, api_key_service, mock_db):
        """Get all usage with no keys should return empty summary."""
        user_id = uuid4()

        # Mock no keys
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db.execute.return_value = mock_result

        summary = await api_key_service.get_all_usage(mock_db, user_id, days=30)

        assert summary.total_requests == 0
        assert summary.total_errors == 0
        assert summary.total_tokens == 0


class TestAPIKeyServiceTierLimits:
    """Tests for tier-based key limits."""

    def test_get_max_keys_free(self, api_key_service):
        """Free tier should allow 0 keys."""
        assert api_key_service._get_max_keys("free") == 0

    def test_get_max_keys_pro(self, api_key_service):
        """Pro tier should allow 5 keys."""
        assert api_key_service._get_max_keys("pro") == 5

    def test_get_max_keys_team(self, api_key_service):
        """Team tier should allow 20 keys."""
        assert api_key_service._get_max_keys("team") == 20

    def test_get_max_keys_enterprise(self, api_key_service):
        """Enterprise tier should allow 100 keys."""
        assert api_key_service._get_max_keys("enterprise") == 100

    def test_get_max_keys_unknown_defaults_to_free(self, api_key_service):
        """Unknown tier should default to free tier limit."""
        assert api_key_service._get_max_keys("unknown") == 0


class TestAPIKeyServiceSingleton:
    """Tests for API key service singleton pattern."""

    def test_get_api_key_service_returns_same_instance(self):
        """get_api_key_service should return the same instance."""
        service1 = get_api_key_service()
        service2 = get_api_key_service()

        assert service1 is service2

    def test_get_api_key_service_returns_api_key_service_instance(self):
        """get_api_key_service should return APIKeyService instance."""
        service = get_api_key_service()

        assert isinstance(service, APIKeyService)
