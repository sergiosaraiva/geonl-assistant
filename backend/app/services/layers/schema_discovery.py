"""
SchemaDiscovery - Analyze GeoDataFrames and infer column schemas.

Discovers:
- Column types (string, int, float, bool, date, datetime)
- Geometry type (Point, Polygon, etc.)
- Bounding box
- Sample values
"""
import logging
import re
from datetime import date, datetime
from functools import lru_cache
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd

from app.schemas.layers import BoundsSchema, ColumnSchema, ColumnType, GeometryType

logger = logging.getLogger(__name__)

# PostgreSQL type mappings
PANDAS_TO_PG_TYPE = {
    "int64": "INTEGER",
    "int32": "INTEGER",
    "int16": "SMALLINT",
    "int8": "SMALLINT",
    "float64": "DOUBLE PRECISION",
    "float32": "REAL",
    "bool": "BOOLEAN",
    "datetime64[ns]": "TIMESTAMP WITH TIME ZONE",
    "datetime64[ns, UTC]": "TIMESTAMP WITH TIME ZONE",
    "object": "TEXT",
    "string": "TEXT",
    "category": "TEXT",
}

# Shapely geometry type to PostGIS type
GEOM_TYPE_MAP = {
    "Point": GeometryType.POINT,
    "LineString": GeometryType.LINESTRING,
    "Polygon": GeometryType.POLYGON,
    "MultiPoint": GeometryType.MULTIPOINT,
    "MultiLineString": GeometryType.MULTILINESTRING,
    "MultiPolygon": GeometryType.MULTIPOLYGON,
    "GeometryCollection": GeometryType.GEOMETRYCOLLECTION,
}

# Column type inference
PANDAS_TO_COLUMN_TYPE = {
    "int64": ColumnType.INTEGER,
    "int32": ColumnType.INTEGER,
    "int16": ColumnType.INTEGER,
    "int8": ColumnType.INTEGER,
    "float64": ColumnType.FLOAT,
    "float32": ColumnType.FLOAT,
    "bool": ColumnType.BOOLEAN,
    "datetime64[ns]": ColumnType.DATETIME,
    "datetime64[ns, UTC]": ColumnType.DATETIME,
    "object": ColumnType.STRING,
    "string": ColumnType.STRING,
    "category": ColumnType.STRING,
}


class SchemaDiscovery:
    """
    Discover and infer schema from GeoDataFrame.

    Analyzes a GeoDataFrame to extract:
    - Column names, types, and nullability
    - Sample values for preview
    - Geometry type (Point, Polygon, etc.)
    - Bounding box
    """

    def __init__(self, max_sample_values: int = 3):
        """
        Initialize SchemaDiscovery.

        Args:
            max_sample_values: Maximum sample values to extract per column
        """
        self.max_sample_values = max_sample_values

    def discover_schema(self, gdf: gpd.GeoDataFrame) -> list[ColumnSchema]:
        """
        Analyze GeoDataFrame and infer column schemas.

        Args:
            gdf: GeoDataFrame to analyze

        Returns:
            List of ColumnSchema for each non-geometry column
        """
        columns = []

        for col_name in gdf.columns:
            # Skip geometry column
            if col_name == gdf.geometry.name or col_name == "geometry":
                continue

            col_schema = self._analyze_column(gdf, col_name)
            columns.append(col_schema)

        return columns

    def detect_geometry_type(self, gdf: gpd.GeoDataFrame) -> GeometryType:
        """
        Detect the dominant geometry type in the GeoDataFrame.

        Args:
            gdf: GeoDataFrame to analyze

        Returns:
            GeometryType enum value
        """
        if len(gdf) == 0:
            return GeometryType.POINT  # Default

        # Get geometry types
        geom_types = gdf.geometry.geom_type.value_counts()

        if len(geom_types) == 0:
            return GeometryType.POINT

        # Get most common type
        most_common = geom_types.index[0]

        return GEOM_TYPE_MAP.get(most_common, GeometryType.GEOMETRYCOLLECTION)

    def calculate_bounds(self, gdf: gpd.GeoDataFrame) -> BoundsSchema | None:
        """
        Calculate the bounding box of all geometries.

        Args:
            gdf: GeoDataFrame to analyze

        Returns:
            BoundsSchema or None if no valid geometries
        """
        if len(gdf) == 0 or gdf.geometry.is_empty.all():
            return None

        bounds = gdf.total_bounds  # [minx, miny, maxx, maxy]

        # Check for invalid bounds
        if any(np.isnan(bounds)) or any(np.isinf(bounds)):
            return None

        return BoundsSchema(
            minx=float(bounds[0]),
            miny=float(bounds[1]),
            maxx=float(bounds[2]),
            maxy=float(bounds[3]),
        )

    def get_postgres_type(self, dtype: str) -> str:
        """
        Get PostgreSQL column type for a pandas dtype.

        Args:
            dtype: Pandas dtype string

        Returns:
            PostgreSQL type string
        """
        dtype_str = str(dtype)
        return PANDAS_TO_PG_TYPE.get(dtype_str, "TEXT")

    def generate_table_ddl(
        self,
        table_name: str,
        columns: list[ColumnSchema],
        geometry_type: GeometryType,
        srid: int = 4326,
    ) -> str:
        """
        Generate CREATE TABLE DDL for a layer.

        Args:
            table_name: Name for the table
            columns: Column schemas
            geometry_type: Geometry type
            srid: Spatial reference ID

        Returns:
            SQL CREATE TABLE statement
        """
        lines = [
            f"CREATE TABLE {table_name} (",
            "    id SERIAL PRIMARY KEY,",
            f"    geom GEOMETRY({geometry_type.value}, {srid}) NOT NULL,",
        ]

        for col in columns:
            pg_type = self._column_type_to_pg(col.type)
            nullable = "" if col.nullable else " NOT NULL"
            # Sanitize column name
            safe_name = self._sanitize_column_name(col.name)
            lines.append(f"    {safe_name} {pg_type}{nullable},")

        lines.append("    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()")
        lines.append(");")

        return "\n".join(lines)

    def _analyze_column(self, gdf: gpd.GeoDataFrame, col_name: str) -> ColumnSchema:
        """Analyze a single column."""
        series = gdf[col_name]

        # Determine type
        col_type = self._infer_type(series)

        # Check nullability
        nullable = series.isna().any()

        # Get sample values
        sample_values = self._get_sample_values(series)

        # Check for special detection (lat/lon)
        detected_as = self._detect_special_column(col_name, series)

        return ColumnSchema(
            name=col_name,
            type=col_type,
            nullable=nullable,
            sample_values=sample_values,
            detected_as=detected_as,
        )

    def _infer_type(self, series: pd.Series) -> ColumnType:
        """Infer column type from pandas series."""
        dtype_str = str(series.dtype)

        # Check pandas dtype first
        if dtype_str in PANDAS_TO_COLUMN_TYPE:
            return PANDAS_TO_COLUMN_TYPE[dtype_str]

        # For object dtype, analyze values
        if dtype_str == "object":
            return self._infer_object_type(series)

        return ColumnType.UNKNOWN

    def _infer_object_type(self, series: pd.Series) -> ColumnType:
        """Infer type for object (mixed) columns by sampling values."""
        non_null = series.dropna()
        if len(non_null) == 0:
            return ColumnType.STRING

        sample = non_null.head(100)

        # Check if all values are of a specific type
        type_counts = {"int": 0, "float": 0, "bool": 0, "date": 0, "datetime": 0, "str": 0}

        for val in sample:
            if isinstance(val, bool):
                type_counts["bool"] += 1
            elif isinstance(val, int):
                type_counts["int"] += 1
            elif isinstance(val, float):
                type_counts["float"] += 1
            elif isinstance(val, datetime):
                type_counts["datetime"] += 1
            elif isinstance(val, date):
                type_counts["date"] += 1
            elif isinstance(val, str):
                # Try to parse as number or date
                val_stripped = val.strip()

                # Try int
                if re.match(r"^-?\d+$", val_stripped):
                    type_counts["int"] += 1
                # Try float
                elif re.match(r"^-?\d+\.?\d*$", val_stripped):
                    type_counts["float"] += 1
                # Try bool
                elif val_stripped.lower() in ("true", "false", "yes", "no", "1", "0"):
                    type_counts["bool"] += 1
                else:
                    type_counts["str"] += 1
            else:
                type_counts["str"] += 1

        # Determine dominant type (>80% of values)
        total = sum(type_counts.values())
        if total == 0:
            return ColumnType.STRING

        for type_name, count in type_counts.items():
            if count / total >= 0.8:
                return {
                    "int": ColumnType.INTEGER,
                    "float": ColumnType.FLOAT,
                    "bool": ColumnType.BOOLEAN,
                    "date": ColumnType.DATE,
                    "datetime": ColumnType.DATETIME,
                    "str": ColumnType.STRING,
                }[type_name]

        return ColumnType.STRING

    def _get_sample_values(self, series: pd.Series) -> list[Any]:
        """Get sample non-null values from series."""
        non_null = series.dropna()
        if len(non_null) == 0:
            return []

        # Get unique values if possible
        unique = non_null.unique()
        samples = list(unique[: self.max_sample_values])

        # Convert numpy types to Python types for JSON serialization
        return [self._to_python_type(v) for v in samples]

    def _to_python_type(self, val: Any) -> Any:
        """Convert numpy/pandas types to Python native types."""
        if isinstance(val, (np.integer,)):
            return int(val)
        elif isinstance(val, (np.floating,)):
            return float(val)
        elif isinstance(val, np.bool_):
            return bool(val)
        elif isinstance(val, np.ndarray):
            return val.tolist()
        elif pd.isna(val):
            return None
        return val

    def _detect_special_column(self, col_name: str, series: pd.Series) -> str | None:
        """Detect if column is a special type (latitude, longitude)."""
        col_lower = col_name.lower()

        # Check if it's a coordinate column
        lat_patterns = ["lat", "latitude", "y_coord", "ycoord"]
        lon_patterns = ["lon", "lng", "long", "longitude", "x_coord", "xcoord"]

        for pattern in lat_patterns:
            if pattern in col_lower:
                # Verify values look like latitude (-90 to 90)
                if self._looks_like_latitude(series):
                    return "latitude"

        for pattern in lon_patterns:
            if pattern in col_lower:
                # Verify values look like longitude (-180 to 180)
                if self._looks_like_longitude(series):
                    return "longitude"

        return None

    def _looks_like_latitude(self, series: pd.Series) -> bool:
        """Check if series values look like latitude values."""
        try:
            numeric = pd.to_numeric(series, errors="coerce")
            non_null = numeric.dropna()
            if len(non_null) == 0:
                return False
            # Most latitude values should be in valid range
            valid = ((non_null >= -90) & (non_null <= 90)).mean()
            return valid > 0.9
        except Exception:
            return False

    def _looks_like_longitude(self, series: pd.Series) -> bool:
        """Check if series values look like longitude values."""
        try:
            numeric = pd.to_numeric(series, errors="coerce")
            non_null = numeric.dropna()
            if len(non_null) == 0:
                return False
            # Most longitude values should be in valid range
            valid = ((non_null >= -180) & (non_null <= 180)).mean()
            return valid > 0.9
        except Exception:
            return False

    def _column_type_to_pg(self, col_type: ColumnType | str) -> str:
        """Convert ColumnType to PostgreSQL type."""
        if isinstance(col_type, str):
            col_type = ColumnType(col_type)

        mapping = {
            ColumnType.STRING: "TEXT",
            ColumnType.INTEGER: "INTEGER",
            ColumnType.FLOAT: "DOUBLE PRECISION",
            ColumnType.BOOLEAN: "BOOLEAN",
            ColumnType.DATE: "DATE",
            ColumnType.DATETIME: "TIMESTAMP WITH TIME ZONE",
            ColumnType.GEOMETRY: "GEOMETRY",
            ColumnType.UNKNOWN: "TEXT",
        }
        return mapping.get(col_type, "TEXT")

    def _sanitize_column_name(self, name: str) -> str:
        """Sanitize column name for PostgreSQL."""
        # Replace invalid characters with underscore
        sanitized = re.sub(r"[^a-zA-Z0-9_]", "_", name)
        # Ensure starts with letter or underscore
        if sanitized and sanitized[0].isdigit():
            sanitized = "_" + sanitized
        # Lowercase for consistency
        return sanitized.lower()


@lru_cache(maxsize=1)
def get_schema_discovery() -> SchemaDiscovery:
    """Get or create the SchemaDiscovery singleton."""
    return SchemaDiscovery()
