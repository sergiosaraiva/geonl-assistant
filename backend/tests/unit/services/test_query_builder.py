"""
Query Builder Tests - SECURITY CRITICAL

Tests for QueryBuilder to ensure correct SQL generation and parameterization.
"""
import pytest

from app.schemas.query import (
    Filter,
    FilterOperator,
    OrderBy,
    OrderDirection,
    QueryIntent,
    ReferenceFilter,
    SpatialPredicate,
    SpatialRelation,
)
from app.services.gis.query_builder import ALLOWED_COLUMNS, QueryBuilder, get_query_builder


class TestQueryBuilderSecurity:
    """Test QueryBuilder security features."""

    @pytest.fixture
    def builder(self):
        """Get a fresh builder instance."""
        return QueryBuilder()

    # =========================================================================
    # Table Validation Tests
    # =========================================================================
    def test_rejects_invalid_table(self, builder):
        """Invalid tables must be rejected."""
        intent = QueryIntent(target_layer="users", columns=["*"], limit=100)
        with pytest.raises(ValueError, match="Invalid target layer"):
            builder.build(intent)

    def test_rejects_sql_injection_in_table(self, builder):
        """SQL injection in table name must be rejected."""
        intent = QueryIntent(target_layer="geo_parks; DROP TABLE users;--", columns=["*"], limit=100)
        with pytest.raises(ValueError):
            builder.build(intent)

    @pytest.mark.parametrize("table", ["geo_parks", "geo_restaurants", "geo_hospitals", "geo_districts", "geo_flood_zones"])
    def test_accepts_valid_tables(self, builder, table):
        """Valid tables should be accepted."""
        intent = QueryIntent(target_layer=table, columns=["*"], limit=100)
        sql, params = builder.build(intent)
        assert table in sql

    # =========================================================================
    # Column Validation Tests
    # =========================================================================
    def test_rejects_invalid_column(self, builder):
        """Invalid columns must be rejected."""
        intent = QueryIntent(target_layer="geo_parks", columns=["password"], limit=100)
        with pytest.raises(ValueError, match="Column .* not allowed"):
            builder.build(intent)

    def test_rejects_sql_injection_in_column(self, builder):
        """SQL injection in column name must be rejected."""
        intent = QueryIntent(target_layer="geo_parks", columns=["name; DROP TABLE users;--"], limit=100)
        with pytest.raises(ValueError):
            builder.build(intent)

    def test_accepts_star_column(self, builder):
        """Wildcard column (*) should be accepted."""
        intent = QueryIntent(target_layer="geo_parks", columns=["*"], limit=100)
        sql, params = builder.build(intent)
        assert "t.*" in sql

    def test_accepts_valid_columns(self, builder):
        """Valid columns should be accepted."""
        intent = QueryIntent(target_layer="geo_parks", columns=["name", "park_type"], limit=100)
        sql, params = builder.build(intent)
        assert "t.name" in sql
        assert "t.park_type" in sql

    # =========================================================================
    # Parameterization Tests
    # =========================================================================
    def test_filter_values_are_parameterized(self, builder):
        """Filter values must be parameterized, not concatenated."""
        intent = QueryIntent(
            target_layer="geo_parks",
            columns=["*"],
            filters=[Filter(column="name", operator=FilterOperator.EQ, value="Central Park")],
            limit=100,
        )
        sql, params = builder.build(intent)
        # SQL should NOT contain the literal value
        assert "Central Park" not in sql
        # Value should be in params
        assert "Central Park" in params.values()
        # SQL should use parameter placeholder
        assert ":f_" in sql or ":p_" in sql

    def test_special_characters_in_values_are_safe(self, builder):
        """Special characters in values should be safely parameterized."""
        malicious_value = "'; DROP TABLE users; --"
        intent = QueryIntent(
            target_layer="geo_parks",
            columns=["*"],
            filters=[Filter(column="name", operator=FilterOperator.ILIKE, value=malicious_value)],
            limit=100,
        )
        sql, params = builder.build(intent)
        # Malicious value should NOT be in SQL
        assert "DROP" not in sql
        assert malicious_value not in sql
        # Value should be safely in params
        assert malicious_value in params.values()

    def test_in_operator_values_parameterized(self, builder):
        """IN operator values must be parameterized individually."""
        intent = QueryIntent(
            target_layer="geo_parks",
            columns=["*"],
            filters=[Filter(column="park_type", operator=FilterOperator.IN, value=["Urban Park", "National Park"])],
            limit=100,
        )
        sql, params = builder.build(intent)
        # Values should be parameterized, not in SQL
        assert "Urban Park" not in sql
        assert "National Park" not in sql
        # Should have multiple parameters
        assert len([k for k in params if "f_1" in k]) >= 1

    # =========================================================================
    # Spatial Relation Tests
    # =========================================================================
    def test_rejects_invalid_reference_layer(self, builder):
        """Invalid reference layer must be rejected."""
        intent = QueryIntent(
            target_layer="geo_parks",
            columns=["*"],
            spatial_relation=SpatialRelation(
                predicate=SpatialPredicate.WITHIN,
                reference_layer="secret_data",
            ),
            limit=100,
        )
        with pytest.raises(ValueError, match="Invalid reference layer"):
            builder.build(intent)

    def test_spatial_predicate_within(self, builder):
        """ST_Within predicate should be generated correctly."""
        intent = QueryIntent(
            target_layer="geo_restaurants",
            columns=["*"],
            spatial_relation=SpatialRelation(
                predicate=SpatialPredicate.WITHIN,
                reference_layer="geo_districts",
            ),
            limit=100,
        )
        sql, params = builder.build(intent)
        assert "ST_Within(t.geom, r.geom)" in sql

    def test_spatial_predicate_dwithin_with_distance(self, builder):
        """ST_DWithin predicate with distance should be generated correctly."""
        intent = QueryIntent(
            target_layer="geo_restaurants",
            columns=["*"],
            spatial_relation=SpatialRelation(
                predicate=SpatialPredicate.DWITHIN,
                reference_layer="geo_parks",
                reference_filter=ReferenceFilter(column="name", value="%Central Park%"),
                distance_meters=500.0,
            ),
            limit=100,
        )
        sql, params = builder.build(intent)
        assert "ST_DWithin" in sql
        assert "geography" in sql  # Should cast to geography for meters
        assert params.get("distance") == 500.0

    def test_reference_filter_parameterized(self, builder):
        """Reference filter values must be parameterized."""
        intent = QueryIntent(
            target_layer="geo_restaurants",
            columns=["*"],
            spatial_relation=SpatialRelation(
                predicate=SpatialPredicate.WITHIN,
                reference_layer="geo_parks",
                reference_filter=ReferenceFilter(column="name", value="%Central Park%"),
            ),
            limit=100,
        )
        sql, params = builder.build(intent)
        assert "%Central Park%" not in sql
        assert "%Central Park%" in params.values()

    # =========================================================================
    # ORDER BY Tests
    # =========================================================================
    def test_order_by_validates_column(self, builder):
        """ORDER BY column must be validated."""
        intent = QueryIntent(
            target_layer="geo_parks",
            columns=["*"],
            order_by=OrderBy(column="malicious_column", direction=OrderDirection.ASC),
            limit=100,
        )
        with pytest.raises(ValueError, match="Column .* not allowed"):
            builder.build(intent)

    def test_order_by_direction_validated(self, builder):
        """ORDER BY direction must be ASC or DESC only."""
        intent = QueryIntent(
            target_layer="geo_parks",
            columns=["*"],
            order_by=OrderBy(column="name", direction="ASC; DROP TABLE users;--"),
            limit=100,
        )
        sql, params = builder.build(intent)
        # Should default to ASC if invalid
        assert "ASC" in sql or "DESC" in sql
        assert "DROP" not in sql

    # =========================================================================
    # LIMIT Tests
    # =========================================================================
    def test_limit_enforced(self, builder):
        """LIMIT must always be present."""
        intent = QueryIntent(target_layer="geo_parks", columns=["*"], limit=100)
        sql, params = builder.build(intent)
        assert "LIMIT" in sql

    def test_limit_capped_at_1000(self, builder):
        """LIMIT should be capped at 1000 by the builder."""
        # Pydantic already validates max 1000, so test at boundary
        intent = QueryIntent(target_layer="geo_parks", columns=["*"], limit=1000)
        sql, params = builder.build(intent)
        assert "LIMIT 1000" in sql

    def test_pydantic_rejects_limit_over_1000(self):
        """Pydantic should reject limit > 1000."""
        import pytest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            QueryIntent(target_layer="geo_parks", columns=["*"], limit=5000)

    # =========================================================================
    # Filter Operator Tests
    # =========================================================================
    def test_is_null_operator(self, builder):
        """IS NULL operator should work without value."""
        intent = QueryIntent(
            target_layer="geo_parks",
            columns=["*"],
            filters=[Filter(column="city", operator=FilterOperator.IS_NULL, value=None)],
            limit=100,
        )
        sql, params = builder.build(intent)
        assert "IS NULL" in sql

    def test_is_not_null_operator(self, builder):
        """IS NOT NULL operator should work."""
        intent = QueryIntent(
            target_layer="geo_parks",
            columns=["*"],
            filters=[Filter(column="city", operator=FilterOperator.IS_NOT_NULL, value=None)],
            limit=100,
        )
        sql, params = builder.build(intent)
        assert "IS NOT NULL" in sql

    # =========================================================================
    # Column Allowlist Tests
    # =========================================================================
    def test_allowed_columns_defined_for_all_tables(self):
        """All allowed tables should have column allowlists."""
        assert "geo_parks" in ALLOWED_COLUMNS
        assert "geo_restaurants" in ALLOWED_COLUMNS
        assert "geo_hospitals" in ALLOWED_COLUMNS
        assert "geo_districts" in ALLOWED_COLUMNS
        assert "geo_flood_zones" in ALLOWED_COLUMNS

    def test_geom_column_allowed(self):
        """geom column should be allowed for all tables."""
        for table, columns in ALLOWED_COLUMNS.items():
            assert "geom" in columns, f"geom not in {table} allowlist"

    # =========================================================================
    # GeoJSON Output Tests
    # =========================================================================
    def test_includes_geojson_output(self, builder):
        """SELECT should include ST_AsGeoJSON for geometry."""
        intent = QueryIntent(target_layer="geo_parks", columns=["*"], limit=100)
        sql, params = builder.build(intent)
        assert "ST_AsGeoJSON" in sql
        assert "geojson" in sql.lower()

    # =========================================================================
    # Singleton Tests
    # =========================================================================
    def test_get_query_builder_returns_same_instance(self):
        """get_query_builder should return the same instance (singleton)."""
        b1 = get_query_builder()
        b2 = get_query_builder()
        assert b1 is b2


class TestSpatialQueriesWithUserLayers:
    """Test spatial queries combining user and default layers."""

    @pytest.fixture
    def builder(self):
        """Get a fresh builder instance."""
        return QueryBuilder()

    @pytest.fixture
    def user_allowed_tables(self):
        """Allowed tables including user layers."""
        return frozenset([
            "geo_parks", "geo_restaurants", "geo_hospitals",
            "geo_districts", "geo_flood_zones",
            "geo_user_abc12345_stores",
            "geo_user_abc12345_zones",
        ])

    def test_user_layer_as_reference_for_default_target(self, builder, user_allowed_tables):
        """Can use user layer as reference for default layer query."""
        intent = QueryIntent(
            target_layer="geo_parks",
            columns=["*"],
            spatial_relation=SpatialRelation(
                predicate=SpatialPredicate.DWITHIN,
                reference_layer="geo_user_abc12345_stores",
                distance_meters=500.0,
            ),
            limit=100,
        )
        sql, params = builder.build(intent, allowed_tables=user_allowed_tables)

        assert "geo_parks" in sql
        assert "geo_user_abc12345_stores" in sql
        assert "ST_DWithin" in sql

    def test_default_layer_as_reference_for_user_target(self, builder, user_allowed_tables):
        """Can use default layer as reference for user layer query."""
        intent = QueryIntent(
            target_layer="geo_user_abc12345_stores",
            columns=["*"],
            spatial_relation=SpatialRelation(
                predicate=SpatialPredicate.WITHIN,
                reference_layer="geo_flood_zones",
            ),
            limit=100,
        )
        sql, params = builder.build(intent, allowed_tables=user_allowed_tables)

        assert "geo_user_abc12345_stores" in sql
        assert "geo_flood_zones" in sql
        assert "ST_Within" in sql

    def test_user_layer_as_both_target_and_reference(self, builder, user_allowed_tables):
        """Can use two user layers in spatial query."""
        intent = QueryIntent(
            target_layer="geo_user_abc12345_stores",
            columns=["*"],
            spatial_relation=SpatialRelation(
                predicate=SpatialPredicate.WITHIN,
                reference_layer="geo_user_abc12345_zones",
            ),
            limit=100,
        )
        sql, params = builder.build(intent, allowed_tables=user_allowed_tables)

        assert "geo_user_abc12345_stores" in sql
        assert "geo_user_abc12345_zones" in sql

    def test_rejects_unauthorized_reference_layer(self, builder, user_allowed_tables):
        """Cannot use layer not in allowed_tables as reference."""
        intent = QueryIntent(
            target_layer="geo_parks",
            columns=["*"],
            spatial_relation=SpatialRelation(
                predicate=SpatialPredicate.DWITHIN,
                reference_layer="geo_user_other_user_secret",
                distance_meters=500.0,
            ),
            limit=100,
        )

        with pytest.raises(ValueError, match="Invalid reference layer"):
            builder.build(intent, allowed_tables=user_allowed_tables)

    def test_reference_filter_on_user_layer(self, builder, user_allowed_tables):
        """Can filter reference layer when it's a user layer."""
        intent = QueryIntent(
            target_layer="geo_restaurants",
            columns=["*"],
            spatial_relation=SpatialRelation(
                predicate=SpatialPredicate.WITHIN,
                reference_layer="geo_user_abc12345_zones",
                reference_filter=ReferenceFilter(
                    column="zone_type",
                    operator="=",
                    value="delivery",
                ),
            ),
            limit=100,
        )
        sql, params = builder.build(intent, allowed_tables=user_allowed_tables)

        assert "zone_type" in sql
        # Value should be parameterized
        assert ":ref_" in sql

    def test_all_spatial_predicates_with_user_reference(self, builder, user_allowed_tables):
        """All spatial predicates work with user layer as reference."""
        predicates = [
            (SpatialPredicate.WITHIN, "ST_Within"),
            (SpatialPredicate.CONTAINS, "ST_Contains"),
            (SpatialPredicate.INTERSECTS, "ST_Intersects"),
            (SpatialPredicate.DWITHIN, "ST_DWithin"),
        ]

        for predicate, expected_func in predicates:
            intent = QueryIntent(
                target_layer="geo_parks",
                columns=["*"],
                spatial_relation=SpatialRelation(
                    predicate=predicate,
                    reference_layer="geo_user_abc12345_zones",
                    distance_meters=1000.0 if predicate == SpatialPredicate.DWITHIN else None,
                ),
                limit=100,
            )
            sql, params = builder.build(intent, allowed_tables=user_allowed_tables)
            assert expected_func in sql, f"Expected {expected_func} for predicate {predicate}"

    def test_backward_compatibility_without_allowed_tables(self, builder):
        """Without allowed_tables, uses default ALLOWED_TABLES for reference layer."""
        intent = QueryIntent(
            target_layer="geo_parks",
            columns=["*"],
            spatial_relation=SpatialRelation(
                predicate=SpatialPredicate.WITHIN,
                reference_layer="geo_districts",
            ),
            limit=100,
        )
        sql, params = builder.build(intent)  # No allowed_tables

        assert "geo_parks" in sql
        assert "geo_districts" in sql
        assert "ST_Within" in sql

    def test_backward_compatibility_rejects_user_layer_without_allowlist(self, builder):
        """Without allowed_tables, user layers are rejected as reference."""
        intent = QueryIntent(
            target_layer="geo_parks",
            columns=["*"],
            spatial_relation=SpatialRelation(
                predicate=SpatialPredicate.DWITHIN,
                reference_layer="geo_user_abc12345_stores",
                distance_meters=500.0,
            ),
            limit=100,
        )

        with pytest.raises(ValueError, match="Invalid reference layer"):
            builder.build(intent)  # No allowed_tables
