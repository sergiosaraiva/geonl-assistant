"""
Operation SQL Builder - Converts OperationIntent to parameterized PostGIS SQL.

SECURITY CRITICAL: All queries use parameterized statements.
Never concatenate user input directly into SQL.

Supports operations:
- buffer: Create zones around geometries
- union: Merge multiple geometries
- intersection: Find overlapping areas
- centroid: Calculate center points
- area: Calculate polygon areas
- length: Calculate line/perimeter lengths
- dissolve: Merge by attribute
- clip: Cut features to boundary
- difference: Subtract geometries
- convex_hull: Create enclosing polygon
"""
import logging
import re
from functools import lru_cache
from typing import TYPE_CHECKING, Any

from app.schemas.operation import (
    AreaParameters,
    AreaUnit,
    BufferParameters,
    ClipParameters,
    ConvexHullParameters,
    DifferenceParameters,
    DissolveParameters,
    IntersectionParameters,
    LengthParameters,
    LengthUnit,
    OperationFilter,
    OperationIntent,
    OperationType,
    UnionParameters,
)

if TYPE_CHECKING:
    from app.services.gis.security import OperationSecurityGuard

logger = logging.getLogger(__name__)

# Valid SQL identifier pattern
_IDENTIFIER_PATTERN = re.compile(r"^[a-z_][a-z0-9_]*$")


def _is_valid_identifier(name: str) -> bool:
    """Check if name is a valid SQL identifier."""
    return bool(_IDENTIFIER_PATTERN.match(name.lower())) and len(name) <= 64


class OperationSQLBuilder:
    """
    Generates PostGIS SQL for geometric operations.

    All generated SQL:
    - Uses parameterized queries (never string concatenation)
    - Passes through security validation
    - Returns geometry as GeoJSON
    - Includes LIMIT for safety
    """

    # Area conversion factors FROM square meters
    AREA_CONVERSIONS = {
        AreaUnit.SQUARE_METERS: 1.0,
        AreaUnit.SQUARE_KILOMETERS: 1e-6,
        AreaUnit.ACRES: 0.000247105,
        AreaUnit.HECTARES: 0.0001,
        AreaUnit.SQUARE_MILES: 3.861e-7,
    }

    # Length conversion factors FROM meters
    LENGTH_CONVERSIONS = {
        LengthUnit.METERS: 1.0,
        LengthUnit.KILOMETERS: 0.001,
        LengthUnit.MILES: 0.000621371,
        LengthUnit.FEET: 3.28084,
    }

    def __init__(self, security_guard: "OperationSecurityGuard"):
        """
        Initialize with security guard for validation.

        Args:
            security_guard: Security validator for SQL and operations
        """
        self.security_guard = security_guard
        self._param_counter = 0

    def _reset(self):
        """Reset parameter counter for new operation."""
        self._param_counter = 0

    def _next_param(self, prefix: str = "p") -> str:
        """Generate unique parameter name."""
        self._param_counter += 1
        return f"{prefix}_{self._param_counter}"

    def build(self, intent: OperationIntent) -> tuple[str, dict[str, Any]]:
        """
        Build parameterized SQL for geometric operation.

        Args:
            intent: The operation intent to convert

        Returns:
            Tuple of (sql_template, parameters)

        Raises:
            ValueError: If operation type is unsupported
            SecurityError: If validation fails
        """
        self._reset()

        # Validate operation intent first
        self.security_guard.validate_operation(intent)

        # Get the builder method for this operation type
        builder_method = getattr(
            self, f"_build_{intent.operation.value}", None
        )

        if not builder_method:
            raise ValueError(f"Unsupported operation: {intent.operation}")

        sql, params = builder_method(intent)

        # Validate generated SQL
        validation = self.security_guard.validate_sql(sql)
        if not validation.is_valid:
            raise ValueError(f"Generated SQL failed validation: {validation.error}")

        logger.info(
            f"Built {intent.operation.value} SQL for layer {intent.source_layer}"
        )
        logger.debug(f"SQL: {sql[:200]}...")

        return sql, params

    def _get_table_name(self, layer: str) -> str:
        """Get full table name with geo_ prefix if needed."""
        if layer.startswith("geo_"):
            return layer
        return f"geo_{layer}"

    def _build_where(
        self,
        source_filter: OperationFilter | None,
        alias: str = "",
        prefix: str = "",
    ) -> tuple[str, dict[str, Any]]:
        """
        Build WHERE clause from filter.

        Args:
            source_filter: The filter to convert
            alias: Table alias (e.g., "t.")
            prefix: Parameter name prefix for uniqueness

        Returns:
            Tuple of (where_clause, parameters)
        """
        if not source_filter:
            return "", {}

        params = {}
        col_prefix = f"{alias}." if alias else ""
        param_name = f"{prefix}{source_filter.column}_val"

        op = source_filter.operator.upper()

        if op in ("LIKE", "ILIKE"):
            params[param_name] = f"%{source_filter.value}%"
            return f"WHERE {col_prefix}{source_filter.column} {op} %({param_name})s", params
        elif op == "IN":
            params[param_name] = source_filter.value
            return f"WHERE {col_prefix}{source_filter.column} = ANY(%({param_name})s)", params
        else:
            params[param_name] = source_filter.value
            return f"WHERE {col_prefix}{source_filter.column} {op} %({param_name})s", params

    # =========================================================================
    # Buffer Operation
    # =========================================================================

    def _build_buffer(self, intent: OperationIntent) -> tuple[str, dict[str, Any]]:
        """Build buffer operation SQL."""
        params_obj = intent.parameters
        if isinstance(params_obj, dict):
            params_obj = BufferParameters(**params_obj)

        distance_m = params_obj.distance.to_meters()
        table = self._get_table_name(intent.source_layer)
        output_name = intent.output_name or "buffer_result"

        where_clause, where_params = self._build_where(intent.source_filter)

        if params_obj.dissolve:
            # Merge overlapping buffers into single geometry
            sql = f"""
SELECT
    %(output_name)s as name,
    COUNT(*) as source_feature_count,
    %(distance_m)s as buffer_distance_m,
    ST_AsGeoJSON(
        ST_Union(
            ST_Buffer(geom::geography, %(distance_m)s)::geometry
        )
    ) as geometry
FROM {table}
{where_clause}
LIMIT 1
"""
        else:
            # Individual buffers per feature
            sql = f"""
SELECT
    id,
    name,
    %(distance_m)s as buffer_distance_m,
    ST_AsGeoJSON(
        ST_Buffer(geom::geography, %(distance_m)s)::geometry
    ) as geometry
FROM {table}
{where_clause}
LIMIT %(limit)s
"""

        return sql.strip(), {
            "output_name": output_name,
            "distance_m": distance_m,
            "limit": intent.limit,
            **where_params,
        }

    # =========================================================================
    # Union Operation
    # =========================================================================

    def _build_union(self, intent: OperationIntent) -> tuple[str, dict[str, Any]]:
        """Build union operation SQL."""
        params_obj = intent.parameters
        if isinstance(params_obj, dict):
            params_obj = UnionParameters(**params_obj)

        table = self._get_table_name(intent.source_layer)
        output_name = intent.output_name or "union_result"
        where_clause, where_params = self._build_where(intent.source_filter)

        if params_obj.group_by and _is_valid_identifier(params_obj.group_by):
            # Union with grouping (similar to dissolve)
            group_col = params_obj.group_by
            sql = f"""
SELECT
    {group_col},
    COUNT(*) as feature_count,
    ST_AsGeoJSON(ST_Union(geom)) as geometry
FROM {table}
{where_clause}
GROUP BY {group_col}
LIMIT %(limit)s
"""
        else:
            # Full union of all features
            sql = f"""
SELECT
    %(output_name)s as name,
    COUNT(*) as feature_count,
    ST_AsGeoJSON(ST_Union(geom)) as geometry
FROM {table}
{where_clause}
LIMIT 1
"""

        return sql.strip(), {
            "output_name": output_name,
            "limit": intent.limit,
            **where_params,
        }

    # =========================================================================
    # Intersection Operation
    # =========================================================================

    def _build_intersection(self, intent: OperationIntent) -> tuple[str, dict[str, Any]]:
        """Build intersection operation SQL."""
        params_obj = intent.parameters
        if isinstance(params_obj, dict):
            params_obj = IntersectionParameters(**params_obj)

        source_table = self._get_table_name(intent.source_layer)
        target_table = self._get_table_name(params_obj.target_layer)

        source_where, source_params = self._build_where(
            intent.source_filter, alias="s", prefix="s_"
        )
        target_where, target_params = self._build_where(
            params_obj.target_filter, alias="t", prefix="t_"
        )

        # Build additional WHERE conditions
        where_parts = ["NOT ST_IsEmpty(ST_Intersection(s.geom, t.geom))"]
        if source_where:
            where_parts.append(source_where.replace("WHERE ", ""))
        if target_where:
            where_parts.append(target_where.replace("WHERE ", ""))

        where_clause = "WHERE " + "\n  AND ".join(where_parts)

        sql = f"""
SELECT
    s.id as source_id,
    s.name as source_name,
    t.id as target_id,
    t.name as target_name,
    ST_Area(ST_Intersection(s.geom, t.geom)::geography) as intersection_area_sqm,
    ST_AsGeoJSON(ST_Intersection(s.geom, t.geom)) as geometry
FROM {source_table} s
INNER JOIN {target_table} t ON ST_Intersects(s.geom, t.geom)
{where_clause}
LIMIT %(limit)s
"""

        return sql.strip(), {
            "limit": intent.limit,
            **source_params,
            **target_params,
        }

    # =========================================================================
    # Centroid Operation
    # =========================================================================

    def _build_centroid(self, intent: OperationIntent) -> tuple[str, dict[str, Any]]:
        """Build centroid operation SQL."""
        table = self._get_table_name(intent.source_layer)
        where_clause, where_params = self._build_where(intent.source_filter)

        sql = f"""
SELECT
    id,
    name,
    ST_AsGeoJSON(ST_Centroid(geom)) as geometry
FROM {table}
{where_clause}
LIMIT %(limit)s
"""

        return sql.strip(), {"limit": intent.limit, **where_params}

    # =========================================================================
    # Area Operation
    # =========================================================================

    def _build_area(self, intent: OperationIntent) -> tuple[str, dict[str, Any]]:
        """Build area calculation SQL."""
        params_obj = intent.parameters
        if isinstance(params_obj, dict):
            params_obj = AreaParameters(**params_obj)

        table = self._get_table_name(intent.source_layer)
        output_name = intent.output_name or "total_area"
        where_clause, where_params = self._build_where(intent.source_filter)

        conversion = self.AREA_CONVERSIONS.get(params_obj.unit, 1.0)
        unit_name = params_obj.unit.value

        if params_obj.aggregate:
            # Total area across all features
            sql = f"""
SELECT
    %(output_name)s as name,
    COUNT(*) as feature_count,
    SUM(ST_Area(geom::geography)) * %(conversion)s as total_area,
    %(unit_name)s as unit
FROM {table}
{where_clause}
LIMIT 1
"""
        else:
            # Per-feature area
            sql = f"""
SELECT
    id,
    name,
    ST_Area(geom::geography) * %(conversion)s as area,
    %(unit_name)s as unit,
    ST_AsGeoJSON(geom) as geometry
FROM {table}
{where_clause}
ORDER BY area DESC
LIMIT %(limit)s
"""

        return sql.strip(), {
            "output_name": output_name,
            "conversion": conversion,
            "unit_name": unit_name,
            "limit": intent.limit,
            **where_params,
        }

    # =========================================================================
    # Length Operation
    # =========================================================================

    def _build_length(self, intent: OperationIntent) -> tuple[str, dict[str, Any]]:
        """Build length calculation SQL."""
        params_obj = intent.parameters
        if isinstance(params_obj, dict):
            params_obj = LengthParameters(**params_obj)

        table = self._get_table_name(intent.source_layer)
        output_name = intent.output_name or "total_length"
        where_clause, where_params = self._build_where(intent.source_filter)

        conversion = self.LENGTH_CONVERSIONS.get(params_obj.unit, 1.0)
        unit_name = params_obj.unit.value

        if params_obj.aggregate:
            # Total length across all features
            sql = f"""
SELECT
    %(output_name)s as name,
    COUNT(*) as feature_count,
    SUM(ST_Length(geom::geography)) * %(conversion)s as total_length,
    %(unit_name)s as unit
FROM {table}
{where_clause}
LIMIT 1
"""
        else:
            # Per-feature length
            sql = f"""
SELECT
    id,
    name,
    ST_Length(geom::geography) * %(conversion)s as length,
    %(unit_name)s as unit,
    ST_AsGeoJSON(geom) as geometry
FROM {table}
{where_clause}
ORDER BY length DESC
LIMIT %(limit)s
"""

        return sql.strip(), {
            "output_name": output_name,
            "conversion": conversion,
            "unit_name": unit_name,
            "limit": intent.limit,
            **where_params,
        }

    # =========================================================================
    # Dissolve Operation
    # =========================================================================

    def _build_dissolve(self, intent: OperationIntent) -> tuple[str, dict[str, Any]]:
        """Build dissolve operation SQL (merge by attribute)."""
        params_obj = intent.parameters
        if isinstance(params_obj, dict):
            params_obj = DissolveParameters(**params_obj)

        table = self._get_table_name(intent.source_layer)
        where_clause, where_params = self._build_where(intent.source_filter)

        # Validate group_by column
        if not _is_valid_identifier(params_obj.group_by):
            raise ValueError(f"Invalid group_by column: {params_obj.group_by}")

        group_col = params_obj.group_by

        # Build aggregation columns
        agg_columns = [group_col, "COUNT(*) as feature_count"]

        for agg in params_obj.aggregations:
            if not _is_valid_identifier(agg.column):
                raise ValueError(f"Invalid aggregation column: {agg.column}")
            alias = agg.alias or f"{agg.function.value.lower()}_{agg.column}"
            agg_columns.append(f"{agg.function.value}({agg.column}) as {alias}")

        agg_columns.append("ST_AsGeoJSON(ST_Union(geom)) as geometry")

        select_cols = ",\n    ".join(agg_columns)

        sql = f"""
SELECT
    {select_cols}
FROM {table}
{where_clause}
GROUP BY {group_col}
LIMIT %(limit)s
"""

        return sql.strip(), {"limit": intent.limit, **where_params}

    # =========================================================================
    # Clip Operation
    # =========================================================================

    def _build_clip(self, intent: OperationIntent) -> tuple[str, dict[str, Any]]:
        """Build clip operation SQL (cut features to boundary)."""
        params_obj = intent.parameters
        if isinstance(params_obj, dict):
            params_obj = ClipParameters(**params_obj)

        source_table = self._get_table_name(intent.source_layer)
        clip_table = self._get_table_name(params_obj.clip_layer)

        source_where, source_params = self._build_where(
            intent.source_filter, alias="s", prefix="s_"
        )
        clip_where, clip_params = self._build_where(
            params_obj.clip_filter, alias="c", prefix="c_"
        )

        # Build WHERE conditions
        where_parts = ["NOT ST_IsEmpty(ST_Intersection(s.geom, c.geom))"]
        if source_where:
            where_parts.append(source_where.replace("WHERE ", ""))
        if clip_where:
            where_parts.append(clip_where.replace("WHERE ", ""))

        where_clause = "WHERE " + "\n  AND ".join(where_parts)

        sql = f"""
SELECT
    s.id,
    s.name,
    ST_AsGeoJSON(ST_Intersection(s.geom, c.geom)) as geometry
FROM {source_table} s
INNER JOIN {clip_table} c ON ST_Intersects(s.geom, c.geom)
{where_clause}
LIMIT %(limit)s
"""

        return sql.strip(), {
            "limit": intent.limit,
            **source_params,
            **clip_params,
        }

    # =========================================================================
    # Difference Operation
    # =========================================================================

    def _build_difference(self, intent: OperationIntent) -> tuple[str, dict[str, Any]]:
        """Build difference operation SQL (subtract geometries)."""
        params_obj = intent.parameters
        if isinstance(params_obj, dict):
            params_obj = DifferenceParameters(**params_obj)

        source_table = self._get_table_name(intent.source_layer)
        subtract_table = self._get_table_name(params_obj.subtract_layer)

        source_where, source_params = self._build_where(
            intent.source_filter, alias="s", prefix="s_"
        )
        subtract_where, subtract_params = self._build_where(
            params_obj.subtract_filter, alias="sub", prefix="sub_"
        )

        # Build WHERE for subtract layer (in subquery)
        subtract_where_clause = ""
        if subtract_where:
            subtract_where_clause = subtract_where.replace("WHERE ", "AND ")

        # Build WHERE for source layer
        source_where_clause = source_where if source_where else ""

        sql = f"""
SELECT
    s.id,
    s.name,
    ST_AsGeoJSON(
        ST_Difference(
            s.geom,
            COALESCE(
                (SELECT ST_Union(sub.geom)
                 FROM {subtract_table} sub
                 WHERE ST_Intersects(s.geom, sub.geom) {subtract_where_clause}),
                ST_GeomFromText('POLYGON EMPTY', 4326)
            )
        )
    ) as geometry
FROM {source_table} s
{source_where_clause}
LIMIT %(limit)s
"""

        return sql.strip(), {
            "limit": intent.limit,
            **source_params,
            **subtract_params,
        }

    # =========================================================================
    # Convex Hull Operation
    # =========================================================================

    def _build_convex_hull(self, intent: OperationIntent) -> tuple[str, dict[str, Any]]:
        """Build convex hull operation SQL."""
        params_obj = intent.parameters
        if isinstance(params_obj, dict):
            params_obj = ConvexHullParameters(**params_obj)

        table = self._get_table_name(intent.source_layer)
        output_name = intent.output_name or "convex_hull"
        where_clause, where_params = self._build_where(intent.source_filter)

        if params_obj.aggregate:
            # Single convex hull from all features
            sql = f"""
SELECT
    %(output_name)s as name,
    COUNT(*) as feature_count,
    ST_AsGeoJSON(ST_ConvexHull(ST_Collect(geom))) as geometry
FROM {table}
{where_clause}
LIMIT 1
"""
        else:
            # Per-feature convex hull
            sql = f"""
SELECT
    id,
    name,
    ST_AsGeoJSON(ST_ConvexHull(geom)) as geometry
FROM {table}
{where_clause}
LIMIT %(limit)s
"""

        return sql.strip(), {
            "output_name": output_name,
            "limit": intent.limit,
            **where_params,
        }


@lru_cache(maxsize=1)
def get_operation_sql_builder() -> OperationSQLBuilder:
    """
    Get or create the OperationSQLBuilder singleton.

    Note: Requires security_guard, so this is a convenience
    for when the guard is already available via DI.
    """
    # Import here to avoid circular imports
    from app.services.gis.security import get_operation_security_guard

    return OperationSQLBuilder(get_operation_security_guard())
