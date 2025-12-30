"""
Unit tests for API key usage tracking in operation endpoints.

These tests verify that the track_api_key_usage function is properly
integrated into the operation endpoints.
"""
import pytest

from app.api.deps import track_api_key_usage


class TestTrackApiKeyUsageFunction:
    """Test the track_api_key_usage function behavior."""

    @pytest.fixture
    def mock_api_key_user(self):
        """Create a mock user with API key attached."""
        from unittest.mock import MagicMock
        from uuid import uuid4

        user = MagicMock()
        user.id = uuid4()
        user._api_key = MagicMock()
        user._api_key.id = uuid4()
        user._api_key.key_prefix = "geonl_test1234"
        return user

    @pytest.fixture
    def mock_jwt_user(self):
        """Create a mock user authenticated via JWT (no _api_key attribute)."""
        from unittest.mock import MagicMock
        from uuid import uuid4

        user = MagicMock()
        user.id = uuid4()
        # Explicitly ensure no _api_key attribute
        if hasattr(user, "_api_key"):
            delattr(user, "_api_key")
        return user

    @pytest.mark.asyncio
    async def test_track_api_key_usage_skips_jwt_users(self, mock_jwt_user):
        """Test that track_api_key_usage does nothing for JWT-authenticated users."""
        from unittest.mock import AsyncMock, patch

        mock_db = AsyncMock()

        # Should not raise and should not try to record anything
        with patch("app.api.deps.get_api_key_service") as mock_service:
            await track_api_key_usage(
                db=mock_db,
                user=mock_jwt_user,
                endpoint="POST /api/v1/operations",
                is_error=False,
            )

            # Service should not be called for JWT users
            mock_service.assert_not_called()

    @pytest.mark.asyncio
    async def test_track_api_key_usage_records_for_api_key_users(self, mock_api_key_user):
        """Test that track_api_key_usage records usage for API key users."""
        from unittest.mock import AsyncMock, patch

        mock_db = AsyncMock()

        with patch("app.api.deps.get_api_key_service") as mock_get_service:
            mock_service = AsyncMock()
            mock_get_service.return_value = mock_service

            await track_api_key_usage(
                db=mock_db,
                user=mock_api_key_user,
                endpoint="POST /api/v1/operations",
                is_error=False,
            )

            # Service should be called to record usage
            mock_service.record_usage.assert_called_once_with(
                db=mock_db,
                api_key_id=mock_api_key_user._api_key.id,
                endpoint="POST /api/v1/operations",
                tokens_used=0,
                is_error=False,
            )

    @pytest.mark.asyncio
    async def test_track_api_key_usage_records_errors(self, mock_api_key_user):
        """Test that track_api_key_usage properly records error flag."""
        from unittest.mock import AsyncMock, patch

        mock_db = AsyncMock()

        with patch("app.api.deps.get_api_key_service") as mock_get_service:
            mock_service = AsyncMock()
            mock_get_service.return_value = mock_service

            await track_api_key_usage(
                db=mock_db,
                user=mock_api_key_user,
                endpoint="POST /api/v1/operations/confirm",
                is_error=True,
            )

            # Verify is_error=True is passed
            mock_service.record_usage.assert_called_once()
            call_kwargs = mock_service.record_usage.call_args.kwargs
            assert call_kwargs["is_error"] is True
            assert call_kwargs["endpoint"] == "POST /api/v1/operations/confirm"


class TestOperationEndpointsHaveUsageTracking:
    """Verify that operation endpoints are configured with usage tracking."""

    def test_parse_operation_imports_background_tasks(self):
        """Verify parse_operation accepts BackgroundTasks parameter."""
        import inspect
        from app.api.routes.operation import parse_operation

        sig = inspect.signature(parse_operation)
        param_names = list(sig.parameters.keys())

        assert "background_tasks" in param_names, \
            "parse_operation should accept background_tasks parameter"

    def test_confirm_operation_imports_background_tasks(self):
        """Verify confirm_operation accepts BackgroundTasks parameter."""
        import inspect
        from app.api.routes.operation import confirm_operation

        sig = inspect.signature(confirm_operation)
        param_names = list(sig.parameters.keys())

        assert "background_tasks" in param_names, \
            "confirm_operation should accept background_tasks parameter"

    def test_track_api_key_usage_is_imported(self):
        """Verify track_api_key_usage is imported in operation module."""
        from app.api.routes import operation

        # Check that the module has access to track_api_key_usage
        assert hasattr(operation, "track_api_key_usage"), \
            "operation module should import track_api_key_usage"

    def test_parse_operation_source_has_tracking_call(self):
        """Verify parse_operation source code contains tracking calls."""
        import inspect
        from app.api.routes.operation import parse_operation

        source = inspect.getsource(parse_operation)

        # Check for tracking in success path
        assert "track_api_key_usage" in source, \
            "parse_operation should call track_api_key_usage"
        assert '"POST /api/v1/operations"' in source, \
            "parse_operation should track with correct endpoint string"

    def test_confirm_operation_source_has_tracking_call(self):
        """Verify confirm_operation source code contains tracking calls."""
        import inspect
        from app.api.routes.operation import confirm_operation

        source = inspect.getsource(confirm_operation)

        # Check for tracking in finally block
        assert "track_api_key_usage" in source, \
            "confirm_operation should call track_api_key_usage"
        assert '"POST /api/v1/operations/confirm"' in source, \
            "confirm_operation should track with correct endpoint string"
        # Verify finally block pattern is used
        assert "finally:" in source, \
            "confirm_operation should use finally block for guaranteed tracking"
        assert "is_error" in source, \
            "confirm_operation should track error state"

    def test_parse_operation_has_general_exception_handler(self):
        """Verify parse_operation has a general exception handler."""
        import inspect
        from app.api.routes.operation import parse_operation

        source = inspect.getsource(parse_operation)

        # Check for general exception handler
        assert "except Exception as e:" in source, \
            "parse_operation should have a general exception handler"
        assert "INTERNAL_ERROR" in source, \
            "parse_operation should return INTERNAL_ERROR for unexpected exceptions"

    def test_confirm_operation_has_general_exception_handler(self):
        """Verify confirm_operation has a general exception handler."""
        import inspect
        from app.api.routes.operation import confirm_operation

        source = inspect.getsource(confirm_operation)

        # Check for general exception handler
        assert "except Exception as e:" in source, \
            "confirm_operation should have a general exception handler"
        assert "INTERNAL_ERROR" in source, \
            "confirm_operation should return INTERNAL_ERROR for unexpected exceptions"

    def test_parse_operation_uses_finally_for_tracking(self):
        """Verify parse_operation uses finally block for guaranteed tracking."""
        import inspect
        from app.api.routes.operation import parse_operation

        source = inspect.getsource(parse_operation)

        # Check for finally block pattern
        assert "finally:" in source, \
            "parse_operation should use finally block for guaranteed tracking"
        # Verify tracking is in finally block (appears after "finally:")
        finally_index = source.index("finally:")
        track_after_finally = "track_api_key_usage" in source[finally_index:]
        assert track_after_finally, \
            "track_api_key_usage should be called in the finally block"
