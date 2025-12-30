"""
Query Builder - Converts QueryIntent to parameterized PostGIS SQL.

SECURITY CRITICAL: All queries use parameterized statements.
Never concatenate user input directly into SQL.
"""
import json
import logging
import re
from functools import lru_cache
from typing import Any

from app.schemas.query import Filter, FilterOperator, QueryIntent, SpatialContext, SpatialPredicate

logger = logging.getLogger(__name__)


# Column allowlists per table (SECURITY)
ALLOWED_COLUMNS: dict[str, frozenset[str]] = {
    "geo_parks": frozenset([
        "id", "name", "park_type", "area_acres", "city", "state",
        "geom", "created_at", "updated_at"
    ]),
    "geo_restaurants": frozenset([
        "id", "name", "cuisine", "rating", "price_range", "address", "city",
        "state", "geom", "created_at", "updated_at"
    ]),
    "geo_hospitals": frozenset([
        "id", "name", "hospital_type", "beds", "emergency_services", "address",
        "city", "state", "geom", "created_at", "updated_at"
    ]),
    "geo_districts": frozenset([
        "id", "name", "district_type", "population", "city",
        "state", "geom", "created_at", "updated_at"
    ]),
    "geo_flood_zones": frozenset([
        "id", "zone_id", "flood_zone", "zone_subtype", "risk_level",
        "geom", "created_at", "updated_at"
    ]),
}

# Valid SQL identifier pattern
_IDENTIFIER_PATTERN = re.compile(r'^[a-zA-Z_][a-zA-Z0-9_]*$')


def _is_valid_identifier(name: str) -> bool:
    """Check if name is a valid SQL identifier."""
    return bool(_IDENTIFIER_PATTERN.match(name)) and len(name) <= 64


class QueryBuilder:
    """Builds parameterized PostGIS SQL from QueryIntent."""

    # Default allowed tables (security allowlist)
    DEFAULT_ALLOWED_TABLES = frozenset([
        "geo_parks",
        "geo_restaurants",
        "geo_hospitals",
        "geo_districts",
        "geo_flood_zones",
    ])

    # For backward compatibility
    ALLOWED_TABLES = DEFAULT_ALLOWED_TABLES

    # Spatial predicate templates
    SPATIAL_PREDICATES = {
        SpatialPredicate.WITHIN: "ST_Within({a}.geom, {b}.geom)",
        SpatialPredicate.CONTAINS: "ST_Contains({a}.geom, {b}.geom)",
        SpatialPredicate.INTERSECTS: "ST_Intersects({a}.geom, {b}.geom)",
        SpatialPredicate.DWITHIN: "ST_DWithin({a}.geom::geography, {b}.geom::geography, :distance)",
        "within": "ST_Within({a}.geom, {b}.geom)",
        "contains": "ST_Contains({a}.geom, {b}.geom)",
        "intersects": "ST_Intersects({a}.geom, {b}.geom)",
        "dwithin": "ST_DWithin({a}.geom::geography, {b}.geom::geography, :distance)",
    }

    def __init__(self):
        self._param_counter = 0
        self._params: dict[str, Any] = {}
        self._current_table: str | None = None
        self._spatial_context: SpatialContext | None = None

    def _next_param(self, prefix: str = "p") -> str:
        """Generate unique parameter name."""
        self._param_counter += 1
        return f"{prefix}_{self._param_counter}"

    def _reset(self):
        """Reset state for new query."""
        self._param_counter = 0
        self._params = {}
        self._current_table = None
        self._spatial_context = None

    def _validate_column(self, column: str, table: str) -> None:
        """
        Validate column name against allowlist.

        For user tables (geo_user_*), only validates identifier format since
        columns are dynamic. For default tables, checks against allowlist.

        Raises:
            ValueError: If column is not allowed for the table
        """
        if not _is_valid_identifier(column):
            raise ValueError(f"Invalid column name format: {column}")

        # Skip allowlist check for user tables - they have dynamic columns
        # Just validate the identifier format above for SQL injection prevention
        if table.startswith("geo_user_"):
            return

        allowed = ALLOWED_COLUMNS.get(table, frozenset())
        if column not in allowed and column != "*":
            raise ValueError(f"Column '{column}' not allowed for table '{table}'")

    def build(
        self,
        intent: QueryIntent,
        allowed_tables: frozenset[str] | None = None,
        spatial_context: SpatialContext | None = None,
    ) -> tuple[str, dict[str, Any]]:
        """
        Build parameterized SQL from QueryIntent.

        Args:
            intent: Parsed query intent
            allowed_tables: Optional set of allowed table names. If provided,
                          overrides the default ALLOWED_TABLES. This enables
                          building queries for user-uploaded layers.
            spatial_context: Optional spatial context from visual query builder
                           (drawn geometry, selected features, buffer)

        Returns:
            Tuple of (sql_string, parameters_dict)

        Raises:
            ValueError: If target_layer is not in allowlist or columns are invalid
        """
        self._reset()
        self._spatial_context = spatial_context

        # Determine which tables are allowed
        tables_to_check = allowed_tables if allowed_tables is not None else self.ALLOWED_TABLES

        # Validate target layer
        if intent.target_layer not in tables_to_check:
            raise ValueError(f"Invalid target layer: {intent.target_layer}")

        self._current_table = intent.target_layer

        # Validate columns if specified (skip for user tables - they're dynamic)
        # User tables start with "geo_user_"
        if intent.columns != ["*"] and not intent.target_layer.startswith("geo_user_"):
            for col in intent.columns:
                self._validate_column(col, intent.target_layer)

        # Build query parts
        select_clause = self._build_select(intent)
        from_clause = self._build_from(intent, allowed_tables=tables_to_check)
        where_clause = self._build_where(intent)
        order_clause = self._build_order(intent)
        limit_clause = self._build_limit(intent)

        # Assemble query
        sql_parts = [select_clause, from_clause]
        if where_clause:
            sql_parts.append(where_clause)
        if order_clause:
            sql_parts.append(order_clause)
        sql_parts.append(limit_clause)

        sql = "\n".join(sql_parts)

        logger.debug(f"Built SQL: {sql}")
        logger.debug(f"Parameters: {self._params}")

        return sql, self._params

    def _build_select(self, intent: QueryIntent) -> str:
        """Build SELECT clause with GeoJSON geometry."""
        alias = "t"

        if intent.columns == ["*"]:
            # Select all columns plus geometry as GeoJSON
            return f"SELECT {alias}.*, ST_AsGeoJSON({alias}.geom) as geojson"
        else:
            # Select specific columns plus geometry (already validated)
            cols = ", ".join(f"{alias}.{col}" for col in intent.columns)
            return f"SELECT {cols}, ST_AsGeoJSON({alias}.geom) as geojson"

    def _build_from(
        self,
        intent: QueryIntent,
        allowed_tables: frozenset[str] | None = None,
    ) -> str:
        """
        Build FROM clause with optional spatial join.

        Args:
            intent: Parsed query intent
            allowed_tables: Optional set of allowed table names. If provided,
                          overrides the default ALLOWED_TABLES for reference
                          layer validation. This enables spatial queries between
                          user-uploaded layers and default layers.

        Returns:
            FROM clause string
        """
        alias = "t"
        ref_alias = "r"

        if intent.spatial_relation:
            sr = intent.spatial_relation

            # If using drawn geometry or selected feature, no join needed
            if sr.use_drawn_geometry or sr.use_selected_feature:
                return f"FROM {intent.target_layer} {alias}"

            # Traditional reference layer join
            ref_layer = sr.reference_layer
            if not ref_layer:
                # No reference layer and no spatial context - just target table
                return f"FROM {intent.target_layer} {alias}"

            # Validate reference layer against appropriate allowlist
            tables_to_check = allowed_tables if allowed_tables is not None else self.ALLOWED_TABLES
            if ref_layer not in tables_to_check:
                raise ValueError(f"Invalid reference layer: {ref_layer}")

            return f"FROM {intent.target_layer} {alias}, {ref_layer} {ref_alias}"
        else:
            return f"FROM {intent.target_layer} {alias}"

    def _build_where(self, intent: QueryIntent) -> str:
        """Build WHERE clause with filters and spatial predicate."""
        alias = "t"
        ref_alias = "r"
        conditions = []

        # Add attribute filters
        for f in intent.filters:
            # Validate column name
            self._validate_column(f.column, intent.target_layer)
            cond = self._build_filter_condition(alias, f)
            conditions.append(cond)

        # Add spatial relationship
        if intent.spatial_relation:
            sr = intent.spatial_relation

            # Handle spatial context (drawn geometry or selected feature)
            if sr.use_drawn_geometry or sr.use_selected_feature:
                spatial_cond = self._build_spatial_context_condition(intent, alias)
                if spatial_cond:
                    conditions.append(spatial_cond)
            else:
                # Traditional reference layer spatial query
                # Add reference filter (e.g., "name ILIKE '%Central Park%'")
                if sr.reference_filter and sr.reference_layer:
                    rf = sr.reference_filter
                    # Validate reference column
                    self._validate_column(rf.column, sr.reference_layer)
                    param_name = self._next_param("ref")
                    self._params[param_name] = rf.value
                    conditions.append(f"{ref_alias}.{rf.column} {rf.operator} :{param_name}")

                # Add spatial predicate
                predicate_key = sr.predicate
                if predicate_key in self.SPATIAL_PREDICATES:
                    predicate_template = self.SPATIAL_PREDICATES[predicate_key]
                    spatial_cond = predicate_template.format(a=alias, b=ref_alias)

                    # Add distance parameter for dwithin
                    if "dwithin" in str(predicate_key).lower() and sr.distance_meters:
                        self._params["distance"] = sr.distance_meters

                    conditions.append(spatial_cond)

        if conditions:
            return "WHERE " + "\n  AND ".join(conditions)
        return ""

    def _build_spatial_context_condition(
        self,
        intent: QueryIntent,
        alias: str,
    ) -> str | None:
        """
        Build spatial filter condition using spatial context (drawn geometry or selected feature).

        SECURITY: Geometry is passed as parameterized GeoJSON, never concatenated.

        Args:
            intent: Query intent with spatial relation
            alias: Table alias for the target layer

        Returns:
            Spatial condition string or None
        """
        if not self._spatial_context or not intent.spatial_relation:
            return None

        sr = intent.spatial_relation
        predicate = str(sr.predicate).lower() if sr.predicate else "intersects"

        # Handle drawn geometry
        if sr.use_drawn_geometry and self._spatial_context.drawn_geometry:
            drawn = self._spatial_context.drawn_geometry

            # Handle Pydantic model
            if hasattr(drawn, "model_dump"):
                drawn_dict = drawn.model_dump()
            elif hasattr(drawn, "dict"):
                drawn_dict = drawn.dict()
            else:
                drawn_dict = drawn

            geom_type = drawn_dict.get("type")

            if geom_type == "Circle":
                # Circle: use ST_DWithin with center point and radius
                center = drawn_dict.get("center", [0, 0])
                radius = drawn_dict.get("radius_meters", 1000)
                # Use buffer if provided in context
                if self._spatial_context.buffer_meters:
                    radius = self._spatial_context.buffer_meters

                # Create Point GeoJSON for center
                center_geojson = json.dumps({
                    "type": "Point",
                    "coordinates": center,
                })
                self._params["drawn_geom"] = center_geojson
                self._params["distance"] = radius

                return f"ST_DWithin({alias}.geom::geography, ST_SetSRID(ST_GeomFromGeoJSON(:drawn_geom), 4326)::geography, :distance)"

            else:
                # Polygon or other geometry: use ST_Intersects or ST_Within
                geojson = json.dumps({
                    "type": geom_type,
                    "coordinates": drawn_dict.get("coordinates", []),
                })
                self._params["drawn_geom"] = geojson

                if predicate == "within":
                    return f"ST_Within({alias}.geom, ST_SetSRID(ST_GeomFromGeoJSON(:drawn_geom), 4326))"
                else:
                    # Default to intersects for "in this area" type queries
                    return f"ST_Intersects({alias}.geom, ST_SetSRID(ST_GeomFromGeoJSON(:drawn_geom), 4326))"

        # Handle selected feature
        elif sr.use_selected_feature and self._spatial_context.selected_features:
            # Safety check: ensure we have features
            if not self._spatial_context.selected_features:
                logger.warning("use_selected_feature is True but no features available")
                raise ValueError("No features available for spatial query. Please select features from the map.")

            idx = sr.selected_feature_index or 0
            if idx >= len(self._spatial_context.selected_features):
                logger.warning(f"Feature index {idx} out of range (have {len(self._spatial_context.selected_features)} features)")
                raise ValueError(f"Selected feature at index {idx} is not available. Please select features again.")

            feature = self._spatial_context.selected_features[idx]

            # Handle Pydantic model
            if hasattr(feature, "model_dump"):
                feature_dict = feature.model_dump()
            elif hasattr(feature, "dict"):
                feature_dict = feature.dict()
            else:
                feature_dict = feature

            geometry = feature_dict.get("geometry")
            if not geometry:
                logger.warning(f"Selected feature at index {idx} has no geometry")
                raise ValueError(f"Selected feature at index {idx} has no geometry. Cannot perform spatial query.")

            geojson = json.dumps(geometry)
            self._params["selected_geom"] = geojson

            # Determine distance - prefer explicit, then buffer from context, then default
            distance = sr.distance_meters
            if distance is None and self._spatial_context.buffer_meters:
                distance = self._spatial_context.buffer_meters
            if distance is None:
                distance = 1000  # Default 1km for "near"

            if predicate == "dwithin" or predicate == "near":
                self._params["distance"] = distance
                return f"ST_DWithin({alias}.geom::geography, ST_SetSRID(ST_GeomFromGeoJSON(:selected_geom), 4326)::geography, :distance)"
            elif predicate == "within":
                return f"ST_Within({alias}.geom, ST_SetSRID(ST_GeomFromGeoJSON(:selected_geom), 4326))"
            elif predicate == "contains":
                return f"ST_Contains({alias}.geom, ST_SetSRID(ST_GeomFromGeoJSON(:selected_geom), 4326))"
            else:
                # Default to intersects
                return f"ST_Intersects({alias}.geom, ST_SetSRID(ST_GeomFromGeoJSON(:selected_geom), 4326))"

        return None

    def _build_filter_condition(self, alias: str, f: Filter) -> str:
        """Build a single filter condition."""
        param_name = self._next_param("f")

        op = f.operator
        if isinstance(op, FilterOperator):
            op = op.value

        # Handle special operators
        if op.upper() == "IS NULL":
            return f"{alias}.{f.column} IS NULL"
        elif op.upper() == "IS NOT NULL":
            return f"{alias}.{f.column} IS NOT NULL"
        elif op.upper() == "IN":
            # Handle IN with list of values - build explicit parameter list
            values = f.value if isinstance(f.value, list) else [f.value]
            placeholders = []
            for i, val in enumerate(values):
                p_name = f"{param_name}_{i}"
                self._params[p_name] = val
                placeholders.append(f":{p_name}")
            return f"{alias}.{f.column} IN ({', '.join(placeholders)})"
        else:
            self._params[param_name] = f.value
            return f"{alias}.{f.column} {op} :{param_name}"

    def _build_order(self, intent: QueryIntent) -> str:
        """Build ORDER BY clause."""
        if intent.order_by:
            # Validate order column
            self._validate_column(intent.order_by.column, intent.target_layer)
            direction = intent.order_by.direction
            if hasattr(direction, 'value'):
                direction = direction.value
            # Validate direction
            if direction.upper() not in ("ASC", "DESC"):
                direction = "ASC"
            return f"ORDER BY t.{intent.order_by.column} {direction}"
        return ""

    def _build_limit(self, intent: QueryIntent) -> str:
        """Build LIMIT clause."""
        # Always enforce a limit for safety
        limit = min(intent.limit, 1000)
        return f"LIMIT {limit}"


@lru_cache(maxsize=1)
def get_query_builder() -> QueryBuilder:
    """Get or create the QueryBuilder instance (thread-safe via lru_cache)."""
    return QueryBuilder()
