"""
Unit tests for operation schemas.

Tests validation of:
- Distance conversions
- Operation intent parsing
- Filter validation
- Parameter validation
- Chained operations
"""
import pytest
from pydantic import ValidationError

from app.schemas.operation import (
    Aggregation,
    AggregateFunction,
    AreaParameters,
    AreaUnit,
    BufferParameters,
    CapStyle,
    ChainedOperationIntent,
    DissolveParameters,
    Distance,
    DistanceUnit,
    LengthParameters,
    LengthUnit,
    OperationFilter,
    OperationIntent,
    OperationRequest,
    OperationType,
    SessionState,
    TemporaryLayer,
)


# =============================================================================
# Distance Tests
# =============================================================================

class TestDistance:
    """Tests for Distance value object."""

    def test_distance_to_meters_meters(self):
        """Meters should return same value."""
        d = Distance(value=100, unit=DistanceUnit.METERS)
        assert d.to_meters() == 100

    def test_distance_to_meters_kilometers(self):
        """1 kilometer = 1000 meters."""
        d = Distance(value=1, unit=DistanceUnit.KILOMETERS)
        assert d.to_meters() == 1000

    def test_distance_to_meters_miles(self):
        """1 mile = 1609.34 meters."""
        d = Distance(value=1, unit=DistanceUnit.MILES)
        assert d.to_meters() == pytest.approx(1609.34)

    def test_distance_to_meters_feet(self):
        """1 foot = 0.3048 meters."""
        d = Distance(value=100, unit=DistanceUnit.FEET)
        assert d.to_meters() == pytest.approx(30.48)

    def test_distance_must_be_positive(self):
        """Distance value must be greater than 0."""
        with pytest.raises(ValidationError) as exc_info:
            Distance(value=0, unit=DistanceUnit.METERS)
        assert "greater than 0" in str(exc_info.value).lower()

        with pytest.raises(ValidationError):
            Distance(value=-10, unit=DistanceUnit.METERS)

    def test_distance_str_representation(self):
        """String representation should be readable."""
        d = Distance(value=500, unit=DistanceUnit.METERS)
        assert "500" in str(d)
        assert "meters" in str(d)


# =============================================================================
# OperationFilter Tests
# =============================================================================

class TestOperationFilter:
    """Tests for OperationFilter validation."""

    def test_valid_filter(self):
        """Valid filter should pass."""
        f = OperationFilter(column="name", operator="ILIKE", value="%park%")
        assert f.column == "name"
        assert f.operator == "ILIKE"

    def test_filter_column_lowercased(self):
        """Column names should be lowercased."""
        f = OperationFilter(column="MyColumn", operator="=", value="test")
        assert f.column == "mycolumn"

    def test_filter_invalid_column_name(self):
        """Column name with special chars should fail."""
        with pytest.raises(ValidationError) as exc_info:
            OperationFilter(column="name;DROP", operator="=", value="test")
        assert "alphanumeric" in str(exc_info.value).lower()

    def test_filter_invalid_operator(self):
        """Invalid operator should fail."""
        with pytest.raises(ValidationError):
            OperationFilter(column="name", operator="INVALID", value="test")

    def test_filter_valid_operators(self):
        """All valid operators should pass."""
        for op in ["=", "!=", ">", "<", ">=", "<=", "LIKE", "ILIKE", "IN"]:
            f = OperationFilter(column="col", operator=op, value="v")
            assert f.operator == op


# =============================================================================
# BufferParameters Tests
# =============================================================================

class TestBufferParameters:
    """Tests for BufferParameters validation."""

    def test_basic_buffer_params(self):
        """Basic buffer parameters should work."""
        p = BufferParameters(
            distance=Distance(value=500, unit=DistanceUnit.METERS)
        )
        assert p.distance.to_meters() == 500
        assert p.dissolve is False
        assert p.cap_style == CapStyle.ROUND

    def test_buffer_with_dissolve(self):
        """Buffer with dissolve flag."""
        p = BufferParameters(
            distance=Distance(value=1, unit=DistanceUnit.KILOMETERS),
            dissolve=True
        )
        assert p.dissolve is True

    def test_buffer_cap_styles(self):
        """Different cap styles should work."""
        for style in [CapStyle.ROUND, CapStyle.FLAT, CapStyle.SQUARE]:
            p = BufferParameters(
                distance=Distance(value=100, unit=DistanceUnit.METERS),
                cap_style=style
            )
            assert p.cap_style == style


# =============================================================================
# AreaParameters Tests
# =============================================================================

class TestAreaParameters:
    """Tests for AreaParameters validation."""

    def test_default_area_params(self):
        """Default area parameters."""
        p = AreaParameters()
        assert p.unit == AreaUnit.SQUARE_METERS
        assert p.aggregate is False

    def test_area_conversion_factors(self):
        """Area conversion factors should be correct."""
        p = AreaParameters(unit=AreaUnit.ACRES)
        assert p.get_conversion_factor() == pytest.approx(0.000247105)

        p = AreaParameters(unit=AreaUnit.HECTARES)
        assert p.get_conversion_factor() == pytest.approx(0.0001)

        p = AreaParameters(unit=AreaUnit.SQUARE_KILOMETERS)
        assert p.get_conversion_factor() == pytest.approx(1e-6)


# =============================================================================
# LengthParameters Tests
# =============================================================================

class TestLengthParameters:
    """Tests for LengthParameters validation."""

    def test_default_length_params(self):
        """Default length parameters."""
        p = LengthParameters()
        assert p.unit == LengthUnit.METERS
        assert p.aggregate is False

    def test_length_conversion_factors(self):
        """Length conversion factors should be correct."""
        p = LengthParameters(unit=LengthUnit.KILOMETERS)
        assert p.get_conversion_factor() == pytest.approx(0.001)

        p = LengthParameters(unit=LengthUnit.MILES)
        assert p.get_conversion_factor() == pytest.approx(0.000621371)


# =============================================================================
# DissolveParameters Tests
# =============================================================================

class TestDissolveParameters:
    """Tests for DissolveParameters validation."""

    def test_basic_dissolve(self):
        """Basic dissolve parameters."""
        p = DissolveParameters(group_by="county")
        assert p.group_by == "county"
        assert p.aggregations == []

    def test_dissolve_with_aggregations(self):
        """Dissolve with aggregation functions."""
        p = DissolveParameters(
            group_by="district",
            aggregations=[
                Aggregation(column="population", function=AggregateFunction.SUM),
                Aggregation(column="id", function=AggregateFunction.COUNT, alias="count")
            ]
        )
        assert len(p.aggregations) == 2

    def test_dissolve_invalid_group_by(self):
        """Invalid group_by column should fail."""
        with pytest.raises(ValidationError):
            DissolveParameters(group_by="name;DROP TABLE")


# =============================================================================
# OperationIntent Tests
# =============================================================================

class TestOperationIntent:
    """Tests for OperationIntent validation."""

    def test_basic_buffer_intent(self):
        """Basic buffer operation intent."""
        intent = OperationIntent(
            operation=OperationType.BUFFER,
            source_layer="hospitals",
            parameters=BufferParameters(
                distance=Distance(value=1, unit=DistanceUnit.KILOMETERS)
            )
        )
        assert intent.operation == OperationType.BUFFER
        assert intent.source_layer == "hospitals"
        assert intent.limit == 10000  # default

    def test_intent_layer_name_lowercased(self):
        """Layer name should be lowercased."""
        intent = OperationIntent(
            operation=OperationType.CENTROID,
            source_layer="MyLayer"
        )
        assert intent.source_layer == "mylayer"

    def test_intent_invalid_layer_name(self):
        """Invalid layer name should fail."""
        with pytest.raises(ValidationError):
            OperationIntent(
                operation=OperationType.BUFFER,
                source_layer="layer;DROP TABLE users"
            )

    def test_intent_with_filter(self):
        """Intent with source filter."""
        intent = OperationIntent(
            operation=OperationType.AREA,
            source_layer="parks",
            source_filter=OperationFilter(
                column="type",
                operator="=",
                value="national"
            ),
            parameters=AreaParameters(unit=AreaUnit.ACRES)
        )
        assert intent.source_filter.column == "type"

    def test_intent_limit_bounds(self):
        """Limit should be within bounds."""
        # Valid limit
        intent = OperationIntent(
            operation=OperationType.CENTROID,
            source_layer="parks",
            limit=1000
        )
        assert intent.limit == 1000

        # Limit too high
        with pytest.raises(ValidationError):
            OperationIntent(
                operation=OperationType.CENTROID,
                source_layer="parks",
                limit=100000  # exceeds 50000
            )

        # Limit too low
        with pytest.raises(ValidationError):
            OperationIntent(
                operation=OperationType.CENTROID,
                source_layer="parks",
                limit=0
            )

    def test_all_operation_types(self):
        """All operation types should be valid."""
        for op_type in OperationType:
            intent = OperationIntent(
                operation=op_type,
                source_layer="test_layer"
            )
            assert intent.operation == op_type


# =============================================================================
# ChainedOperationIntent Tests
# =============================================================================

class TestChainedOperationIntent:
    """Tests for ChainedOperationIntent validation."""

    def test_simple_chain(self):
        """Simple two-step chain."""
        chain = ChainedOperationIntent(
            chain=[
                OperationIntent(
                    operation=OperationType.BUFFER,
                    source_layer="schools",
                    parameters=BufferParameters(
                        distance=Distance(value=400, unit=DistanceUnit.METERS)
                    ),
                    output_name="school_zones"
                ),
                OperationIntent(
                    operation=OperationType.UNION,
                    source_layer="restaurants"
                )
            ]
        )
        assert len(chain.chain) == 2

    def test_chain_max_length(self):
        """Chain cannot exceed 5 operations."""
        with pytest.raises(ValidationError):
            ChainedOperationIntent(
                chain=[
                    OperationIntent(
                        operation=OperationType.CENTROID,
                        source_layer="layer"
                    )
                    for _ in range(6)  # 6 exceeds max of 5
                ]
            )

    def test_chain_min_length(self):
        """Chain must have at least 1 operation."""
        with pytest.raises(ValidationError):
            ChainedOperationIntent(chain=[])


# =============================================================================
# OperationRequest Tests
# =============================================================================

class TestOperationRequest:
    """Tests for OperationRequest validation."""

    def test_basic_request(self):
        """Basic operation request."""
        req = OperationRequest(query="Create 500m buffer around hospitals")
        assert req.query == "Create 500m buffer around hospitals"
        assert req.session_id is None
        assert req.auto_confirm is False

    def test_request_query_length(self):
        """Query must be within length limits."""
        with pytest.raises(ValidationError):
            OperationRequest(query="ab")  # too short

        # Max length is 2000
        long_query = "a" * 2001
        with pytest.raises(ValidationError):
            OperationRequest(query=long_query)


# =============================================================================
# TemporaryLayer Tests
# =============================================================================

class TestTemporaryLayer:
    """Tests for TemporaryLayer model."""

    def test_temporary_layer_creation(self):
        """Create a temporary layer."""
        from datetime import datetime, timedelta

        now = datetime.utcnow()
        layer = TemporaryLayer(
            layer_id="550e8400-e29b-41d4-a716-446655440000",
            session_id="session_123",
            name="hospital_buffers",
            created_at=now,
            expires_at=now + timedelta(hours=2),
            operation_type=OperationType.BUFFER,
            source_query="Create buffer around hospitals",
            feature_count=45,
            geometry_type="Polygon",
            bbox=[-74.1, 40.6, -73.7, 40.9],
            properties=["id", "name", "buffer_distance_m"]
        )
        assert layer.name == "hospital_buffers"
        assert layer.feature_count == 45

    def test_temporary_layer_bbox_length(self):
        """Bbox must have exactly 4 values."""
        from datetime import datetime

        with pytest.raises(ValidationError):
            TemporaryLayer(
                layer_id="test",
                session_id="session",
                name="test",
                created_at=datetime.utcnow(),
                expires_at=datetime.utcnow(),
                operation_type=OperationType.BUFFER,
                source_query="test",
                feature_count=10,
                geometry_type="Polygon",
                bbox=[-74.1, 40.6, -73.7]  # only 3 values
            )


# =============================================================================
# SessionState Tests
# =============================================================================

class TestSessionState:
    """Tests for SessionState model."""

    def test_get_layer_by_name(self):
        """Find layer by name."""
        from datetime import datetime, timedelta

        now = datetime.utcnow()
        layer = TemporaryLayer(
            layer_id="id1",
            session_id="session",
            name="my_layer",
            created_at=now,
            expires_at=now + timedelta(hours=2),
            operation_type=OperationType.BUFFER,
            source_query="test",
            feature_count=10,
            geometry_type="Polygon",
            bbox=[0, 0, 1, 1]
        )

        state = SessionState(
            session_id="session",
            temporary_layers=[layer]
        )

        found = state.get_layer_by_name("my_layer")
        assert found is not None
        assert found.layer_id == "id1"

        not_found = state.get_layer_by_name("other_layer")
        assert not_found is None

    def test_get_layer_by_id(self):
        """Find layer by ID."""
        from datetime import datetime, timedelta

        now = datetime.utcnow()
        layer = TemporaryLayer(
            layer_id="unique_id_123",
            session_id="session",
            name="test",
            created_at=now,
            expires_at=now + timedelta(hours=2),
            operation_type=OperationType.CENTROID,
            source_query="test",
            feature_count=5,
            geometry_type="Point",
            bbox=[0, 0, 1, 1]
        )

        state = SessionState(
            session_id="session",
            temporary_layers=[layer]
        )

        found = state.get_layer_by_id("unique_id_123")
        assert found is not None

        not_found = state.get_layer_by_id("wrong_id")
        assert not_found is None
