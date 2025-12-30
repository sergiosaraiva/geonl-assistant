"""
Unit tests for SavedQueryService.
"""
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.schemas.saved_query import SaveQueryRequest, UpdateSavedQueryRequest
from app.services.saved_query_service import (
    SavedQueryLimitError,
    SavedQueryNotFoundError,
    SavedQueryService,
    get_saved_query_service,
)


class TestSavedQueryService:
    """Tests for SavedQueryService."""

    @pytest.fixture
    def service(self):
        """Create a fresh service instance."""
        return SavedQueryService()

    @pytest.fixture
    def mock_db(self):
        """Create a mock database session."""
        db = AsyncMock()
        db.add = MagicMock()
        db.flush = AsyncMock()
        db.delete = AsyncMock()
        db.execute = AsyncMock()
        db.scalar = AsyncMock()
        return db

    @pytest.fixture
    def sample_user_id(self):
        """Sample user ID."""
        return uuid4()

    @pytest.fixture
    def sample_query_intent(self):
        """Sample QueryIntent for testing."""
        return {
            "action": "select",
            "target_layer": "geo_parks",
            "columns": ["*"],
            "filters": [],
            "limit": 100,
        }

    @pytest.fixture
    def sample_save_request(self, sample_query_intent):
        """Sample SaveQueryRequest for testing."""
        return SaveQueryRequest(
            name="Parks Query",
            description="Find all parks",
            natural_query="Find all parks",
            query_intent=sample_query_intent,
            tags=["parks", "test"],
        )


class TestSaveQuery(TestSavedQueryService):
    """Tests for save_query method."""

    @pytest.mark.asyncio
    async def test_save_query_success(self, service, mock_db, sample_user_id, sample_save_request):
        """Successfully save a query."""
        # Mock count check to return 0 (under limit)
        mock_db.scalar = AsyncMock(return_value=0)

        result = await service.save_query(
            db=mock_db,
            user_id=sample_user_id,
            request=sample_save_request,
        )

        # Verify db.add was called
        mock_db.add.assert_called_once()
        mock_db.flush.assert_called_once()

        # Verify the saved query object
        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.user_id == sample_user_id
        assert added_obj.name == "Parks Query"
        assert added_obj.natural_query == "Find all parks"
        assert added_obj.query_intent == sample_save_request.query_intent
        assert added_obj.tags == ["parks", "test"]

    @pytest.mark.asyncio
    async def test_save_query_at_limit(self, service, mock_db, sample_user_id, sample_save_request):
        """Fail to save when at limit."""
        # Mock count check to return MAX (at limit)
        mock_db.scalar = AsyncMock(return_value=service.MAX_QUERIES_FREE)

        with pytest.raises(SavedQueryLimitError) as exc_info:
            await service.save_query(
                db=mock_db,
                user_id=sample_user_id,
                request=sample_save_request,
            )

        assert "Maximum" in str(exc_info.value)
        mock_db.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_save_query_without_tags(self, service, mock_db, sample_user_id, sample_query_intent):
        """Save a query without tags."""
        request = SaveQueryRequest(
            name="Simple Query",
            natural_query="Find parks",
            query_intent=sample_query_intent,
        )

        mock_db.scalar = AsyncMock(return_value=0)

        await service.save_query(db=mock_db, user_id=sample_user_id, request=request)

        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.tags == []


class TestGetUserQueries(TestSavedQueryService):
    """Tests for get_user_queries method."""

    @pytest.mark.asyncio
    async def test_get_empty_queries(self, service, mock_db, sample_user_id):
        """Get queries when none exist."""
        # Mock empty result
        mock_db.scalar = AsyncMock(return_value=0)

        mock_items_result = MagicMock()
        mock_items_result.scalars.return_value.all.return_value = []

        mock_db.execute = AsyncMock(return_value=mock_items_result)

        queries, total = await service.get_user_queries(
            db=mock_db,
            user_id=sample_user_id,
        )

        assert total == 0
        assert queries == []

    @pytest.mark.asyncio
    async def test_get_queries_with_search(self, service, mock_db, sample_user_id):
        """Get queries with search filter."""
        mock_db.scalar = AsyncMock(return_value=0)

        mock_items_result = MagicMock()
        mock_items_result.scalars.return_value.all.return_value = []

        mock_db.execute = AsyncMock(return_value=mock_items_result)

        await service.get_user_queries(
            db=mock_db,
            user_id=sample_user_id,
            search="parks",
        )

        # Verify execute was called (search applied in query)
        assert mock_db.execute.call_count >= 1


class TestGetQuery(TestSavedQueryService):
    """Tests for get_query method."""

    @pytest.mark.asyncio
    async def test_get_existing_query(self, service, mock_db, sample_user_id):
        """Get an existing query."""
        query_id = uuid4()

        mock_query = MagicMock()
        mock_query.id = query_id
        mock_query.user_id = sample_user_id
        mock_query.name = "Test Query"

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_query

        mock_db.execute = AsyncMock(return_value=mock_result)

        result = await service.get_query(
            db=mock_db,
            query_id=query_id,
            user_id=sample_user_id,
        )

        assert result == mock_query

    @pytest.mark.asyncio
    async def test_get_nonexistent_query(self, service, mock_db, sample_user_id):
        """Fail to get a non-existent query."""
        query_id = uuid4()

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None

        mock_db.execute = AsyncMock(return_value=mock_result)

        with pytest.raises(SavedQueryNotFoundError):
            await service.get_query(
                db=mock_db,
                query_id=query_id,
                user_id=sample_user_id,
            )


class TestUpdateQuery(TestSavedQueryService):
    """Tests for update_query method."""

    @pytest.mark.asyncio
    async def test_update_query_name(self, service, mock_db, sample_user_id):
        """Update query name."""
        query_id = uuid4()

        mock_query = MagicMock()
        mock_query.id = query_id
        mock_query.user_id = sample_user_id
        mock_query.name = "Old Name"

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_query

        mock_db.execute = AsyncMock(return_value=mock_result)

        request = UpdateSavedQueryRequest(name="New Name")

        result = await service.update_query(
            db=mock_db,
            query_id=query_id,
            user_id=sample_user_id,
            request=request,
        )

        assert result.name == "New Name"
        mock_db.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_query_tags(self, service, mock_db, sample_user_id):
        """Update query tags."""
        query_id = uuid4()

        mock_query = MagicMock()
        mock_query.id = query_id
        mock_query.user_id = sample_user_id
        mock_query.tags = ["old"]

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_query

        mock_db.execute = AsyncMock(return_value=mock_result)

        request = UpdateSavedQueryRequest(tags=["new", "tags"])

        result = await service.update_query(
            db=mock_db,
            query_id=query_id,
            user_id=sample_user_id,
            request=request,
        )

        assert result.tags == ["new", "tags"]


class TestDeleteQuery(TestSavedQueryService):
    """Tests for delete_query method."""

    @pytest.mark.asyncio
    async def test_delete_existing_query(self, service, mock_db, sample_user_id):
        """Delete an existing query."""
        query_id = uuid4()

        mock_query = MagicMock()
        mock_query.id = query_id
        mock_query.user_id = sample_user_id

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_query

        mock_db.execute = AsyncMock(return_value=mock_result)

        await service.delete_query(
            db=mock_db,
            query_id=query_id,
            user_id=sample_user_id,
        )

        mock_db.delete.assert_called_once_with(mock_query)
        mock_db.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_delete_nonexistent_query(self, service, mock_db, sample_user_id):
        """Fail to delete a non-existent query."""
        query_id = uuid4()

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None

        mock_db.execute = AsyncMock(return_value=mock_result)

        with pytest.raises(SavedQueryNotFoundError):
            await service.delete_query(
                db=mock_db,
                query_id=query_id,
                user_id=sample_user_id,
            )

        mock_db.delete.assert_not_called()


class TestShareQuery(TestSavedQueryService):
    """Tests for share/unshare methods."""

    @pytest.mark.asyncio
    async def test_share_query(self, service, mock_db, sample_user_id):
        """Share a query and get a URL."""
        query_id = uuid4()

        mock_query = MagicMock()
        mock_query.id = query_id
        mock_query.user_id = sample_user_id
        mock_query.share_token = None
        mock_query.is_public = False

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_query

        mock_db.execute = AsyncMock(return_value=mock_result)

        share_url = await service.share_query(
            db=mock_db,
            query_id=query_id,
            user_id=sample_user_id,
        )

        assert "/query/" in share_url
        assert mock_query.is_public is True
        assert mock_query.share_token is not None
        mock_db.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_share_already_shared_query(self, service, mock_db, sample_user_id):
        """Share an already shared query returns existing URL."""
        query_id = uuid4()
        existing_token = uuid4()

        mock_query = MagicMock()
        mock_query.id = query_id
        mock_query.user_id = sample_user_id
        mock_query.share_token = existing_token
        mock_query.is_public = True

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_query

        mock_db.execute = AsyncMock(return_value=mock_result)

        share_url = await service.share_query(
            db=mock_db,
            query_id=query_id,
            user_id=sample_user_id,
        )

        assert str(existing_token) in share_url
        # Should not flush again since token exists
        mock_db.flush.assert_not_called()

    @pytest.mark.asyncio
    async def test_unshare_query(self, service, mock_db, sample_user_id):
        """Unshare a query."""
        query_id = uuid4()

        mock_query = MagicMock()
        mock_query.id = query_id
        mock_query.user_id = sample_user_id
        mock_query.share_token = uuid4()
        mock_query.is_public = True

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_query

        mock_db.execute = AsyncMock(return_value=mock_result)

        await service.unshare_query(
            db=mock_db,
            query_id=query_id,
            user_id=sample_user_id,
        )

        assert mock_query.share_token is None
        assert mock_query.is_public is False
        mock_db.flush.assert_called_once()


class TestPublicQueries(TestSavedQueryService):
    """Tests for public query methods."""

    @pytest.mark.asyncio
    async def test_get_public_query_by_token(self, service, mock_db):
        """Get a public query by share token."""
        share_token = uuid4()

        mock_user = MagicMock()
        mock_user.username = "testuser"

        mock_query = MagicMock()
        mock_query.id = uuid4()
        mock_query.share_token = share_token
        mock_query.is_public = True
        mock_query.user = mock_user

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_query

        mock_db.execute = AsyncMock(return_value=mock_result)

        result = await service.get_public_query(db=mock_db, share_token=share_token)

        assert result == mock_query
        assert result.user.username == "testuser"

    @pytest.mark.asyncio
    async def test_get_public_query_not_found(self, service, mock_db):
        """Fail to get non-existent public query."""
        share_token = uuid4()

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None

        mock_db.execute = AsyncMock(return_value=mock_result)

        with pytest.raises(SavedQueryNotFoundError):
            await service.get_public_query(db=mock_db, share_token=share_token)


class TestRunTracking(TestSavedQueryService):
    """Tests for run tracking methods."""

    @pytest.mark.asyncio
    async def test_record_run(self, service, mock_db):
        """Record a query run."""
        query_id = uuid4()

        await service.record_run(db=mock_db, query_id=query_id)

        mock_db.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_record_view(self, service, mock_db):
        """Record a view."""
        query_id = uuid4()
        viewer_id = uuid4()

        await service.record_view(
            db=mock_db,
            query_id=query_id,
            viewer_id=viewer_id,
        )

        mock_db.add.assert_called_once()
        mock_db.flush.assert_called_once()

        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.query_id == query_id
        assert added_obj.viewer_id == viewer_id

    @pytest.mark.asyncio
    async def test_record_anonymous_view(self, service, mock_db):
        """Record an anonymous view."""
        query_id = uuid4()

        await service.record_view(
            db=mock_db,
            query_id=query_id,
            viewer_id=None,
        )

        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.viewer_id is None

    @pytest.mark.asyncio
    async def test_get_view_count(self, service, mock_db):
        """Get view count for a query."""
        query_id = uuid4()

        mock_db.scalar = AsyncMock(return_value=42)

        count = await service.get_view_count(db=mock_db, query_id=query_id)

        assert count == 42


class TestDuplicateQuery(TestSavedQueryService):
    """Tests for duplicate_query method."""

    @pytest.mark.asyncio
    async def test_duplicate_query(self, service, mock_db, sample_user_id):
        """Duplicate an existing query."""
        query_id = uuid4()

        mock_query = MagicMock()
        mock_query.id = query_id
        mock_query.user_id = sample_user_id
        mock_query.name = "Original Query"
        mock_query.description = "A description"
        mock_query.natural_query = "Find parks"
        mock_query.query_intent = {"action": "select", "target_layer": "geo_parks"}
        mock_query.tags = ["parks"]

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_query

        # Mock count check to return 0 (under limit) and then the get query
        mock_db.scalar = AsyncMock(return_value=0)
        mock_db.execute = AsyncMock(return_value=mock_result)

        new_query = await service.duplicate_query(
            db=mock_db,
            query_id=query_id,
            user_id=sample_user_id,
        )

        mock_db.add.assert_called_once()
        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.name == "Original Query (copy)"
        assert added_obj.description == "A description"
        assert added_obj.natural_query == "Find parks"

    @pytest.mark.asyncio
    async def test_duplicate_query_custom_name(self, service, mock_db, sample_user_id):
        """Duplicate a query with a custom name."""
        query_id = uuid4()

        mock_query = MagicMock()
        mock_query.id = query_id
        mock_query.user_id = sample_user_id
        mock_query.name = "Original"
        mock_query.description = None
        mock_query.natural_query = "Find parks"
        mock_query.query_intent = {"action": "select"}
        mock_query.tags = []

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_query

        mock_db.scalar = AsyncMock(return_value=0)
        mock_db.execute = AsyncMock(return_value=mock_result)

        await service.duplicate_query(
            db=mock_db,
            query_id=query_id,
            user_id=sample_user_id,
            new_name="My Custom Name",
        )

        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.name == "My Custom Name"


class TestSingleton:
    """Tests for singleton pattern."""

    def test_get_saved_query_service_returns_same_instance(self):
        """Singleton should return the same instance."""
        service1 = get_saved_query_service()
        service2 = get_saved_query_service()

        assert service1 is service2
