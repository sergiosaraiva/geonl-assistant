"""
Unit tests for API key scope enforcement.
"""
import pytest
from unittest.mock import MagicMock
from uuid import uuid4

from fastapi import HTTPException

from app.api.deps import require_scope
from app.models.api_key import APIKey
from app.models.user import User


class TestScopeChecker:
    """Tests for the require_scope dependency."""

    @pytest.mark.asyncio
    async def test_jwt_user_bypasses_scope_check(self):
        """JWT-authenticated users should bypass scope checks."""
        # Create a user WITHOUT _api_key attribute (JWT user)
        user = MagicMock(spec=User)
        user.id = uuid4()

        # Should not have _api_key attribute
        assert not hasattr(user, "_api_key")

        # Test with any scope - should always pass for JWT users
        query_checker = require_scope("query")
        result = await query_checker(user)
        assert result == user

        export_checker = require_scope("export")
        result = await export_checker(user)
        assert result == user

    @pytest.mark.asyncio
    async def test_api_key_with_correct_scope_passes(self):
        """API key with required scope should pass check."""
        # Create user with API key that HAS the required scope
        user = MagicMock(spec=User)
        user.id = uuid4()

        api_key = MagicMock(spec=APIKey)
        api_key.scopes = ["query", "export", "layers:read"]

        user._api_key = api_key

        # Test query scope
        query_checker = require_scope("query")
        result = await query_checker(user)
        assert result == user

        # Test export scope
        export_checker = require_scope("export")
        result = await export_checker(user)
        assert result == user

    @pytest.mark.asyncio
    async def test_api_key_without_required_scope_fails(self):
        """API key without required scope should raise 403."""
        # Create user with API key that DOES NOT have query scope
        user = MagicMock(spec=User)
        user.id = uuid4()

        api_key = MagicMock(spec=APIKey)
        api_key.scopes = ["export", "layers:read"]  # Missing "query"

        user._api_key = api_key

        # Test query scope - should fail
        query_checker = require_scope("query")
        with pytest.raises(HTTPException) as exc_info:
            await query_checker(user)

        assert exc_info.value.status_code == 403
        assert "Scope required: query" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_api_key_multiple_missing_scopes(self):
        """API key missing multiple scopes should fail for each."""
        user = MagicMock(spec=User)
        user.id = uuid4()

        api_key = MagicMock(spec=APIKey)
        api_key.scopes = ["query"]  # Only has query, missing export and layers:read

        user._api_key = api_key

        # Should pass for query
        query_checker = require_scope("query")
        result = await query_checker(user)
        assert result == user

        # Should fail for export
        export_checker = require_scope("export")
        with pytest.raises(HTTPException) as exc_info:
            await export_checker(user)
        assert exc_info.value.status_code == 403
        assert "Scope required: export" in exc_info.value.detail

        # Should fail for layers:read
        layers_checker = require_scope("layers:read")
        with pytest.raises(HTTPException) as exc_info:
            await layers_checker(user)
        assert exc_info.value.status_code == 403
        assert "Scope required: layers:read" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_api_key_with_write_scope(self):
        """API key with layers:write scope should work."""
        user = MagicMock(spec=User)
        user.id = uuid4()

        api_key = MagicMock(spec=APIKey)
        api_key.scopes = ["layers:write", "layers:read"]

        user._api_key = api_key

        # Should pass for layers:write
        write_checker = require_scope("layers:write")
        result = await write_checker(user)
        assert result == user

        # Should also pass for layers:read
        read_checker = require_scope("layers:read")
        result = await read_checker(user)
        assert result == user
