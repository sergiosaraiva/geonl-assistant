"""
Unit tests for ResultManager.

Tests:
- Store and retrieve operation results
- Session layer limits
- Automatic expiration
- Bounding box calculation
- Geometry type detection
"""
import time
import importlib.util
from pathlib import Path

import pytest

# Direct imports to avoid service __init__.py chain
backend_path = Path(__file__).parent.parent.parent.parent

# Import schemas normally
from app.schemas.operation import (
    BufferParameters,
    Distance,
    DistanceUnit,
    OperationIntent,
    OperationType,
)

# Import result_manager module directly
spec = importlib.util.spec_from_file_location(
    "result_manager_direct",
    backend_path / "app" / "services" / "gis" / "result_manager.py"
)
result_manager_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(result_manager_module)

ResultManager = result_manager_module.ResultManager
InMemoryStore = result_manager_module.InMemoryStore


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def store():
    """Create fresh in-memory store."""
    return InMemoryStore()


@pytest.fixture
def manager(store):
    """Create result manager with test store."""
    return ResultManager(store=store)


@pytest.fixture
def sample_geojson():
    """Sample GeoJSON FeatureCollection."""
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[
                        [-74.0, 40.7],
                        [-74.0, 40.8],
                        [-73.9, 40.8],
                        [-73.9, 40.7],
                        [-74.0, 40.7]
                    ]]
                },
                "properties": {
                    "id": 1,
                    "name": "Test Feature",
                    "buffer_distance_m": 500
                }
            },
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[
                        [-74.1, 40.6],
                        [-74.1, 40.7],
                        [-74.0, 40.7],
                        [-74.0, 40.6],
                        [-74.1, 40.6]
                    ]]
                },
                "properties": {
                    "id": 2,
                    "name": "Another Feature",
                    "buffer_distance_m": 500
                }
            }
        ]
    }


@pytest.fixture
def sample_intent():
    """Sample operation intent."""
    return OperationIntent(
        operation=OperationType.BUFFER,
        source_layer="hospitals",
        parameters=BufferParameters(
            distance=Distance(value=500, unit=DistanceUnit.METERS)
        ),
        output_name="hospital_buffers"
    )


# =============================================================================
# Store Tests
# =============================================================================

class TestInMemoryStore:
    """Tests for InMemoryStore."""

    def test_set_and_get(self, store):
        """Basic set and get."""
        store.set("key1", "value1", ttl_seconds=3600)
        assert store.get("key1") == "value1"

    def test_get_nonexistent(self, store):
        """Get returns None for nonexistent key."""
        assert store.get("nonexistent") is None

    def test_delete(self, store):
        """Delete removes key."""
        store.set("key1", "value1", ttl_seconds=3600)
        assert store.delete("key1") is True
        assert store.get("key1") is None

    def test_delete_nonexistent(self, store):
        """Delete returns False for nonexistent key."""
        assert store.delete("nonexistent") is False

    def test_keys_pattern(self, store):
        """Keys with pattern matching."""
        store.set("prefix:a:1", "v1", ttl_seconds=3600)
        store.set("prefix:a:2", "v2", ttl_seconds=3600)
        store.set("prefix:b:1", "v3", ttl_seconds=3600)
        store.set("other:x", "v4", ttl_seconds=3600)

        keys = store.keys("prefix:a:*")
        assert set(keys) == {"prefix:a:1", "prefix:a:2"}

    def test_expiration(self, store):
        """Expired keys return None."""
        store.set("shortlived", "value", ttl_seconds=1)
        assert store.get("shortlived") == "value"

        time.sleep(1.1)  # Wait for expiration

        assert store.get("shortlived") is None


# =============================================================================
# Result Manager Tests
# =============================================================================

class TestResultManager:
    """Tests for ResultManager."""

    def test_store_result(self, manager, sample_intent, sample_geojson):
        """Store operation result."""
        layer = manager.store_result(
            session_id="session_123",
            operation_id="op_456",
            intent=sample_intent,
            geojson=sample_geojson
        )

        assert layer.layer_id == "op_456"
        assert layer.session_id == "session_123"
        assert layer.name == "hospital_buffers"
        assert layer.feature_count == 2
        assert layer.operation_type == OperationType.BUFFER

    def test_get_layer_geojson(self, manager, sample_intent, sample_geojson):
        """Retrieve stored GeoJSON."""
        manager.store_result(
            session_id="session_123",
            operation_id="op_456",
            intent=sample_intent,
            geojson=sample_geojson
        )

        retrieved = manager.get_layer_geojson("session_123", "op_456")
        assert retrieved == sample_geojson

    def test_get_layer_by_name(self, manager, sample_intent, sample_geojson):
        """Find layer by name."""
        manager.store_result(
            session_id="session_123",
            operation_id="op_456",
            intent=sample_intent,
            geojson=sample_geojson
        )

        layer = manager.get_layer_by_name("session_123", "hospital_buffers")
        assert layer is not None
        assert layer.layer_id == "op_456"

        # With $ prefix
        layer2 = manager.get_layer_by_name("session_123", "$hospital_buffers")
        assert layer2 is not None

    def test_get_session_layers(self, manager, sample_intent, sample_geojson):
        """List all layers in session."""
        # Store multiple layers
        intent1 = sample_intent.model_copy(update={"output_name": "layer1"})
        intent2 = sample_intent.model_copy(update={"output_name": "layer2"})

        manager.store_result("session_123", "op_1", intent1, sample_geojson)
        manager.store_result("session_123", "op_2", intent2, sample_geojson)

        layers = manager.get_session_layers("session_123")
        assert len(layers) == 2
        names = [l.name for l in layers]
        assert "layer1" in names
        assert "layer2" in names

    def test_session_layer_limit(self, manager, sample_intent, sample_geojson):
        """Enforce max layers per session."""
        # Reduce limit for testing
        manager.MAX_LAYERS_PER_SESSION = 3

        for i in range(5):
            intent = sample_intent.model_copy(update={"output_name": f"layer_{i}"})
            manager.store_result("session_123", f"op_{i}", intent, sample_geojson)

        layers = manager.get_session_layers("session_123")
        assert len(layers) == 3

        # Oldest layers should be removed
        names = [l.name for l in layers]
        assert "layer_0" not in names  # Oldest removed
        assert "layer_1" not in names  # Second oldest removed
        assert "layer_4" in names  # Newest should exist

    def test_remove_layer(self, manager, sample_intent, sample_geojson):
        """Remove a specific layer."""
        manager.store_result("session_123", "op_456", sample_intent, sample_geojson)

        assert manager.remove_layer("session_123", "op_456") is True
        assert manager.get_layer_geojson("session_123", "op_456") is None

    def test_clear_session(self, manager, sample_intent, sample_geojson):
        """Clear all session layers."""
        for i in range(3):
            intent = sample_intent.model_copy(update={"output_name": f"layer_{i}"})
            manager.store_result("session_123", f"op_{i}", intent, sample_geojson)

        count = manager.clear_session("session_123")
        assert count == 3

        layers = manager.get_session_layers("session_123")
        assert len(layers) == 0


# =============================================================================
# Geometry Detection Tests
# =============================================================================

class TestGeometryDetection:
    """Tests for geometry type detection."""

    def test_detect_polygon(self, manager):
        """Detect Polygon geometry type."""
        geojson = {
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[-74, 40], [-74, 41], [-73, 40], [-74, 40]]]
                },
                "properties": {}
            }]
        }
        assert manager._detect_geometry_type(geojson) == "Polygon"

    def test_detect_point(self, manager):
        """Detect Point geometry type."""
        geojson = {
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [-74, 40]},
                "properties": {}
            }]
        }
        assert manager._detect_geometry_type(geojson) == "Point"

    def test_detect_mixed(self, manager):
        """Detect mixed geometry types."""
        geojson = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [-74, 40]},
                    "properties": {}
                },
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[[-74, 40], [-74, 41], [-73, 40], [-74, 40]]]
                    },
                    "properties": {}
                }
            ]
        }
        assert manager._detect_geometry_type(geojson) == "Mixed"

    def test_detect_empty(self, manager):
        """Handle empty FeatureCollection."""
        geojson = {"type": "FeatureCollection", "features": []}
        assert manager._detect_geometry_type(geojson) == "Unknown"


# =============================================================================
# Bounding Box Tests
# =============================================================================

class TestBoundingBox:
    """Tests for bounding box calculation."""

    def test_bbox_polygon(self, manager):
        """Calculate bbox for polygon."""
        geojson = {
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[
                        [-74.0, 40.7],
                        [-74.0, 40.8],
                        [-73.9, 40.8],
                        [-73.9, 40.7],
                        [-74.0, 40.7]
                    ]]
                },
                "properties": {}
            }]
        }
        bbox = manager._calculate_bbox(geojson)
        assert bbox == pytest.approx([-74.0, 40.7, -73.9, 40.8])

    def test_bbox_multiple_features(self, manager, sample_geojson):
        """Calculate bbox spanning multiple features."""
        bbox = manager._calculate_bbox(sample_geojson)
        # From sample_geojson: ranges from -74.1 to -73.9 (x) and 40.6 to 40.8 (y)
        assert bbox[0] == pytest.approx(-74.1)  # minx
        assert bbox[1] == pytest.approx(40.6)   # miny
        assert bbox[2] == pytest.approx(-73.9)  # maxx
        assert bbox[3] == pytest.approx(40.8)   # maxy

    def test_bbox_empty(self, manager):
        """Handle empty FeatureCollection."""
        geojson = {"type": "FeatureCollection", "features": []}
        bbox = manager._calculate_bbox(geojson)
        assert bbox == [0.0, 0.0, 0.0, 0.0]


# =============================================================================
# Property Extraction Tests
# =============================================================================

class TestPropertyExtraction:
    """Tests for property extraction."""

    def test_extract_properties(self, manager, sample_geojson):
        """Extract property names from features."""
        props = manager._extract_properties(sample_geojson)
        assert "id" in props
        assert "name" in props
        assert "buffer_distance_m" in props

    def test_extract_empty(self, manager):
        """Handle empty FeatureCollection."""
        geojson = {"type": "FeatureCollection", "features": []}
        props = manager._extract_properties(geojson)
        assert props == []
