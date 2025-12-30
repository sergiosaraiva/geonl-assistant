"""
Session Context Service - Manages conversation context for follow-up queries.

Enables natural conversations like:
- "Show me all parks" → "Which ones are larger than 10 acres?" → "Show me restaurants near the largest one"
"""
import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Any

from app.schemas.query import QueryIntent

logger = logging.getLogger(__name__)

# Session TTL in seconds (30 minutes)
SESSION_TTL_SECONDS = 30 * 60

# Maximum history entries per session
MAX_HISTORY_ENTRIES = 10


@dataclass
class QueryHistoryEntry:
    """A single entry in the conversation history."""

    natural_query: str
    query_intent: QueryIntent
    result_count: int
    target_layer: str
    timestamp: float = field(default_factory=time.time)

    # Summary of results for context (e.g., "15 parks in Manhattan")
    result_summary: str | None = None

    # Key properties from the results (for reference resolution)
    # e.g., {"max_area": 843, "max_name": "Central Park"}
    result_highlights: dict[str, Any] = field(default_factory=dict)


@dataclass
class SessionContext:
    """Context for a user session."""

    session_id: str
    created_at: float = field(default_factory=time.time)
    last_accessed: float = field(default_factory=time.time)

    # Conversation history (most recent last)
    history: list[QueryHistoryEntry] = field(default_factory=list)

    def is_expired(self) -> bool:
        """Check if session has expired."""
        return (time.time() - self.last_accessed) > SESSION_TTL_SECONDS

    def touch(self) -> None:
        """Update last accessed time."""
        self.last_accessed = time.time()

    def add_query(
        self,
        natural_query: str,
        query_intent: QueryIntent,
        result_count: int,
        result_summary: str | None = None,
        result_highlights: dict[str, Any] | None = None,
    ) -> None:
        """Add a query to the conversation history."""
        entry = QueryHistoryEntry(
            natural_query=natural_query,
            query_intent=query_intent,
            result_count=result_count,
            target_layer=query_intent.target_layer,
            result_summary=result_summary,
            result_highlights=result_highlights or {},
        )
        self.history.append(entry)

        # Trim old entries
        if len(self.history) > MAX_HISTORY_ENTRIES:
            self.history = self.history[-MAX_HISTORY_ENTRIES:]

        self.touch()

    def get_last_query(self) -> QueryHistoryEntry | None:
        """Get the most recent query."""
        return self.history[-1] if self.history else None

    def get_last_layer(self) -> str | None:
        """Get the target layer from the last query."""
        last = self.get_last_query()
        return last.target_layer if last else None

    def get_last_intent(self) -> QueryIntent | None:
        """Get the QueryIntent from the last query."""
        last = self.get_last_query()
        return last.query_intent if last else None

    def get_conversation_summary(self, max_entries: int = 3) -> str:
        """
        Get a summary of recent conversation for LLM context.

        Returns a formatted string suitable for including in prompts.
        """
        if not self.history:
            return ""

        recent = self.history[-max_entries:]
        lines = ["## Recent Conversation Context", ""]

        for i, entry in enumerate(recent, 1):
            layer_name = entry.target_layer.replace("geo_", "")
            lines.append(f"{i}. User asked: \"{entry.natural_query}\"")
            lines.append(f"   - Found {entry.result_count} {layer_name}")
            if entry.result_summary:
                lines.append(f"   - {entry.result_summary}")
            if entry.result_highlights:
                highlights = ", ".join(
                    f"{k}: {v}" for k, v in entry.result_highlights.items()
                )
                lines.append(f"   - Key data: {highlights}")
            lines.append("")

        return "\n".join(lines)


class SessionContextService:
    """
    Service for managing session contexts.

    Thread-safe with automatic cleanup of expired sessions.
    """

    def __init__(self):
        self._sessions: dict[str, SessionContext] = {}
        self._lock = threading.Lock()
        self._last_cleanup = time.time()

    def get_context(self, session_id: str) -> SessionContext:
        """
        Get or create a session context.

        Args:
            session_id: Unique session identifier

        Returns:
            SessionContext for the session
        """
        self._maybe_cleanup()

        with self._lock:
            if session_id not in self._sessions:
                self._sessions[session_id] = SessionContext(session_id=session_id)
                logger.debug(f"Created new session context: {session_id}")
            else:
                context = self._sessions[session_id]
                if context.is_expired():
                    # Replace expired session
                    self._sessions[session_id] = SessionContext(session_id=session_id)
                    logger.debug(f"Replaced expired session: {session_id}")
                else:
                    context.touch()

            return self._sessions[session_id]

    def update_context(
        self,
        session_id: str,
        natural_query: str,
        query_intent: QueryIntent,
        result_count: int,
        geojson: dict[str, Any] | None = None,
    ) -> None:
        """
        Update session context with a new query result.

        Args:
            session_id: Session identifier
            natural_query: The user's query
            query_intent: Parsed query intent
            result_count: Number of results
            geojson: Optional GeoJSON results for highlight extraction
        """
        context = self.get_context(session_id)

        # Extract highlights from results
        highlights = self._extract_highlights(geojson, query_intent)

        # Generate result summary
        summary = self._generate_summary(query_intent, result_count, highlights)

        context.add_query(
            natural_query=natural_query,
            query_intent=query_intent,
            result_count=result_count,
            result_summary=summary,
            result_highlights=highlights,
        )

        logger.debug(
            f"Updated session {session_id}: {result_count} results, "
            f"history length={len(context.history)}"
        )

    def clear_context(self, session_id: str) -> None:
        """Clear a session context."""
        with self._lock:
            if session_id in self._sessions:
                del self._sessions[session_id]
                logger.debug(f"Cleared session: {session_id}")

    def has_context(self, session_id: str) -> bool:
        """Check if a session has existing context."""
        with self._lock:
            if session_id not in self._sessions:
                return False
            context = self._sessions[session_id]
            return not context.is_expired() and len(context.history) > 0

    def _extract_highlights(
        self,
        geojson: dict[str, Any] | None,
        intent: QueryIntent,
    ) -> dict[str, Any]:
        """Extract key highlights from query results."""
        if not geojson or "features" not in geojson:
            return {}

        features = geojson.get("features", [])
        if not features:
            return {}

        highlights: dict[str, Any] = {}

        # Get all properties from features
        all_props = [f.get("properties", {}) for f in features if f.get("properties")]
        if not all_props:
            return {}

        # Find numeric columns and their max/min
        numeric_cols = ["area_acres", "rating", "beds", "population", "area"]
        for col in numeric_cols:
            values = [p.get(col) for p in all_props if p.get(col) is not None]
            if values:
                try:
                    numeric_values = [float(v) for v in values]
                    max_val = max(numeric_values)
                    max_idx = numeric_values.index(max_val)

                    # Store max value and the name of the item with max
                    highlights[f"max_{col}"] = max_val
                    max_name = all_props[max_idx].get("name")
                    if max_name:
                        highlights[f"max_{col}_name"] = max_name
                except (ValueError, TypeError):
                    pass

        # Store the first result's name for reference
        if all_props and all_props[0].get("name"):
            highlights["first_result_name"] = all_props[0]["name"]

        return highlights

    def _generate_summary(
        self,
        intent: QueryIntent,
        result_count: int,
        highlights: dict[str, Any],
    ) -> str:
        """Generate a brief summary of the results."""
        layer_name = intent.target_layer.replace("geo_", "")
        parts = [f"{result_count} {layer_name}"]

        # Add filter context
        if intent.filters:
            filter_descs = []
            for f in intent.filters:
                filter_descs.append(f"{f.column} {f.operator} {f.value}")
            if filter_descs:
                parts.append(f"filtered by {', '.join(filter_descs)}")

        # Add spatial context
        if intent.spatial_relation:
            sr = intent.spatial_relation
            ref_layer = sr.reference_layer.replace("geo_", "")
            if sr.distance_meters:
                parts.append(f"within {sr.distance_meters}m of {ref_layer}")
            else:
                parts.append(f"{sr.predicate} {ref_layer}")

        return " ".join(parts)

    def _maybe_cleanup(self) -> None:
        """Periodically clean up expired sessions."""
        # Only cleanup every 5 minutes
        if (time.time() - self._last_cleanup) < 300:
            return

        with self._lock:
            self._last_cleanup = time.time()
            expired = [
                sid for sid, ctx in self._sessions.items() if ctx.is_expired()
            ]
            for sid in expired:
                del self._sessions[sid]

            if expired:
                logger.info(f"Cleaned up {len(expired)} expired sessions")


# Singleton instance
_session_context_service: SessionContextService | None = None


def get_session_context_service() -> SessionContextService:
    """Get the session context service singleton."""
    global _session_context_service
    if _session_context_service is None:
        _session_context_service = SessionContextService()
    return _session_context_service
