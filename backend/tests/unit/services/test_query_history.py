"""
Unit tests for QueryHistoryService.
"""
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.schemas.query import QueryIntent
from app.services.query_history import QueryHistoryService, get_query_history_service


class TestQueryHistoryService:
    """Tests for QueryHistoryService."""

    @pytest.fixture
    def service(self):
        """Create a fresh service instance."""
        return QueryHistoryService()

    @pytest.fixture
    def mock_db(self):
        """Create a mock database session."""
        db = AsyncMock()
        db.add = MagicMock()
        db.flush = AsyncMock()
        db.delete = AsyncMock()
        db.execute = AsyncMock()
        return db

    @pytest.fixture
    def sample_user_id(self):
        """Sample user ID."""
        return uuid4()

    @pytest.fixture
    def sample_query_intent(self):
        """Sample QueryIntent for testing."""
        return QueryIntent(
            action="select",
            target_layer="geo_parks",
            columns=["*"],
            filters=[],
            limit=100,
        )


class TestSaveQuery(TestQueryHistoryService):
    """Tests for save_query method."""

    @pytest.mark.asyncio
    async def test_save_query_success(self, service, mock_db, sample_user_id):
        """Successfully save a query to history."""
        _result = await service.save_query(
            db=mock_db,
            user_id=sample_user_id,
            natural_query="Find all parks in Manhattan",
            generated_sql="SELECT * FROM geo_parks WHERE borough = 'Manhattan'",
            result_count=15,
            execution_time_ms=150,
            success=True,
        )

        # Verify db.add was called
        mock_db.add.assert_called_once()
        mock_db.flush.assert_called_once()

        # Verify the history object
        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.user_id == sample_user_id
        assert added_obj.natural_query == "Find all parks in Manhattan"
        assert added_obj.result_count == 15
        assert added_obj.success is True

    @pytest.mark.asyncio
    async def test_save_query_with_intent(
        self, service, mock_db, sample_user_id, sample_query_intent
    ):
        """Save a query with QueryIntent."""
        await service.save_query(
            db=mock_db,
            user_id=sample_user_id,
            natural_query="Find all parks",
            query_intent=sample_query_intent,
        )

        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.query_intent is not None
        assert added_obj.query_intent["target_layer"] == "geo_parks"

    @pytest.mark.asyncio
    async def test_save_failed_query(self, service, mock_db, sample_user_id):
        """Save a failed query to history."""
        await service.save_query(
            db=mock_db,
            user_id=sample_user_id,
            natural_query="Invalid query",
            success=False,
            error_message="Could not parse query",
        )

        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.success is False
        assert added_obj.error_message == "Could not parse query"

    @pytest.mark.asyncio
    async def test_save_query_with_session_id(self, service, mock_db, sample_user_id):
        """Save a query with session ID."""
        session_id = str(uuid4())

        await service.save_query(
            db=mock_db,
            user_id=sample_user_id,
            natural_query="Find parks",
            session_id=session_id,
        )

        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.session_id == session_id


class TestGetUserHistory(TestQueryHistoryService):
    """Tests for get_user_history method."""

    @pytest.mark.asyncio
    async def test_get_empty_history(self, service, mock_db, sample_user_id):
        """Get history when no queries exist."""
        # Mock empty result
        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 0

        mock_items_result = MagicMock()
        mock_items_result.scalars.return_value.all.return_value = []

        mock_db.execute = AsyncMock(
            side_effect=[mock_count_result, mock_items_result]
        )

        result = await service.get_user_history(
            db=mock_db,
            user_id=sample_user_id,
        )

        assert result.total == 0
        assert result.items == []
        assert result.has_more is False

    @pytest.mark.asyncio
    async def test_get_history_with_items(self, service, mock_db, sample_user_id):
        """Get history with existing queries."""
        # Create mock history items
        mock_item = MagicMock()
        mock_item.id = uuid4()
        mock_item.natural_query = "Find parks"
        mock_item.generated_sql = "SELECT * FROM geo_parks"
        mock_item.result_count = 10
        mock_item.execution_time_ms = 100
        mock_item.success = True
        mock_item.error_message = None
        mock_item.created_at = datetime.now(UTC)

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 1

        mock_items_result = MagicMock()
        mock_items_result.scalars.return_value.all.return_value = [mock_item]

        mock_db.execute = AsyncMock(
            side_effect=[mock_count_result, mock_items_result]
        )

        result = await service.get_user_history(
            db=mock_db,
            user_id=sample_user_id,
        )

        assert result.total == 1
        assert len(result.items) == 1
        assert result.items[0].natural_query == "Find parks"
        assert result.items[0].result_count == 10

    @pytest.mark.asyncio
    async def test_get_history_pagination(self, service, mock_db, sample_user_id):
        """Test pagination of history."""
        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 50  # Total of 50 items

        mock_items_result = MagicMock()
        mock_items_result.scalars.return_value.all.return_value = []

        mock_db.execute = AsyncMock(
            side_effect=[mock_count_result, mock_items_result]
        )

        result = await service.get_user_history(
            db=mock_db,
            user_id=sample_user_id,
            page=1,
            page_size=20,
        )

        assert result.total == 50
        assert result.page == 1
        assert result.page_size == 20
        assert result.has_more is True  # More pages available

    @pytest.mark.asyncio
    async def test_get_history_success_only_filter(self, service, mock_db, sample_user_id):
        """Test filtering by success status."""
        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 0

        mock_items_result = MagicMock()
        mock_items_result.scalars.return_value.all.return_value = []

        mock_db.execute = AsyncMock(
            side_effect=[mock_count_result, mock_items_result]
        )

        await service.get_user_history(
            db=mock_db,
            user_id=sample_user_id,
            success_only=True,
        )

        # Verify execute was called (filter applied in query)
        assert mock_db.execute.call_count == 2


class TestDeleteQuery(TestQueryHistoryService):
    """Tests for delete_query method."""

    @pytest.mark.asyncio
    async def test_delete_existing_query(self, service, mock_db, sample_user_id):
        """Delete an existing query."""
        query_id = uuid4()

        # Mock finding the query
        mock_item = MagicMock()
        mock_item.id = query_id
        mock_item.user_id = sample_user_id

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_item

        mock_db.execute = AsyncMock(return_value=mock_result)

        result = await service.delete_query(
            db=mock_db,
            query_id=query_id,
            user_id=sample_user_id,
        )

        assert result is True
        mock_db.delete.assert_called_once_with(mock_item)
        mock_db.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_delete_nonexistent_query(self, service, mock_db, sample_user_id):
        """Attempt to delete a non-existent query."""
        query_id = uuid4()

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None

        mock_db.execute = AsyncMock(return_value=mock_result)

        result = await service.delete_query(
            db=mock_db,
            query_id=query_id,
            user_id=sample_user_id,
        )

        assert result is False
        mock_db.delete.assert_not_called()


class TestClearUserHistory(TestQueryHistoryService):
    """Tests for clear_user_history method."""

    @pytest.mark.asyncio
    async def test_clear_history(self, service, mock_db, sample_user_id):
        """Clear all user history."""
        mock_result = MagicMock()
        mock_result.rowcount = 10

        mock_db.execute = AsyncMock(return_value=mock_result)

        result = await service.clear_user_history(
            db=mock_db,
            user_id=sample_user_id,
        )

        assert result == 10
        mock_db.flush.assert_called_once()


class TestSingleton:
    """Tests for singleton pattern."""

    def test_get_query_history_service_returns_same_instance(self):
        """Singleton should return the same instance."""
        service1 = get_query_history_service()
        service2 = get_query_history_service()

        assert service1 is service2
