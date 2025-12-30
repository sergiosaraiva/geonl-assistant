"""
SQL Validator - Multi-layer security validation for generated SQL.

SECURITY CRITICAL: This module prevents SQL injection attacks.
All LLM-generated SQL MUST pass validation before execution.
"""
import logging
import re
from dataclasses import dataclass
from functools import lru_cache

import sqlparse
from sqlparse.tokens import DML

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Result of SQL validation."""
    is_valid: bool
    error: str | None = None
    risk_level: str = "low"  # low, medium, high


# Default allowed tables (sample data)
DEFAULT_ALLOWED_TABLES = frozenset([
    "geo_parks",
    "geo_restaurants",
    "geo_hospitals",
    "geo_districts",
    "geo_flood_zones",
])


class SQLValidator:
    """
    Multi-layer SQL validation to prevent injection attacks.

    Validation Layers:
    1. Pattern blocking (dangerous keywords/sequences)
    2. Statement type validation (only SELECT allowed)
    3. Table allowlist enforcement
    4. Function allowlist enforcement
    5. Query complexity scoring
    6. LIMIT requirement

    The table allowlist can be dynamically extended to include user-uploaded
    layers by passing allowed_tables to the validate() method.
    """

    # Blocked patterns (regex) - CRITICAL SECURITY
    BLOCKED_PATTERNS = [
        r";\s*DROP",
        r";\s*DELETE",
        r";\s*UPDATE",
        r";\s*INSERT",
        r";\s*CREATE",
        r";\s*ALTER",
        r";\s*TRUNCATE",
        r";\s*GRANT",
        r";\s*REVOKE",
        r"--",  # SQL comments
        r"/\*",  # Block comments
        r"UNION\s+SELECT",
        r"UNION\s+ALL\s+SELECT",
        r"INTO\s+OUTFILE",
        r"INTO\s+DUMPFILE",
        r"LOAD_FILE",
        r"pg_sleep",
        r"benchmark\s*\(",
        r"information_schema",
        r"pg_catalog",
        r"pg_tables",
        r"pg_proc",
        r"pg_user",
        r"current_user",
        r"session_user",
        r"pg_read_file",
        r"pg_write_file",
        r"lo_import",
        r"lo_export",
        r"COPY\s+",
        r"\\copy",
        r"EXECUTE\s+",
        r"PREPARE\s+",
        r"DEALLOCATE\s+",
    ]

    # Default allowed tables (for backward compatibility)
    ALLOWED_TABLES = DEFAULT_ALLOWED_TABLES

    # Allowed functions (PostGIS + standard SQL)
    ALLOWED_FUNCTIONS = frozenset([
        # PostGIS spatial predicates
        "st_within",
        "st_contains",
        "st_intersects",
        "st_dwithin",
        "st_distance",
        # PostGIS measurement functions
        "st_area",
        "st_length",
        "st_perimeter",
        # PostGIS geometry operations
        "st_buffer",
        "st_centroid",
        "st_union",
        "st_intersection",
        "st_difference",
        "st_convexhull",
        "st_envelope",
        "st_simplify",
        "st_snap",
        # PostGIS validation and utility functions
        "st_isvalid",
        "st_isempty",
        "st_makevalid",
        "st_geometrytype",
        "st_srid",
        # PostGIS conversion functions
        "st_asgeojson",
        "st_geomfromtext",
        "st_setsrid",
        "st_transform",
        "st_makepoint",
        "st_point",
        "st_x",
        "st_y",
        "st_geomfromgeojson",
        "st_collect",
        # Standard SQL aggregates
        "count",
        "sum",
        "avg",
        "min",
        "max",
        # String functions
        "lower",
        "upper",
        "trim",
        "length",
        "substring",
        "concat",
        "coalesce",
        # Type casting (implicit in ::)
    ])

    # Maximum query complexity score
    MAX_COMPLEXITY_SCORE = 100

    def __init__(self):
        # Compile blocked patterns for efficiency
        self._blocked_regexes = [
            re.compile(pattern, re.IGNORECASE)
            for pattern in self.BLOCKED_PATTERNS
        ]

    def validate(
        self,
        sql: str,
        allowed_tables: frozenset[str] | None = None,
    ) -> ValidationResult:
        """
        Validate SQL through all security layers.

        Args:
            sql: The SQL query to validate
            allowed_tables: Optional set of allowed table names. If provided,
                          overrides the default ALLOWED_TABLES. This enables
                          validation of queries against user-uploaded layers.

        Returns:
            ValidationResult with is_valid flag and optional error

        Security Note:
            When allowing user tables, ensure the table names are validated
            to match the expected pattern (geo_user_*) before passing them here.
        """
        # Determine which tables to allow
        tables_to_check = allowed_tables if allowed_tables is not None else self.ALLOWED_TABLES

        # Layer 1: Pattern blocking
        result = self._check_blocked_patterns(sql)
        if not result.is_valid:
            logger.warning(f"SQL blocked by pattern check: {result.error}")
            return result

        # Layer 2: Statement type validation
        result = self._check_statement_type(sql)
        if not result.is_valid:
            logger.warning(f"SQL blocked by statement type: {result.error}")
            return result

        # Layer 3: Table allowlist (using dynamic or default tables)
        result = self._check_tables(sql, tables_to_check)
        if not result.is_valid:
            logger.warning(f"SQL blocked by table check: {result.error}")
            return result

        # Layer 4: Function allowlist
        result = self._check_functions(sql)
        if not result.is_valid:
            logger.warning(f"SQL blocked by function check: {result.error}")
            return result

        # Layer 5: Query complexity
        result = self._check_complexity(sql)
        if not result.is_valid:
            logger.warning(f"SQL blocked by complexity: {result.error}")
            return result

        # Layer 6: LIMIT requirement
        result = self._check_limit(sql)
        if not result.is_valid:
            logger.warning(f"SQL blocked by limit check: {result.error}")
            return result

        logger.info("SQL validation passed all checks")
        return ValidationResult(is_valid=True)

    def _check_blocked_patterns(self, sql: str) -> ValidationResult:
        """Check for blocked SQL patterns."""
        for regex in self._blocked_regexes:
            if regex.search(sql):
                return ValidationResult(
                    is_valid=False,
                    error="Blocked SQL pattern detected",
                    risk_level="high",
                )
        return ValidationResult(is_valid=True)

    def _check_statement_type(self, sql: str) -> ValidationResult:
        """Ensure only SELECT statements are allowed."""
        try:
            parsed = sqlparse.parse(sql)
            if not parsed:
                return ValidationResult(
                    is_valid=False,
                    error="Could not parse SQL",
                    risk_level="medium",
                )

            for statement in parsed:
                # Get statement type
                stmt_type = statement.get_type()
                if stmt_type and stmt_type.upper() != "SELECT":
                    return ValidationResult(
                        is_valid=False,
                        error=f"Only SELECT statements allowed, got: {stmt_type}",
                        risk_level="high",
                    )

                # Double-check first keyword is SELECT
                first_token = statement.token_first(skip_cm=True, skip_ws=True)
                if first_token and first_token.ttype is DML:
                    if first_token.value.upper() != "SELECT":
                        return ValidationResult(
                            is_valid=False,
                            error="Statement must start with SELECT",
                            risk_level="high",
                        )

            return ValidationResult(is_valid=True)

        except Exception as e:
            logger.error(f"SQL parsing error: {e}")
            return ValidationResult(
                is_valid=False,
                error="SQL parsing failed",
                risk_level="medium",
            )

    def _check_tables(
        self,
        sql: str,
        allowed_tables: frozenset[str],
    ) -> ValidationResult:
        """
        Ensure only allowed tables are referenced.

        Args:
            sql: The SQL query to check
            allowed_tables: Set of table names that are allowed

        Returns:
            ValidationResult indicating if tables are valid
        """
        sql_lower = sql.lower()

        # Extract table names using multiple patterns
        found_tables = set()

        # Pattern 1: FROM/JOIN followed by table name
        table_pattern = r'(?:from|join)\s+([a-z_][a-z0-9_]*)'
        found_tables.update(re.findall(table_pattern, sql_lower))

        # Pattern 2: Comma-separated tables in FROM clause (e.g., FROM t1, t2)
        # Find everything between FROM and WHERE/ORDER/GROUP/LIMIT/;/end
        from_clause_match = re.search(
            r'\bfrom\s+(.*?)(?:\bwhere\b|\border\b|\bgroup\b|\blimit\b|;|$)',
            sql_lower,
            re.DOTALL
        )
        if from_clause_match:
            from_clause = from_clause_match.group(1)
            # Extract table names (handle aliases like "table t" or "table AS t")
            table_refs = re.findall(r'([a-z_][a-z0-9_]*)', from_clause)
            # Filter out common keywords, aliases, and column names
            excluded = {
                # SQL keywords
                'as', 'on', 'and', 'or', 'join', 'left', 'right', 'inner', 'outer',
                'cross', 'natural', 'using', 'where', 'order', 'group', 'having',
                # Common column names that appear in JOIN conditions
                'geom', 'geometry', 'geography', 'id', 'name', 'true', 'false', 'null',
                # PostGIS function prefixes (already validated in function check)
                'st_intersects', 'st_within', 'st_contains', 'st_dwithin',
                'st_distance', 'st_buffer', 'st_asgeojson', 'st_geomfromtext',
            }
            for ref in table_refs:
                if ref not in excluded:
                    found_tables.add(ref)

        for table in found_tables:
            # Skip common short aliases (1-3 letter aliases like t, r, a, s, c, sub, src, tgt)
            if len(table) <= 3:
                continue
            if table not in allowed_tables:
                return ValidationResult(
                    is_valid=False,
                    error=f"Table not allowed: {table}",
                    risk_level="high",
                )

        return ValidationResult(is_valid=True)

    def _check_functions(self, sql: str) -> ValidationResult:
        """Ensure only allowed functions are used."""
        sql_lower = sql.lower()

        # Extract function calls (name followed by parenthesis)
        function_pattern = r'([a-z_][a-z0-9_]*)\s*\('
        found_functions = re.findall(function_pattern, sql_lower)

        for func in found_functions:
            # Skip common keywords that look like functions
            if func in ("select", "from", "where", "and", "or", "in", "not", "as", "case", "when", "then", "else", "end"):
                continue

            if func not in self.ALLOWED_FUNCTIONS:
                return ValidationResult(
                    is_valid=False,
                    error=f"Function not allowed: {func}",
                    risk_level="high",
                )

        return ValidationResult(is_valid=True)

    def _check_complexity(self, sql: str) -> ValidationResult:
        """Check query complexity to prevent DoS attacks."""
        score = 0

        # Count JOINs
        joins = len(re.findall(r'\bjoin\b', sql, re.IGNORECASE))
        score += joins * 10

        # Count subqueries
        subqueries = sql.lower().count("select") - 1  # -1 for main select
        score += subqueries * 20

        # Count function calls
        functions = len(re.findall(r'[a-z_]+\s*\(', sql, re.IGNORECASE))
        score += functions * 2

        # Count spatial operations (more expensive)
        spatial_ops = len(re.findall(r'st_\w+', sql, re.IGNORECASE))
        score += spatial_ops * 5

        if score > self.MAX_COMPLEXITY_SCORE:
            return ValidationResult(
                is_valid=False,
                error=f"Query too complex (score: {score}/{self.MAX_COMPLEXITY_SCORE})",
                risk_level="medium",
            )

        return ValidationResult(is_valid=True, risk_level="low" if score < 50 else "medium")

    def _check_limit(self, sql: str) -> ValidationResult:
        """Ensure query has a LIMIT clause."""
        # Accept both literal numbers and parameterized placeholders
        # Patterns: LIMIT 100, LIMIT %(limit)s, LIMIT :limit, LIMIT $1
        limit_patterns = [
            r'\bLIMIT\s+\d+',              # LIMIT 100
            r'\bLIMIT\s+%\([a-z_]+\)s',    # LIMIT %(limit)s (psycopg2 named)
            r'\bLIMIT\s+:[a-z_]+',          # LIMIT :limit (SQLAlchemy)
            r'\bLIMIT\s+\$\d+',             # LIMIT $1 (asyncpg positional)
            r'\bLIMIT\s+%s',                # LIMIT %s (psycopg2 positional)
        ]

        has_limit = any(
            re.search(pattern, sql, re.IGNORECASE)
            for pattern in limit_patterns
        )

        if not has_limit:
            return ValidationResult(
                is_valid=False,
                error="Query must include LIMIT clause",
                risk_level="medium",
            )

        # Extract limit value and check it's reasonable (only for literal values)
        limit_match = re.search(r'\bLIMIT\s+(\d+)', sql, re.IGNORECASE)
        if limit_match:
            limit_val = int(limit_match.group(1))
            if limit_val > 1000:
                return ValidationResult(
                    is_valid=False,
                    error=f"LIMIT too high: {limit_val} (max 1000)",
                    risk_level="medium",
                )

        return ValidationResult(is_valid=True)


@lru_cache(maxsize=1)
def get_sql_validator() -> SQLValidator:
    """Get or create the SQL validator singleton (thread-safe via lru_cache)."""
    return SQLValidator()
