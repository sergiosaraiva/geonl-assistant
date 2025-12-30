"""
Result Manager - Manages session-scoped temporary result layers.

For MVP, uses in-memory storage with automatic expiration.
Can be extended to use Redis for persistence in production.
"""
import json
import logging
import re
from collections import OrderedDict
from datetime import datetime, timedelta
from functools import lru_cache
from threading import Lock
from typing import Any
from uuid import uuid4

from app.schemas.operation import (
    OperationIntent,
    OperationType,
    SessionState,
    TemporaryLayer,
)

logger = logging.getLogger(__name__)


class InMemoryStore:
    """
    Thread-safe in-memory storage with TTL support.

    For MVP - can be replaced with Redis for production.
    """

    def __init__(self, max_size: int = 1000):
        self._store: OrderedDict[str, tuple[Any, datetime]] = OrderedDict()
        self._lock = Lock()
        self._max_size = max_size

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        """Store value with expiration."""
        with self._lock:
            expires_at = datetime.utcnow() + timedelta(seconds=ttl_seconds)
            self._store[key] = (value, expires_at)
            self._store.move_to_end(key)
            self._cleanup()

    def get(self, key: str) -> Any | None:
        """Get value if exists and not expired."""
        with self._lock:
            if key not in self._store:
                return None

            value, expires_at = self._store[key]
            if datetime.utcnow() > expires_at:
                del self._store[key]
                return None

            return value

    def delete(self, key: str) -> bool:
        """Delete a key."""
        with self._lock:
            if key in self._store:
                del self._store[key]
                return True
            return False

    def keys(self, pattern: str) -> list[str]:
        """Get keys matching glob pattern (simple * support)."""
        with self._lock:
            self._cleanup()
            regex = pattern.replace("*", ".*")
            return [k for k in self._store.keys() if re.match(regex, k)]

    def _cleanup(self) -> None:
        """Remove expired entries and enforce max size."""
        now = datetime.utcnow()
        expired = [k for k, (_, exp) in self._store.items() if now > exp]
        for k in expired:
            del self._store[k]

        # Remove oldest if over max size
        while len(self._store) > self._max_size:
            self._store.popitem(last=False)


class ResultManager:
    """
    Manages session-scoped temporary result layers.

    Features:
    - Store operation results with automatic expiration
    - Retrieve results by layer name or ID
    - List all layers in a session
    - Automatic cleanup of expired/excess layers
    """

    TEMP_LAYER_TTL = timedelta(hours=2)
    MAX_LAYERS_PER_SESSION = 10

    def __init__(self, store: InMemoryStore | None = None):
        """
        Initialize result manager.

        Args:
            store: Optional storage backend (creates in-memory if not provided)
        """
        self._store = store or InMemoryStore()

    def store_result(
        self,
        session_id: str,
        operation_id: str,
        intent: OperationIntent,
        geojson: dict,
    ) -> TemporaryLayer:
        """
        Store operation result as temporary layer.

        Args:
            session_id: The session ID
            operation_id: Unique operation ID
            intent: The operation intent that was executed
            geojson: The result GeoJSON FeatureCollection

        Returns:
            TemporaryLayer with metadata about the stored result
        """
        # Check and enforce session layer limit
        existing = self.get_session_layers(session_id)
        if len(existing) >= self.MAX_LAYERS_PER_SESSION:
            # Remove oldest layer
            oldest = existing[0]
            self.remove_layer(session_id, oldest.layer_id)
            logger.info(f"Removed oldest layer {oldest.name} to make room")

        # Create layer metadata
        now = datetime.utcnow()
        layer = TemporaryLayer(
            layer_id=operation_id,
            session_id=session_id,
            name=intent.output_name or f"{intent.operation.value}_result",
            created_at=now,
            expires_at=now + self.TEMP_LAYER_TTL,
            operation_type=intent.operation,
            source_query=intent.model_dump_json(),
            feature_count=len(geojson.get("features", [])),
            geometry_type=self._detect_geometry_type(geojson),
            bbox=self._calculate_bbox(geojson),
            properties=self._extract_properties(geojson),
        )

        # Store GeoJSON
        ttl_seconds = int(self.TEMP_LAYER_TTL.total_seconds())
        geojson_key = f"temp_layer:{session_id}:{operation_id}"
        self._store.set(geojson_key, json.dumps(geojson), ttl_seconds)

        # Store metadata
        meta_key = f"temp_layer_meta:{session_id}:{operation_id}"
        self._store.set(meta_key, layer.model_dump_json(), ttl_seconds)

        logger.info(
            f"Stored temp layer '{layer.name}' with {layer.feature_count} features"
        )

        return layer

    def get_layer_geojson(
        self,
        session_id: str,
        layer_id: str,
    ) -> dict | None:
        """
        Retrieve temporary layer GeoJSON.

        Args:
            session_id: The session ID
            layer_id: The layer ID

        Returns:
            GeoJSON dict or None if not found/expired
        """
        cache_key = f"temp_layer:{session_id}:{layer_id}"
        data = self._store.get(cache_key)

        if data:
            return json.loads(data)
        return None

    def get_layer_by_name(
        self,
        session_id: str,
        layer_name: str,
    ) -> TemporaryLayer | None:
        """
        Find a temporary layer by name.

        Args:
            session_id: The session ID
            layer_name: The layer name (without $ prefix)

        Returns:
            TemporaryLayer or None if not found
        """
        # Remove $ prefix if present
        name = layer_name.lstrip("$")

        layers = self.get_session_layers(session_id)
        for layer in layers:
            if layer.name == name:
                return layer
        return None

    def get_layer_geojson_by_name(
        self,
        session_id: str,
        layer_name: str,
    ) -> dict | None:
        """
        Get layer GeoJSON by name.

        Args:
            session_id: The session ID
            layer_name: The layer name

        Returns:
            GeoJSON dict or None
        """
        layer = self.get_layer_by_name(session_id, layer_name)
        if layer:
            return self.get_layer_geojson(session_id, layer.layer_id)
        return None

    def get_session_layers(
        self,
        session_id: str,
    ) -> list[TemporaryLayer]:
        """
        Get all temporary layers for a session.

        Args:
            session_id: The session ID

        Returns:
            List of TemporaryLayer sorted by creation time (oldest first)
        """
        pattern = f"temp_layer_meta:{session_id}:*"
        keys = self._store.keys(pattern)

        layers = []
        for key in keys:
            data = self._store.get(key)
            if data:
                layer = TemporaryLayer.model_validate_json(data)
                layers.append(layer)

        return sorted(layers, key=lambda x: x.created_at)

    def get_session_state(self, session_id: str) -> SessionState:
        """
        Get full session state including all temporary layers.

        Args:
            session_id: The session ID

        Returns:
            SessionState object
        """
        layers = self.get_session_layers(session_id)
        return SessionState(
            session_id=session_id,
            temporary_layers=layers,
            max_temp_layers=self.MAX_LAYERS_PER_SESSION,
        )

    def remove_layer(self, session_id: str, layer_id: str) -> bool:
        """
        Remove a temporary layer.

        Args:
            session_id: The session ID
            layer_id: The layer ID

        Returns:
            True if removed, False if not found
        """
        geojson_key = f"temp_layer:{session_id}:{layer_id}"
        meta_key = f"temp_layer_meta:{session_id}:{layer_id}"

        deleted = self._store.delete(geojson_key)
        self._store.delete(meta_key)

        if deleted:
            logger.info(f"Removed temp layer {layer_id}")

        return deleted

    def clear_session(self, session_id: str) -> int:
        """
        Clear all temporary layers for a session.

        Args:
            session_id: The session ID

        Returns:
            Number of layers removed
        """
        layers = self.get_session_layers(session_id)
        for layer in layers:
            self.remove_layer(session_id, layer.layer_id)

        logger.info(f"Cleared {len(layers)} layers from session {session_id}")
        return len(layers)

    def _detect_geometry_type(self, geojson: dict) -> str:
        """Detect primary geometry type in FeatureCollection."""
        features = geojson.get("features", [])
        if not features:
            return "Unknown"

        types: set[str] = set()
        for f in features[:100]:  # Sample first 100
            geom = f.get("geometry")
            if geom:
                geom_type = geom.get("type")
                if geom_type:
                    types.add(geom_type)

        if len(types) == 1:
            return types.pop()
        elif len(types) > 1:
            return "Mixed"
        return "Unknown"

    def _calculate_bbox(self, geojson: dict) -> list[float]:
        """
        Calculate bounding box for GeoJSON.

        Returns [minx, miny, maxx, maxy] or [0,0,0,0] if empty.
        """
        features = geojson.get("features", [])
        if not features:
            return [0.0, 0.0, 0.0, 0.0]

        min_x = float("inf")
        min_y = float("inf")
        max_x = float("-inf")
        max_y = float("-inf")

        for feature in features:
            geom = feature.get("geometry")
            if not geom:
                continue

            coords = self._extract_all_coords(geom)
            for x, y in coords:
                min_x = min(min_x, x)
                min_y = min(min_y, y)
                max_x = max(max_x, x)
                max_y = max(max_y, y)

        if min_x == float("inf"):
            return [0.0, 0.0, 0.0, 0.0]

        return [min_x, min_y, max_x, max_y]

    def _extract_all_coords(self, geometry: dict) -> list[tuple[float, float]]:
        """Recursively extract all coordinates from a geometry."""
        coords: list[tuple[float, float]] = []
        geom_type = geometry.get("type", "")
        raw_coords = geometry.get("coordinates", [])

        if geom_type == "Point":
            if len(raw_coords) >= 2:
                coords.append((raw_coords[0], raw_coords[1]))

        elif geom_type == "LineString":
            for c in raw_coords:
                if len(c) >= 2:
                    coords.append((c[0], c[1]))

        elif geom_type == "Polygon":
            for ring in raw_coords:
                for c in ring:
                    if len(c) >= 2:
                        coords.append((c[0], c[1]))

        elif geom_type == "MultiPoint":
            for c in raw_coords:
                if len(c) >= 2:
                    coords.append((c[0], c[1]))

        elif geom_type == "MultiLineString":
            for line in raw_coords:
                for c in line:
                    if len(c) >= 2:
                        coords.append((c[0], c[1]))

        elif geom_type == "MultiPolygon":
            for polygon in raw_coords:
                for ring in polygon:
                    for c in ring:
                        if len(c) >= 2:
                            coords.append((c[0], c[1]))

        elif geom_type == "GeometryCollection":
            for geom in geometry.get("geometries", []):
                coords.extend(self._extract_all_coords(geom))

        return coords

    def _extract_properties(self, geojson: dict) -> list[str]:
        """Extract property column names from sample of features."""
        features = geojson.get("features", [])
        if not features:
            return []

        props: set[str] = set()
        for f in features[:10]:  # Sample first 10
            feature_props = f.get("properties", {})
            if feature_props:
                props.update(feature_props.keys())

        return sorted(props)


# Global instance (can be replaced for testing)
_result_manager_instance: ResultManager | None = None
_result_manager_lock = Lock()


def get_result_manager() -> ResultManager:
    """Get or create the ResultManager singleton."""
    global _result_manager_instance

    if _result_manager_instance is None:
        with _result_manager_lock:
            if _result_manager_instance is None:
                _result_manager_instance = ResultManager()

    return _result_manager_instance


def set_result_manager(manager: ResultManager) -> None:
    """Set the ResultManager instance (for testing)."""
    global _result_manager_instance
    _result_manager_instance = manager
