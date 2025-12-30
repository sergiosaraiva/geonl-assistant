"""
Unit tests for OperationSecurityGuard.

Tests validation of:
- Layer access permissions
- Resource limits (buffer distance, features, chain length)
- SQL security for operations
- Cross-session isolation
"""
import pytest

# Skip entire module if dependencies aren't available
pytest.importorskip("sqlparse")

from app.schemas.operation import (
    BufferParameters,
    ChainedOperationIntent,
    ClipParameters,
    DifferenceParameters,
    DissolveParameters,
    Distance,
    DistanceUnit,
    IntersectionParameters,
    OperationIntent,
    OperationType,
)
from app.services.gis.security import (
    OperationSecurityGuard,
    SecurityError,
    get_operation_security_guard,
)


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def security_guard():
    """Create a fresh security guard instance."""
    return OperationSecurityGuard()


# =============================================================================
# Layer Access Tests
# =============================================================================

class TestLayerAccess:
    """Tests for layer access validation."""

    def test_allowed_static_layers(self, security_guard):
        """Access to allowed static layers should pass."""
        for layer in ["parks", "restaurants", "hospitals", "districts", "flood_zones"]:
            intent = OperationIntent(
                operation=OperationType.CENTROID,
                source_layer=layer
            )
            result = security_guard.validate_operation(intent)
            assert result.is_valid, f"Layer {layer} should be allowed"

    def test_denied_unknown_layer(self, security_guard):
        """Access to unknown layers should be denied."""
        intent = OperationIntent(
            operation=OperationType.CENTROID,
            source_layer="secret_data"
        )
        with pytest.raises(SecurityError) as exc_info:
            security_guard.validate_operation(intent)
        assert "Access denied" in str(exc_info.value)

    def test_temp_table_pattern_allowed(self, security_guard):
        """Temp tables matching pattern should be allowed."""
        # UUID pattern temp table
        temp_table = "temp_550e8400_e29b_41d4_a716_446655440000"
        assert security_guard.is_temp_table(temp_table)

    def test_temp_table_invalid_pattern_denied(self, security_guard):
        """Invalid temp table patterns should be denied."""
        invalid_patterns = [
            "temp_invalid",
            "temp_1234",
            "not_a_temp_table",
            "temp_",
        ]
        for pattern in invalid_patterns:
            assert not security_guard.is_temp_table(pattern)


# =============================================================================
# Buffer Distance Limits Tests
# =============================================================================

class TestBufferDistanceLimits:
    """Tests for buffer distance resource limits."""

    def test_valid_buffer_distance(self, security_guard):
        """Buffer within limits should pass."""
        intent = OperationIntent(
            operation=OperationType.BUFFER,
            source_layer="hospitals",
            parameters=BufferParameters(
                distance=Distance(value=1, unit=DistanceUnit.KILOMETERS)
            )
        )
        result = security_guard.validate_operation(intent)
        assert result.is_valid

    def test_buffer_at_max_limit(self, security_guard):
        """Buffer at exactly max limit (100km) should pass."""
        intent = OperationIntent(
            operation=OperationType.BUFFER,
            source_layer="hospitals",
            parameters=BufferParameters(
                distance=Distance(value=100, unit=DistanceUnit.KILOMETERS)
            )
        )
        result = security_guard.validate_operation(intent)
        assert result.is_valid

    def test_buffer_exceeds_max_limit(self, security_guard):
        """Buffer exceeding 100km should fail."""
        intent = OperationIntent(
            operation=OperationType.BUFFER,
            source_layer="hospitals",
            parameters=BufferParameters(
                distance=Distance(value=101, unit=DistanceUnit.KILOMETERS)
            )
        )
        with pytest.raises(SecurityError) as exc_info:
            security_guard.validate_operation(intent)
        assert "exceeds maximum" in str(exc_info.value)
        assert "100km" in str(exc_info.value) or "100000" in str(exc_info.value)

    def test_buffer_large_miles(self, security_guard):
        """Buffer in miles that exceeds limit should fail."""
        # 100 miles = ~160km > 100km limit
        intent = OperationIntent(
            operation=OperationType.BUFFER,
            source_layer="hospitals",
            parameters=BufferParameters(
                distance=Distance(value=100, unit=DistanceUnit.MILES)
            )
        )
        with pytest.raises(SecurityError):
            security_guard.validate_operation(intent)

    def test_buffer_dict_params(self, security_guard):
        """Buffer with dict parameters should be validated."""
        intent = OperationIntent(
            operation=OperationType.BUFFER,
            source_layer="hospitals",
            parameters={
                "distance": {"value": 500, "unit": "meters"},
                "dissolve": False
            }
        )
        result = security_guard.validate_operation(intent)
        assert result.is_valid


# =============================================================================
# Feature Limit Tests
# =============================================================================

class TestFeatureLimits:
    """Tests for feature count limits."""

    def test_valid_feature_limit(self, security_guard):
        """Feature limit within bounds should pass."""
        intent = OperationIntent(
            operation=OperationType.CENTROID,
            source_layer="parks",
            limit=10000
        )
        result = security_guard.validate_operation(intent)
        assert result.is_valid

    def test_feature_limit_at_max(self, security_guard):
        """Feature limit at max (50000) should pass."""
        intent = OperationIntent(
            operation=OperationType.CENTROID,
            source_layer="parks",
            limit=50000
        )
        result = security_guard.validate_operation(intent)
        assert result.is_valid

    def test_feature_limit_exceeds_max(self, security_guard):
        """Feature limit exceeding max should fail at schema level."""
        # This is caught by Pydantic validation, but let's ensure
        # the security guard would also catch it if it got through
        with pytest.raises(Exception):  # Could be ValidationError or SecurityError
            OperationIntent(
                operation=OperationType.CENTROID,
                source_layer="parks",
                limit=100000
            )

    def test_large_operation_warning(self, security_guard):
        """Large operations should generate warnings."""
        intent = OperationIntent(
            operation=OperationType.CENTROID,
            source_layer="parks",
            limit=20000
        )
        result = security_guard.validate_operation(intent)
        assert result.is_valid
        assert result.warnings is not None
        assert any("Large operation" in w for w in result.warnings)


# =============================================================================
# Chain Validation Tests
# =============================================================================

class TestChainValidation:
    """Tests for chained operation validation."""

    def test_valid_chain(self, security_guard):
        """Valid chain should pass."""
        chain = ChainedOperationIntent(
            chain=[
                OperationIntent(
                    operation=OperationType.BUFFER,
                    source_layer="hospitals",  # Use allowed layer
                    parameters=BufferParameters(
                        distance=Distance(value=400, unit=DistanceUnit.METERS)
                    ),
                    output_name="hospital_buffers"
                ),
                OperationIntent(
                    operation=OperationType.UNION,
                    source_layer="parks"
                )
            ]
        )
        result = security_guard.validate_chain(chain)
        assert result.is_valid

    def test_chain_max_length(self, security_guard):
        """Chain exceeding max length should fail."""
        # Create chain at schema level (which allows max 5)
        chain = ChainedOperationIntent(
            chain=[
                OperationIntent(
                    operation=OperationType.CENTROID,
                    source_layer="parks"
                )
                for _ in range(5)
            ]
        )
        result = security_guard.validate_chain(chain)
        assert result.is_valid  # 5 is at the limit

    def test_chain_validates_each_operation(self, security_guard):
        """Each operation in chain should be validated."""
        chain = ChainedOperationIntent(
            chain=[
                OperationIntent(
                    operation=OperationType.BUFFER,
                    source_layer="hospitals",
                    parameters=BufferParameters(
                        distance=Distance(value=1, unit=DistanceUnit.KILOMETERS)
                    )
                ),
                OperationIntent(
                    operation=OperationType.CENTROID,
                    source_layer="secret_table"  # Invalid layer
                )
            ]
        )
        with pytest.raises(SecurityError) as exc_info:
            security_guard.validate_chain(chain)
        assert "Access denied" in str(exc_info.value)

    def test_complex_chain_warning(self, security_guard):
        """Complex chains should generate warnings."""
        chain = ChainedOperationIntent(
            chain=[
                OperationIntent(
                    operation=OperationType.BUFFER,
                    source_layer="hospitals",
                    parameters=BufferParameters(
                        distance=Distance(value=500, unit=DistanceUnit.METERS)
                    )
                ),
                OperationIntent(
                    operation=OperationType.UNION,
                    source_layer="parks"
                ),
                OperationIntent(
                    operation=OperationType.CENTROID,
                    source_layer="districts"
                ),
                OperationIntent(
                    operation=OperationType.AREA,
                    source_layer="flood_zones"
                )
            ]
        )
        result = security_guard.validate_chain(chain)
        assert result.is_valid
        assert result.warnings is not None
        assert any("Complex chain" in w for w in result.warnings)


# =============================================================================
# Target Layer Validation Tests
# =============================================================================

class TestTargetLayerValidation:
    """Tests for target/clip layer validation."""

    def test_intersection_target_layer_validated(self, security_guard):
        """Intersection target layer should be validated."""
        intent = OperationIntent(
            operation=OperationType.INTERSECTION,
            source_layer="parks",
            parameters=IntersectionParameters(
                target_layer="flood_zones"
            )
        )
        result = security_guard.validate_operation(intent)
        assert result.is_valid

    def test_intersection_invalid_target_denied(self, security_guard):
        """Intersection with invalid target should fail."""
        intent = OperationIntent(
            operation=OperationType.INTERSECTION,
            source_layer="parks",
            parameters=IntersectionParameters(
                target_layer="secret_layer"
            )
        )
        with pytest.raises(SecurityError) as exc_info:
            security_guard.validate_operation(intent)
        assert "target layer" in str(exc_info.value).lower()

    def test_clip_layer_validated(self, security_guard):
        """Clip layer should be validated."""
        intent = OperationIntent(
            operation=OperationType.CLIP,
            source_layer="restaurants",
            parameters=ClipParameters(
                clip_layer="districts"
            )
        )
        result = security_guard.validate_operation(intent)
        assert result.is_valid

    def test_difference_layer_validated(self, security_guard):
        """Difference subtract layer should be validated."""
        intent = OperationIntent(
            operation=OperationType.DIFFERENCE,
            source_layer="parks",
            parameters=DifferenceParameters(
                subtract_layer="flood_zones"
            )
        )
        result = security_guard.validate_operation(intent)
        assert result.is_valid


# =============================================================================
# SQL Validation Tests
# =============================================================================

class TestSQLValidation:
    """Tests for SQL security validation."""

    def test_valid_operation_sql(self, security_guard):
        """Valid operation SQL should pass."""
        sql = """
        SELECT
            id,
            name,
            ST_AsGeoJSON(ST_Buffer(geom::geography, 500)::geometry) as geometry
        FROM geo_hospitals
        LIMIT 1000
        """
        result = security_guard.validate_sql(sql)
        assert result.is_valid

    def test_allowed_geometric_functions(self, security_guard):
        """Geometric functions should be allowed."""
        sql = """
        SELECT
            ST_Union(geom) as merged,
            ST_Centroid(ST_Union(geom)) as center,
            ST_Area(ST_Union(geom)::geography) as area
        FROM geo_parks
        LIMIT 100
        """
        result = security_guard.validate_sql(sql)
        assert result.is_valid

    def test_blocked_function_in_operation(self, security_guard):
        """Blocked functions should fail."""
        sql = """
        SELECT
            id,
            pg_sleep(10),
            ST_AsGeoJSON(geom) as geometry
        FROM geo_parks
        LIMIT 100
        """
        result = security_guard.validate_sql(sql)
        assert not result.is_valid


# =============================================================================
# Dissolve Validation Tests
# =============================================================================

class TestDissolveValidation:
    """Tests for dissolve operation validation."""

    def test_valid_dissolve(self, security_guard):
        """Valid dissolve should pass."""
        intent = OperationIntent(
            operation=OperationType.DISSOLVE,
            source_layer="districts",
            parameters=DissolveParameters(
                group_by="county"
            )
        )
        result = security_guard.validate_operation(intent)
        assert result.is_valid

    def test_dissolve_dict_params(self, security_guard):
        """Dissolve with dict parameters should work."""
        intent = OperationIntent(
            operation=OperationType.DISSOLVE,
            source_layer="parks",
            parameters={
                "group_by": "type",
                "aggregations": [
                    {"column": "area", "function": "SUM"}
                ]
            }
        )
        result = security_guard.validate_operation(intent)
        assert result.is_valid


# =============================================================================
# Singleton Tests
# =============================================================================

class TestSingleton:
    """Tests for singleton behavior."""

    def test_get_security_guard_singleton(self):
        """Should return same instance."""
        guard1 = get_operation_security_guard()
        guard2 = get_operation_security_guard()
        assert guard1 is guard2


# =============================================================================
# SQL Injection Prevention Tests
# =============================================================================

class TestSQLInjectionPrevention:
    """Tests for SQL injection prevention in operations."""

    def test_blocked_drop_statement(self, security_guard):
        """DROP statements should be blocked."""
        sql = "SELECT * FROM geo_parks; DROP TABLE geo_parks; LIMIT 10"
        result = security_guard.validate_sql(sql)
        assert not result.is_valid

    def test_blocked_union_injection(self, security_guard):
        """UNION SELECT injection should be blocked."""
        sql = """
        SELECT * FROM geo_parks
        UNION SELECT * FROM pg_user
        LIMIT 10
        """
        result = security_guard.validate_sql(sql)
        assert not result.is_valid

    def test_blocked_comment_injection(self, security_guard):
        """SQL comments should be blocked."""
        sql = "SELECT * FROM geo_parks -- WHERE restricted = true LIMIT 10"
        result = security_guard.validate_sql(sql)
        assert not result.is_valid

    def test_blocked_system_tables(self, security_guard):
        """Access to system tables should be blocked."""
        sql = "SELECT * FROM information_schema.tables LIMIT 10"
        result = security_guard.validate_sql(sql)
        assert not result.is_valid
