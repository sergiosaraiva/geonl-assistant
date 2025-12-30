"""
Unit tests for OperationSQLBuilder.

Tests SQL generation for:
- Buffer operations (individual and dissolved)
- Union operations (full and grouped)
- Intersection operations
- Centroid operations
- Area calculations
- Length calculations
- Dissolve operations
- Clip operations
- Difference operations
- Convex hull operations
"""
import pytest

# Skip if dependencies aren't available
pytest.importorskip("sqlparse")

from app.schemas.operation import (
    Aggregation,
    AggregateFunction,
    AreaParameters,
    AreaUnit,
    BufferParameters,
    ClipParameters,
    ConvexHullParameters,
    DifferenceParameters,
    DissolveParameters,
    Distance,
    DistanceUnit,
    IntersectionParameters,
    LengthParameters,
    LengthUnit,
    OperationFilter,
    OperationIntent,
    OperationType,
    UnionParameters,
)
from app.services.gis.operation_builder import OperationSQLBuilder
from app.services.gis.security import OperationSecurityGuard


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def security_guard():
    """Create security guard."""
    return OperationSecurityGuard()


@pytest.fixture
def builder(security_guard):
    """Create operation builder with security guard."""
    return OperationSQLBuilder(security_guard)


# =============================================================================
# Buffer Operation Tests
# =============================================================================

class TestBufferOperation:
    """Tests for buffer SQL generation."""

    def test_simple_buffer(self, builder):
        """Generate simple buffer SQL."""
        intent = OperationIntent(
            operation=OperationType.BUFFER,
            source_layer="hospitals",
            parameters=BufferParameters(
                distance=Distance(value=500, unit=DistanceUnit.METERS)
            )
        )
        sql, params = builder.build(intent)

        assert "ST_Buffer" in sql
        assert "geo_hospitals" in sql
        assert "geometry" in sql
        assert "LIMIT" in sql
        assert params["distance_m"] == 500

    def test_buffer_with_kilometers(self, builder):
        """Buffer with kilometer distance."""
        intent = OperationIntent(
            operation=OperationType.BUFFER,
            source_layer="parks",
            parameters=BufferParameters(
                distance=Distance(value=1, unit=DistanceUnit.KILOMETERS)
            )
        )
        sql, params = builder.build(intent)

        assert params["distance_m"] == 1000

    def test_buffer_dissolved(self, builder):
        """Dissolved buffer SQL."""
        intent = OperationIntent(
            operation=OperationType.BUFFER,
            source_layer="hospitals",
            parameters=BufferParameters(
                distance=Distance(value=1, unit=DistanceUnit.MILES),
                dissolve=True
            )
        )
        sql, params = builder.build(intent)

        assert "ST_Union" in sql
        assert "ST_Buffer" in sql
        assert params["distance_m"] == pytest.approx(1609.34)

    def test_buffer_with_filter(self, builder):
        """Buffer with source filter."""
        intent = OperationIntent(
            operation=OperationType.BUFFER,
            source_layer="hospitals",
            source_filter=OperationFilter(
                column="hospital_type",
                operator="=",
                value="Emergency"
            ),
            parameters=BufferParameters(
                distance=Distance(value=500, unit=DistanceUnit.METERS)
            )
        )
        sql, params = builder.build(intent)

        assert "WHERE" in sql
        assert "hospital_type" in sql


# =============================================================================
# Union Operation Tests
# =============================================================================

class TestUnionOperation:
    """Tests for union SQL generation."""

    def test_full_union(self, builder):
        """Union all features."""
        intent = OperationIntent(
            operation=OperationType.UNION,
            source_layer="flood_zones",
        )
        sql, params = builder.build(intent)

        assert "ST_Union" in sql
        assert "geo_flood_zones" in sql
        assert "feature_count" in sql

    def test_grouped_union(self, builder):
        """Union with grouping."""
        intent = OperationIntent(
            operation=OperationType.UNION,
            source_layer="parks",
            parameters=UnionParameters(group_by="park_type")
        )
        sql, params = builder.build(intent)

        assert "ST_Union" in sql
        assert "GROUP BY" in sql
        assert "park_type" in sql


# =============================================================================
# Intersection Operation Tests
# =============================================================================

class TestIntersectionOperation:
    """Tests for intersection SQL generation."""

    def test_basic_intersection(self, builder):
        """Intersection between two layers."""
        intent = OperationIntent(
            operation=OperationType.INTERSECTION,
            source_layer="parks",
            parameters=IntersectionParameters(
                target_layer="flood_zones"
            )
        )
        sql, params = builder.build(intent)

        assert "ST_Intersection" in sql
        assert "ST_Intersects" in sql
        assert "geo_parks" in sql
        assert "geo_flood_zones" in sql
        assert "intersection_area_sqm" in sql

    def test_intersection_with_filters(self, builder):
        """Intersection with filters on both layers."""
        intent = OperationIntent(
            operation=OperationType.INTERSECTION,
            source_layer="parks",
            source_filter=OperationFilter(
                column="park_type",
                operator="=",
                value="National"
            ),
            parameters=IntersectionParameters(
                target_layer="flood_zones",
                target_filter=OperationFilter(
                    column="risk_level",
                    operator="=",
                    value="High"
                )
            )
        )
        sql, params = builder.build(intent)

        assert "park_type" in sql
        assert "risk_level" in sql


# =============================================================================
# Centroid Operation Tests
# =============================================================================

class TestCentroidOperation:
    """Tests for centroid SQL generation."""

    def test_simple_centroid(self, builder):
        """Generate centroids."""
        intent = OperationIntent(
            operation=OperationType.CENTROID,
            source_layer="districts"
        )
        sql, params = builder.build(intent)

        assert "ST_Centroid" in sql
        assert "geo_districts" in sql
        assert "geometry" in sql


# =============================================================================
# Area Operation Tests
# =============================================================================

class TestAreaOperation:
    """Tests for area calculation SQL generation."""

    def test_per_feature_area(self, builder):
        """Per-feature area calculation."""
        intent = OperationIntent(
            operation=OperationType.AREA,
            source_layer="parks",
            parameters=AreaParameters(unit=AreaUnit.ACRES)
        )
        sql, params = builder.build(intent)

        assert "ST_Area" in sql
        assert "ORDER BY area DESC" in sql
        assert params["conversion"] == pytest.approx(0.000247105)

    def test_aggregate_area(self, builder):
        """Total area calculation."""
        intent = OperationIntent(
            operation=OperationType.AREA,
            source_layer="parks",
            parameters=AreaParameters(
                unit=AreaUnit.SQUARE_KILOMETERS,
                aggregate=True
            )
        )
        sql, params = builder.build(intent)

        assert "SUM(ST_Area" in sql
        assert "total_area" in sql
        assert params["conversion"] == pytest.approx(1e-6)


# =============================================================================
# Length Operation Tests
# =============================================================================

class TestLengthOperation:
    """Tests for length calculation SQL generation."""

    def test_per_feature_length(self, builder):
        """Per-feature length calculation."""
        intent = OperationIntent(
            operation=OperationType.LENGTH,
            source_layer="districts",  # Using districts as it's an allowed layer
            parameters=LengthParameters(unit=LengthUnit.KILOMETERS)
        )
        sql, params = builder.build(intent)

        assert "ST_Length" in sql
        assert params["conversion"] == pytest.approx(0.001)

    def test_aggregate_length(self, builder):
        """Total length calculation."""
        intent = OperationIntent(
            operation=OperationType.LENGTH,
            source_layer="districts",
            parameters=LengthParameters(
                unit=LengthUnit.MILES,
                aggregate=True
            )
        )
        sql, params = builder.build(intent)

        assert "SUM(ST_Length" in sql
        assert "total_length" in sql


# =============================================================================
# Dissolve Operation Tests
# =============================================================================

class TestDissolveOperation:
    """Tests for dissolve SQL generation."""

    def test_basic_dissolve(self, builder):
        """Dissolve by attribute."""
        intent = OperationIntent(
            operation=OperationType.DISSOLVE,
            source_layer="districts",
            parameters=DissolveParameters(group_by="district_type")
        )
        sql, params = builder.build(intent)

        assert "ST_Union" in sql
        assert "GROUP BY" in sql
        assert "district_type" in sql

    def test_dissolve_with_aggregations(self, builder):
        """Dissolve with aggregation functions."""
        intent = OperationIntent(
            operation=OperationType.DISSOLVE,
            source_layer="districts",
            parameters=DissolveParameters(
                group_by="district_type",
                aggregations=[
                    Aggregation(
                        column="population",
                        function=AggregateFunction.SUM,
                        alias="total_pop"
                    ),
                    Aggregation(
                        column="id",
                        function=AggregateFunction.COUNT
                    )
                ]
            )
        )
        sql, params = builder.build(intent)

        assert "SUM(population) as total_pop" in sql
        assert "COUNT(id)" in sql


# =============================================================================
# Clip Operation Tests
# =============================================================================

class TestClipOperation:
    """Tests for clip SQL generation."""

    def test_basic_clip(self, builder):
        """Clip to boundary."""
        intent = OperationIntent(
            operation=OperationType.CLIP,
            source_layer="restaurants",
            parameters=ClipParameters(clip_layer="districts")
        )
        sql, params = builder.build(intent)

        assert "ST_Intersection" in sql
        assert "geo_restaurants" in sql
        assert "geo_districts" in sql

    def test_clip_with_filter(self, builder):
        """Clip with clip layer filter."""
        intent = OperationIntent(
            operation=OperationType.CLIP,
            source_layer="restaurants",
            parameters=ClipParameters(
                clip_layer="districts",
                clip_filter=OperationFilter(
                    column="name",
                    operator="ILIKE",
                    value="downtown"
                )
            )
        )
        sql, params = builder.build(intent)

        assert "name" in sql
        assert "ILIKE" in sql


# =============================================================================
# Difference Operation Tests
# =============================================================================

class TestDifferenceOperation:
    """Tests for difference SQL generation."""

    def test_basic_difference(self, builder):
        """Subtract geometries."""
        intent = OperationIntent(
            operation=OperationType.DIFFERENCE,
            source_layer="parks",
            parameters=DifferenceParameters(subtract_layer="flood_zones")
        )
        sql, params = builder.build(intent)

        assert "ST_Difference" in sql
        assert "geo_parks" in sql
        assert "geo_flood_zones" in sql


# =============================================================================
# Convex Hull Operation Tests
# =============================================================================

class TestConvexHullOperation:
    """Tests for convex hull SQL generation."""

    def test_per_feature_hull(self, builder):
        """Per-feature convex hull."""
        intent = OperationIntent(
            operation=OperationType.CONVEX_HULL,
            source_layer="parks"
        )
        sql, params = builder.build(intent)

        assert "ST_ConvexHull" in sql
        assert "geo_parks" in sql

    def test_aggregate_hull(self, builder):
        """Single convex hull from all features."""
        intent = OperationIntent(
            operation=OperationType.CONVEX_HULL,
            source_layer="parks",
            parameters=ConvexHullParameters(aggregate=True)
        )
        sql, params = builder.build(intent)

        assert "ST_ConvexHull" in sql
        assert "ST_Collect" in sql


# =============================================================================
# Security Tests
# =============================================================================

class TestOperationBuilderSecurity:
    """Tests for security validation in SQL generation."""

    def test_invalid_layer_rejected(self, builder):
        """Invalid layer should be rejected."""
        from app.services.gis.security import SecurityError

        intent = OperationIntent(
            operation=OperationType.CENTROID,
            source_layer="secret_table"
        )

        with pytest.raises(SecurityError):
            builder.build(intent)

    def test_excessive_buffer_rejected(self, builder):
        """Excessive buffer distance should be rejected."""
        from app.services.gis.security import SecurityError

        intent = OperationIntent(
            operation=OperationType.BUFFER,
            source_layer="hospitals",
            parameters=BufferParameters(
                distance=Distance(value=200, unit=DistanceUnit.KILOMETERS)  # 200km > 100km limit
            )
        )

        with pytest.raises(SecurityError):
            builder.build(intent)


# =============================================================================
# Edge Cases
# =============================================================================

class TestEdgeCases:
    """Tests for edge cases and special scenarios."""

    def test_layer_with_geo_prefix(self, builder):
        """Layer with geo_ prefix should work."""
        intent = OperationIntent(
            operation=OperationType.CENTROID,
            source_layer="geo_parks"  # Already has prefix
        )
        sql, params = builder.build(intent)

        # Should not double-prefix
        assert "geo_geo_parks" not in sql
        assert "geo_parks" in sql

    def test_custom_output_name(self, builder):
        """Custom output name should be used."""
        intent = OperationIntent(
            operation=OperationType.BUFFER,
            source_layer="hospitals",
            output_name="hospital_zones",
            parameters=BufferParameters(
                distance=Distance(value=500, unit=DistanceUnit.METERS),
                dissolve=True
            )
        )
        sql, params = builder.build(intent)

        assert params["output_name"] == "hospital_zones"
