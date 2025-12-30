"""
Unit tests for SessionContextService.
"""
import time
from unittest.mock import patch

import pytest

from app.schemas.query import QueryIntent
from app.services.context import (
    MAX_HISTORY_ENTRIES,
    SESSION_TTL_SECONDS,
    QueryHistoryEntry,
    SessionContext,
    SessionContextService,
    get_session_context_service,
)


class TestQueryHistoryEntry:
    """Tests for QueryHistoryEntry dataclass."""

    def test_create_entry(self):
        """Create a query history entry."""
        intent = QueryIntent(
            action="select",
            target_layer="geo_parks",
            columns=["*"],
            limit=100,
        )
        entry = QueryHistoryEntry(
            natural_query="Show all parks",
            query_intent=intent,
            result_count=15,
            target_layer="geo_parks",
        )

        assert entry.natural_query == "Show all parks"
        assert entry.result_count == 15
        assert entry.target_layer == "geo_parks"
        assert entry.timestamp > 0

    def test_entry_with_highlights(self):
        """Create entry with result highlights."""
        intent = QueryIntent(
            action="select",
            target_layer="geo_parks",
            columns=["*"],
            limit=100,
        )
        entry = QueryHistoryEntry(
            natural_query="Show all parks",
            query_intent=intent,
            result_count=15,
            target_layer="geo_parks",
            result_summary="15 parks found",
            result_highlights={"max_area_acres": 843, "max_area_acres_name": "Central Park"},
        )

        assert entry.result_highlights["max_area_acres"] == 843
        assert entry.result_highlights["max_area_acres_name"] == "Central Park"


class TestSessionContext:
    """Tests for SessionContext."""

    @pytest.fixture
    def sample_intent(self):
        """Sample QueryIntent for testing."""
        return QueryIntent(
            action="select",
            target_layer="geo_parks",
            columns=["*"],
            limit=100,
        )

    def test_create_session(self):
        """Create a new session context."""
        ctx = SessionContext(session_id="test-123")

        assert ctx.session_id == "test-123"
        assert ctx.history == []
        assert not ctx.is_expired()

    def test_add_query(self, sample_intent):
        """Add a query to session history."""
        ctx = SessionContext(session_id="test-123")

        ctx.add_query(
            natural_query="Show all parks",
            query_intent=sample_intent,
            result_count=15,
        )

        assert len(ctx.history) == 1
        assert ctx.history[0].natural_query == "Show all parks"
        assert ctx.history[0].result_count == 15

    def test_add_multiple_queries(self, sample_intent):
        """Add multiple queries to history."""
        ctx = SessionContext(session_id="test-123")

        for i in range(5):
            ctx.add_query(
                natural_query=f"Query {i}",
                query_intent=sample_intent,
                result_count=i * 10,
            )

        assert len(ctx.history) == 5
        assert ctx.history[-1].natural_query == "Query 4"

    def test_history_truncation(self, sample_intent):
        """History is truncated to MAX_HISTORY_ENTRIES."""
        ctx = SessionContext(session_id="test-123")

        # Add more than max entries
        for i in range(MAX_HISTORY_ENTRIES + 5):
            ctx.add_query(
                natural_query=f"Query {i}",
                query_intent=sample_intent,
                result_count=i,
            )

        assert len(ctx.history) == MAX_HISTORY_ENTRIES
        # Should keep most recent
        assert ctx.history[-1].natural_query == f"Query {MAX_HISTORY_ENTRIES + 4}"

    def test_get_last_query(self, sample_intent):
        """Get the most recent query."""
        ctx = SessionContext(session_id="test-123")

        ctx.add_query(
            natural_query="First query",
            query_intent=sample_intent,
            result_count=10,
        )
        ctx.add_query(
            natural_query="Second query",
            query_intent=sample_intent,
            result_count=20,
        )

        last = ctx.get_last_query()
        assert last is not None
        assert last.natural_query == "Second query"

    def test_get_last_query_empty(self):
        """Get last query from empty session returns None."""
        ctx = SessionContext(session_id="test-123")

        assert ctx.get_last_query() is None

    def test_get_last_layer(self, sample_intent):
        """Get the target layer from last query."""
        ctx = SessionContext(session_id="test-123")

        ctx.add_query(
            natural_query="Show all parks",
            query_intent=sample_intent,
            result_count=15,
        )

        assert ctx.get_last_layer() == "geo_parks"

    def test_session_expiry(self):
        """Session expires after TTL."""
        ctx = SessionContext(session_id="test-123")

        # Not expired initially
        assert not ctx.is_expired()

        # Mock time to be past TTL
        with patch.object(
            time, "time", return_value=time.time() + SESSION_TTL_SECONDS + 1
        ):
            assert ctx.is_expired()

    def test_touch_updates_last_accessed(self):
        """Touch updates last accessed time."""
        ctx = SessionContext(session_id="test-123")
        original_time = ctx.last_accessed

        time.sleep(0.01)
        ctx.touch()

        assert ctx.last_accessed > original_time

    def test_get_conversation_summary(self, sample_intent):
        """Generate conversation summary for LLM."""
        ctx = SessionContext(session_id="test-123")

        ctx.add_query(
            natural_query="Show all parks",
            query_intent=sample_intent,
            result_count=15,
            result_summary="15 parks found",
            result_highlights={"max_area_acres": 843},
        )

        summary = ctx.get_conversation_summary()

        assert "Show all parks" in summary
        assert "15 parks" in summary
        assert "Recent Conversation Context" in summary

    def test_get_conversation_summary_empty(self):
        """Empty session returns empty summary."""
        ctx = SessionContext(session_id="test-123")

        summary = ctx.get_conversation_summary()
        assert summary == ""


class TestSessionContextService:
    """Tests for SessionContextService."""

    @pytest.fixture
    def service(self):
        """Create a fresh service instance."""
        return SessionContextService()

    @pytest.fixture
    def sample_intent(self):
        """Sample QueryIntent for testing."""
        return QueryIntent(
            action="select",
            target_layer="geo_parks",
            columns=["*"],
            limit=100,
        )

    def test_get_context_creates_new(self, service):
        """Get context creates new session if not exists."""
        ctx = service.get_context("new-session")

        assert ctx.session_id == "new-session"
        assert len(ctx.history) == 0

    def test_get_context_returns_existing(self, service, sample_intent):
        """Get context returns existing session."""
        ctx1 = service.get_context("test-session")
        ctx1.add_query(
            natural_query="Query 1",
            query_intent=sample_intent,
            result_count=10,
        )

        ctx2 = service.get_context("test-session")

        assert ctx2 is ctx1
        assert len(ctx2.history) == 1

    def test_update_context(self, service, sample_intent):
        """Update context adds query to history."""
        service.update_context(
            session_id="test-session",
            natural_query="Show all parks",
            query_intent=sample_intent,
            result_count=15,
        )

        ctx = service.get_context("test-session")
        assert len(ctx.history) == 1
        assert ctx.history[0].natural_query == "Show all parks"

    def test_update_context_with_geojson(self, service, sample_intent):
        """Update context extracts highlights from GeoJSON."""
        geojson = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [0, 0]},
                    "properties": {"name": "Central Park", "area_acres": 843},
                },
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [1, 1]},
                    "properties": {"name": "Small Park", "area_acres": 10},
                },
            ],
        }

        service.update_context(
            session_id="test-session",
            natural_query="Show all parks",
            query_intent=sample_intent,
            result_count=2,
            geojson=geojson,
        )

        ctx = service.get_context("test-session")
        entry = ctx.history[0]

        assert entry.result_highlights.get("max_area_acres") == 843
        assert entry.result_highlights.get("max_area_acres_name") == "Central Park"

    def test_clear_context(self, service, sample_intent):
        """Clear context removes session."""
        service.update_context(
            session_id="test-session",
            natural_query="Query",
            query_intent=sample_intent,
            result_count=10,
        )

        service.clear_context("test-session")

        # Should create new empty session
        ctx = service.get_context("test-session")
        assert len(ctx.history) == 0

    def test_has_context(self, service, sample_intent):
        """Check if session has context."""
        assert not service.has_context("new-session")

        service.update_context(
            session_id="new-session",
            natural_query="Query",
            query_intent=sample_intent,
            result_count=10,
        )

        assert service.has_context("new-session")

    def test_expired_session_replaced(self, service, sample_intent):
        """Expired sessions are replaced with new ones."""
        service.update_context(
            session_id="test-session",
            natural_query="Old query",
            query_intent=sample_intent,
            result_count=10,
        )

        # Mock expiry
        ctx = service.get_context("test-session")
        ctx.last_accessed = time.time() - SESSION_TTL_SECONDS - 100

        # Getting context should create new session
        new_ctx = service.get_context("test-session")
        assert len(new_ctx.history) == 0


class TestSessionContextServiceHighlightExtraction:
    """Tests for highlight extraction from GeoJSON."""

    @pytest.fixture
    def service(self):
        """Create a fresh service instance."""
        return SessionContextService()

    def test_extract_numeric_highlights(self, service):
        """Extract max values from numeric columns."""
        geojson = {
            "type": "FeatureCollection",
            "features": [
                {"properties": {"rating": 4.5, "name": "Place A"}},
                {"properties": {"rating": 4.8, "name": "Place B"}},
                {"properties": {"rating": 4.2, "name": "Place C"}},
            ],
        }

        intent = QueryIntent(
            action="select", target_layer="geo_restaurants", columns=["*"], limit=100
        )

        highlights = service._extract_highlights(geojson, intent)

        assert highlights.get("max_rating") == 4.8
        assert highlights.get("max_rating_name") == "Place B"

    def test_extract_highlights_empty_geojson(self, service):
        """Handle empty GeoJSON."""
        intent = QueryIntent(
            action="select", target_layer="geo_parks", columns=["*"], limit=100
        )

        highlights = service._extract_highlights(None, intent)
        assert highlights == {}

        highlights = service._extract_highlights({"features": []}, intent)
        assert highlights == {}

    def test_extract_first_result_name(self, service):
        """Extract first result name."""
        geojson = {
            "type": "FeatureCollection",
            "features": [
                {"properties": {"name": "First Place"}},
                {"properties": {"name": "Second Place"}},
            ],
        }

        intent = QueryIntent(
            action="select", target_layer="geo_parks", columns=["*"], limit=100
        )

        highlights = service._extract_highlights(geojson, intent)
        assert highlights.get("first_result_name") == "First Place"


class TestSingleton:
    """Tests for singleton pattern."""

    def test_get_session_context_service_returns_same_instance(self):
        """Singleton should return the same instance."""
        service1 = get_session_context_service()
        service2 = get_session_context_service()

        assert service1 is service2
