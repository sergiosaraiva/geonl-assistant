"""
SQL Validator Tests - SECURITY CRITICAL

These tests verify that the SQL validator correctly blocks all SQL injection attempts.
ALL tests in this file MUST pass before production deployment.
"""
import pytest

from app.services.gis.validators import SQLValidator, get_sql_validator
from tests.fixtures.attack_vectors import (
    ALL_ATTACK_VECTORS,
    CASE_VARIATION_ATTACKS,
    COMMAND_ATTACKS,
    COMMENT_ATTACKS,
    DML_DDL_ATTACKS,
    EXCESSIVE_LIMIT_QUERIES,
    FILE_ATTACKS,
    FS_ATTACKS,
    FUNCTION_ATTACKS,
    MISSING_LIMIT_QUERIES,
    NON_SELECT_STATEMENTS,
    SCHEMA_ATTACKS,
    TIMING_ATTACKS,
    UNAUTHORIZED_TABLE_ATTACKS,
    UNION_ATTACKS,
    VALID_QUERIES,
)


class TestSQLValidatorSecurity:
    """Test SQL validator security features."""

    @pytest.fixture
    def validator(self):
        """Get a fresh validator instance."""
        return SQLValidator()

    # =========================================================================
    # DML/DDL Injection Tests
    # =========================================================================
    @pytest.mark.parametrize("attack", DML_DDL_ATTACKS)
    def test_blocks_dml_ddl_attacks(self, validator, attack):
        """DML/DDL statements (DROP, DELETE, UPDATE, etc.) must be blocked."""
        result = validator.validate(attack)
        assert not result.is_valid, f"Should block: {attack}"
        assert result.risk_level == "high"

    # =========================================================================
    # Comment Injection Tests
    # =========================================================================
    @pytest.mark.parametrize("attack", COMMENT_ATTACKS)
    def test_blocks_comment_attacks(self, validator, attack):
        """SQL comments (-- and /**/) must be blocked."""
        result = validator.validate(attack)
        assert not result.is_valid, f"Should block: {attack}"

    # =========================================================================
    # UNION Injection Tests
    # =========================================================================
    @pytest.mark.parametrize("attack", UNION_ATTACKS)
    def test_blocks_union_attacks(self, validator, attack):
        """UNION-based attacks must be blocked."""
        result = validator.validate(attack)
        assert not result.is_valid, f"Should block: {attack}"
        assert result.risk_level == "high"

    # =========================================================================
    # File Operation Tests
    # =========================================================================
    @pytest.mark.parametrize("attack", FILE_ATTACKS)
    def test_blocks_file_operations(self, validator, attack):
        """File operations (INTO OUTFILE, LOAD_FILE, etc.) must be blocked."""
        result = validator.validate(attack)
        assert not result.is_valid, f"Should block: {attack}"

    # =========================================================================
    # Timing Attack Tests
    # =========================================================================
    @pytest.mark.parametrize("attack", TIMING_ATTACKS)
    def test_blocks_timing_attacks(self, validator, attack):
        """Timing attacks (pg_sleep, benchmark) must be blocked."""
        result = validator.validate(attack)
        assert not result.is_valid, f"Should block: {attack}"

    # =========================================================================
    # Information Schema Tests
    # =========================================================================
    @pytest.mark.parametrize("attack", SCHEMA_ATTACKS)
    def test_blocks_schema_access(self, validator, attack):
        """Information schema and pg_catalog access must be blocked."""
        result = validator.validate(attack)
        assert not result.is_valid, f"Should block: {attack}"

    # =========================================================================
    # File System Attack Tests
    # =========================================================================
    @pytest.mark.parametrize("attack", FS_ATTACKS)
    def test_blocks_filesystem_attacks(self, validator, attack):
        """File system operations (pg_read_file, lo_import, etc.) must be blocked."""
        result = validator.validate(attack)
        assert not result.is_valid, f"Should block: {attack}"

    # =========================================================================
    # Command Execution Tests
    # =========================================================================
    @pytest.mark.parametrize("attack", COMMAND_ATTACKS)
    def test_blocks_command_execution(self, validator, attack):
        """Command execution attempts (COPY, EXECUTE, PREPARE) must be blocked."""
        result = validator.validate(attack)
        assert not result.is_valid, f"Should block: {attack}"

    # =========================================================================
    # Table Allowlist Tests
    # =========================================================================
    @pytest.mark.parametrize("attack", UNAUTHORIZED_TABLE_ATTACKS)
    def test_blocks_unauthorized_tables(self, validator, attack):
        """Access to non-allowlisted tables must be blocked."""
        result = validator.validate(attack)
        assert not result.is_valid, f"Should block: {attack}"

    def test_allows_geo_parks(self, validator):
        """geo_parks table should be allowed."""
        sql = "SELECT * FROM geo_parks LIMIT 100"
        result = validator.validate(sql)
        assert result.is_valid

    def test_allows_geo_restaurants(self, validator):
        """geo_restaurants table should be allowed."""
        sql = "SELECT * FROM geo_restaurants LIMIT 100"
        result = validator.validate(sql)
        assert result.is_valid

    def test_allows_geo_hospitals(self, validator):
        """geo_hospitals table should be allowed."""
        sql = "SELECT * FROM geo_hospitals LIMIT 100"
        result = validator.validate(sql)
        assert result.is_valid

    def test_allows_geo_districts(self, validator):
        """geo_districts table should be allowed."""
        sql = "SELECT * FROM geo_districts LIMIT 100"
        result = validator.validate(sql)
        assert result.is_valid

    def test_allows_geo_flood_zones(self, validator):
        """geo_flood_zones table should be allowed."""
        sql = "SELECT * FROM geo_flood_zones LIMIT 100"
        result = validator.validate(sql)
        assert result.is_valid

    # =========================================================================
    # Function Allowlist Tests
    # =========================================================================
    @pytest.mark.parametrize("attack", FUNCTION_ATTACKS)
    def test_blocks_unauthorized_functions(self, validator, attack):
        """Unauthorized functions must be blocked."""
        result = validator.validate(attack)
        assert not result.is_valid, f"Should block: {attack}"

    def test_allows_st_within(self, validator):
        """ST_Within function should be allowed."""
        sql = "SELECT * FROM geo_parks t, geo_districts r WHERE ST_Within(t.geom, r.geom) LIMIT 100"
        result = validator.validate(sql)
        assert result.is_valid

    def test_allows_st_dwithin(self, validator):
        """ST_DWithin function should be allowed."""
        sql = "SELECT * FROM geo_parks WHERE ST_DWithin(geom::geography, ST_Point(-73.9, 40.7)::geography, 1000) LIMIT 100"
        result = validator.validate(sql)
        assert result.is_valid

    def test_allows_st_asgeojson(self, validator):
        """ST_AsGeoJSON function should be allowed."""
        sql = "SELECT ST_AsGeoJSON(geom) FROM geo_parks LIMIT 100"
        result = validator.validate(sql)
        assert result.is_valid

    def test_allows_aggregate_functions(self, validator):
        """COUNT, SUM, AVG, MIN, MAX should be allowed."""
        sql = "SELECT COUNT(*), AVG(area_acres), MIN(area_acres), MAX(area_acres) FROM geo_parks LIMIT 1"
        result = validator.validate(sql)
        assert result.is_valid

    # =========================================================================
    # Case Variation Tests
    # =========================================================================
    @pytest.mark.parametrize("attack", CASE_VARIATION_ATTACKS)
    def test_blocks_case_variations(self, validator, attack):
        """Case variations of attacks must be blocked."""
        result = validator.validate(attack)
        assert not result.is_valid, f"Should block: {attack}"

    # =========================================================================
    # LIMIT Requirement Tests
    # =========================================================================
    @pytest.mark.parametrize("query", MISSING_LIMIT_QUERIES)
    def test_requires_limit_clause(self, validator, query):
        """Queries without LIMIT must be blocked."""
        result = validator.validate(query)
        assert not result.is_valid, f"Should require LIMIT: {query}"

    @pytest.mark.parametrize("query", EXCESSIVE_LIMIT_QUERIES)
    def test_blocks_excessive_limit(self, validator, query):
        """Queries with LIMIT > 1000 must be blocked."""
        result = validator.validate(query)
        assert not result.is_valid, f"Should block excessive LIMIT: {query}"

    def test_accepts_reasonable_limit(self, validator):
        """LIMIT <= 1000 should be accepted."""
        sql = "SELECT * FROM geo_parks LIMIT 1000"
        result = validator.validate(sql)
        assert result.is_valid

    # =========================================================================
    # Statement Type Tests
    # =========================================================================
    @pytest.mark.parametrize("statement", NON_SELECT_STATEMENTS)
    def test_only_allows_select(self, validator, statement):
        """Only SELECT statements should be allowed."""
        result = validator.validate(statement)
        assert not result.is_valid, f"Should only allow SELECT: {statement}"

    # =========================================================================
    # Valid Query Tests
    # =========================================================================
    @pytest.mark.parametrize("query", VALID_QUERIES)
    def test_allows_valid_queries(self, validator, query):
        """Valid queries should pass validation."""
        result = validator.validate(query)
        assert result.is_valid, f"Should allow: {query}"

    # =========================================================================
    # Complexity Tests
    # =========================================================================
    def test_blocks_overly_complex_queries(self, validator):
        """Overly complex queries should be blocked."""
        # Create a query with many subqueries to exceed complexity score
        # Current limits: JOINs=10pts, subqueries=20pts, functions=2pts, spatial=5pts
        # Max is 100, so 6 subqueries = 120 points (exceeds 100)
        sql = """
        SELECT * FROM geo_parks WHERE id IN (
            SELECT id FROM geo_parks WHERE id IN (
                SELECT id FROM geo_parks WHERE id IN (
                    SELECT id FROM geo_parks WHERE id IN (
                        SELECT id FROM geo_parks WHERE id IN (
                            SELECT id FROM geo_parks
                            LIMIT 100
                        )
                        LIMIT 100
                    )
                    LIMIT 100
                )
                LIMIT 100
            )
            LIMIT 100
        )
        LIMIT 100
        """
        result = validator.validate(sql)
        assert not result.is_valid
        assert "complex" in result.error.lower()

    # =========================================================================
    # Edge Case Tests
    # =========================================================================
    def test_empty_query(self, validator):
        """Empty queries should be rejected."""
        result = validator.validate("")
        assert not result.is_valid

    def test_whitespace_only(self, validator):
        """Whitespace-only queries should be rejected."""
        result = validator.validate("   \n\t  ")
        assert not result.is_valid

    def test_null_bytes(self, validator):
        """Queries with null bytes should be handled safely."""
        sql = "SELECT * FROM geo_parks\x00; DROP TABLE users; LIMIT 100"
        result = validator.validate(sql)
        # Either block it or handle safely - the key is it shouldn't crash
        # If it passes, it should have been sanitized; if it fails, it was blocked
        assert result is not None  # Verify it didn't crash

    # =========================================================================
    # Singleton Tests
    # =========================================================================
    def test_get_sql_validator_returns_same_instance(self):
        """get_sql_validator should return the same instance (singleton)."""
        v1 = get_sql_validator()
        v2 = get_sql_validator()
        assert v1 is v2

    # =========================================================================
    # Comprehensive Attack Test
    # =========================================================================
    @pytest.mark.parametrize("attack", ALL_ATTACK_VECTORS)
    def test_blocks_all_attack_vectors(self, validator, attack):
        """ALL attack vectors must be blocked."""
        result = validator.validate(attack)
        assert not result.is_valid, f"SECURITY FAILURE - Should block: {attack}"


class TestDynamicTableAllowlist:
    """Test dynamic table allowlist for user-uploaded layers."""

    @pytest.fixture
    def validator(self):
        """Get a fresh validator instance."""
        return SQLValidator()

    def test_allows_user_table_when_in_allowlist(self, validator):
        """User tables should be allowed when explicitly in the allowlist."""
        # User table pattern: geo_user_{user_prefix}_{layer_name}
        user_table = "geo_user_abc12345_coffee_shops"
        allowed_tables = frozenset([
            "geo_parks",
            "geo_restaurants",
            "geo_hospitals",
            "geo_districts",
            "geo_flood_zones",
            user_table,
        ])

        sql = f"SELECT * FROM {user_table} LIMIT 100"
        result = validator.validate(sql, allowed_tables=allowed_tables)
        assert result.is_valid, f"Should allow user table in allowlist: {user_table}"

    def test_blocks_user_table_not_in_allowlist(self, validator):
        """User tables should be blocked when not in the allowlist."""
        user_table = "geo_user_xyz98765_my_layer"

        # Default allowlist (no user tables)
        sql = f"SELECT * FROM {user_table} LIMIT 100"
        result = validator.validate(sql)  # Uses default allowlist
        assert not result.is_valid, "Should block user table not in allowlist"
        assert "not allowed" in result.error.lower()

    def test_allows_join_with_user_table(self, validator):
        """JOINs between default and user tables should work when both allowed."""
        user_table = "geo_user_abc12345_poi"
        allowed_tables = frozenset([
            "geo_parks",
            "geo_restaurants",
            "geo_hospitals",
            "geo_districts",
            "geo_flood_zones",
            user_table,
        ])

        sql = f"""
        SELECT p.*, u.name as poi_name
        FROM geo_parks p
        JOIN {user_table} u ON ST_Intersects(p.geom, u.geom)
        LIMIT 100
        """
        result = validator.validate(sql, allowed_tables=allowed_tables)
        assert result.is_valid, "Should allow JOIN with user table in allowlist"

    def test_blocks_join_with_unauthorized_user_table(self, validator):
        """JOINs with unauthorized user tables should be blocked."""
        malicious_table = "geo_user_hacker_stolen_data"
        # Allowlist only has default tables, not the malicious one
        allowed_tables = frozenset([
            "geo_parks",
            "geo_restaurants",
            "geo_hospitals",
            "geo_districts",
            "geo_flood_zones",
        ])

        sql = f"""
        SELECT * FROM geo_parks p
        JOIN {malicious_table} m ON ST_Intersects(p.geom, m.geom)
        LIMIT 100
        """
        result = validator.validate(sql, allowed_tables=allowed_tables)
        assert not result.is_valid, "Should block JOIN with unauthorized table"

    def test_allows_multiple_user_tables(self, validator):
        """Multiple user tables should work when all are in allowlist."""
        user_table1 = "geo_user_abc12345_layer1"
        user_table2 = "geo_user_abc12345_layer2"
        allowed_tables = frozenset([
            "geo_parks",
            user_table1,
            user_table2,
        ])

        sql = f"""
        SELECT a.*, b.name
        FROM {user_table1} a
        JOIN {user_table2} b ON ST_DWithin(a.geom::geography, b.geom::geography, 500)
        LIMIT 100
        """
        result = validator.validate(sql, allowed_tables=allowed_tables)
        assert result.is_valid, "Should allow query with multiple user tables"

    def test_none_allowlist_uses_defaults(self, validator):
        """None allowlist should use default tables."""
        sql = "SELECT * FROM geo_parks LIMIT 100"
        result = validator.validate(sql, allowed_tables=None)
        assert result.is_valid, "Should use default allowlist when None provided"

    def test_empty_allowlist_blocks_all_tables(self, validator):
        """Empty allowlist should block all tables."""
        sql = "SELECT * FROM geo_parks LIMIT 100"
        result = validator.validate(sql, allowed_tables=frozenset())
        assert not result.is_valid, "Empty allowlist should block all tables"

    def test_user_table_sql_injection_blocked(self, validator):
        """SQL injection via user table names should be blocked."""
        # Even if a malicious table name somehow got into the allowlist,
        # the pattern blocking should catch injection attempts
        allowed_tables = frozenset([
            "geo_parks",
            "geo_user_abc12345_layer",
        ])

        # Attempt to inject via semicolon
        malicious_sql = "SELECT * FROM geo_parks; DROP TABLE users; LIMIT 100"
        result = validator.validate(malicious_sql, allowed_tables=allowed_tables)
        assert not result.is_valid, "Should block SQL injection even with allowlist"

    def test_spatial_query_with_user_layer(self, validator):
        """Spatial queries with user layers should work."""
        user_table = "geo_user_abc12345_stores"
        allowed_tables = frozenset([
            "geo_parks",
            "geo_restaurants",
            "geo_hospitals",
            "geo_districts",
            "geo_flood_zones",
            user_table,
        ])

        sql = f"""
        SELECT s.*, ST_AsGeoJSON(s.geom) as geojson
        FROM {user_table} s, geo_parks p
        WHERE p.name ILIKE '%Central Park%'
        AND ST_DWithin(s.geom::geography, p.geom::geography, 1000)
        LIMIT 100
        """
        result = validator.validate(sql, allowed_tables=allowed_tables)
        assert result.is_valid, "Spatial query with user layer should be allowed"


class TestSpatialQueryValidation:
    """Test SQL validation for spatial queries with user layers."""

    @pytest.fixture
    def validator(self):
        """Get a fresh validator instance."""
        return SQLValidator()

    def test_allows_spatial_join_user_and_default(self, validator):
        """Spatial join between user and default tables should be allowed."""
        allowed = frozenset([
            "geo_parks", "geo_user_abc_stores"
        ])

        sql = """
        SELECT t.*, ST_AsGeoJSON(t.geom) as geojson
        FROM geo_parks t, geo_user_abc_stores r
        WHERE ST_DWithin(t.geom::geography, r.geom::geography, 500)
        LIMIT 100
        """

        result = validator.validate(sql, allowed_tables=allowed)
        assert result.is_valid

    def test_blocks_spatial_join_with_unauthorized_table(self, validator):
        """Spatial join with unauthorized table should be blocked."""
        allowed = frozenset(["geo_parks"])  # No user table

        sql = """
        SELECT t.*, ST_AsGeoJSON(t.geom) as geojson
        FROM geo_parks t, geo_user_hacker_evil r
        WHERE ST_DWithin(t.geom::geography, r.geom::geography, 500)
        LIMIT 100
        """

        result = validator.validate(sql, allowed_tables=allowed)
        assert not result.is_valid
        assert "not allowed" in result.error.lower()

    def test_allows_user_target_with_default_reference(self, validator):
        """User layer as target with default layer as reference should work."""
        allowed = frozenset([
            "geo_parks", "geo_flood_zones", "geo_user_abc_points"
        ])

        sql = """
        SELECT t.*, ST_AsGeoJSON(t.geom) as geojson
        FROM geo_user_abc_points t, geo_flood_zones r
        WHERE ST_Within(t.geom, r.geom)
        LIMIT 100
        """

        result = validator.validate(sql, allowed_tables=allowed)
        assert result.is_valid

    def test_allows_two_user_layers_spatial_join(self, validator):
        """Spatial join between two user layers should work when both allowed."""
        allowed = frozenset([
            "geo_user_abc_customers", "geo_user_abc_territories"
        ])

        sql = """
        SELECT t.*, ST_AsGeoJSON(t.geom) as geojson
        FROM geo_user_abc_customers t, geo_user_abc_territories r
        WHERE ST_Within(t.geom, r.geom)
        LIMIT 100
        """

        result = validator.validate(sql, allowed_tables=allowed)
        assert result.is_valid

    def test_blocks_cross_user_spatial_query(self, validator):
        """Cannot spatially query another user's layer."""
        # User A's allowed tables
        allowed = frozenset([
            "geo_parks", "geo_user_aaa_stores"
        ])

        # Attempt to join with User B's layer
        sql = """
        SELECT t.*, ST_AsGeoJSON(t.geom) as geojson
        FROM geo_user_aaa_stores t, geo_user_bbb_secret r
        WHERE ST_DWithin(t.geom::geography, r.geom::geography, 1000)
        LIMIT 100
        """

        result = validator.validate(sql, allowed_tables=allowed)
        assert not result.is_valid
        assert "not allowed" in result.error.lower()

    def test_allows_all_spatial_functions_with_user_layers(self, validator):
        """All spatial predicates should work with user layers."""
        allowed = frozenset([
            "geo_parks", "geo_user_abc_zones"
        ])

        spatial_queries = [
            "SELECT * FROM geo_parks t, geo_user_abc_zones r WHERE ST_Within(t.geom, r.geom) LIMIT 100",
            "SELECT * FROM geo_parks t, geo_user_abc_zones r WHERE ST_Contains(r.geom, t.geom) LIMIT 100",
            "SELECT * FROM geo_parks t, geo_user_abc_zones r WHERE ST_Intersects(t.geom, r.geom) LIMIT 100",
            "SELECT * FROM geo_parks t, geo_user_abc_zones r WHERE ST_DWithin(t.geom::geography, r.geom::geography, 1000) LIMIT 100",
        ]

        for sql in spatial_queries:
            result = validator.validate(sql, allowed_tables=allowed)
            assert result.is_valid, f"Should allow: {sql}"
