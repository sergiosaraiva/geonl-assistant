"""
Base class for observatory data ingestion.

Provides common functionality for:
- Creating PostGIS tables from GeoDataFrames
- Validating and fixing geometries
- Updating catalog metadata
- Transaction management
"""
import logging
import re
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import geopandas as gpd
from shapely.validation import make_valid
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.observatory import DatasetTier, ObservatoryDataset

logger = logging.getLogger(__name__)


class IngestionError(Exception):
    """Base exception for ingestion errors."""
    pass


class ValidationError(IngestionError):
    """Raised when data validation fails."""
    pass


class TableCreationError(IngestionError):
    """Raised when table creation fails."""
    pass


class BaseIngestion(ABC):
    """
    Base class for ingesting geospatial data into the observatory.

    Subclasses must implement:
    - fetch_data(): Download/load data from external source
    - transform_data(): Transform raw data to GeoDataFrame
    - get_schema(): Return column definitions for the dataset

    The base class provides:
    - validate_and_fix_geometries(): Fix invalid geometries
    - create_table(): Create PostGIS table
    - insert_data(): Insert GeoDataFrame data
    - update_catalog(): Update catalog metadata
    """

    def __init__(
        self,
        dataset_slug: str,
        category: str,
        name: str,
        description: str,
        source: str,
        tier: DatasetTier = DatasetTier.FREE,
        license: str | None = None,
        source_url: str | None = None,
        tags: list[str] | None = None,
        update_frequency: str | None = None,
    ):
        """
        Initialize the ingestion job.

        Args:
            dataset_slug: Unique slug for the dataset
            category: Dataset category
            name: Human-readable name
            description: Dataset description
            source: Data source name
            tier: Access tier (free, pro, enterprise)
            license: Data license
            source_url: URL to source data
            tags: Tags for search
            update_frequency: How often data is updated
        """
        self.dataset_slug = dataset_slug
        self.category = category
        self.name = name
        self.description = description
        self.source = source
        self.tier = tier
        self.license = license
        self.source_url = source_url
        self.tags = tags or []
        self.update_frequency = update_frequency

    @property
    def table_name(self) -> str:
        """Get the PostGIS table name for this dataset."""
        safe_category = self.category.lower().replace("-", "_").replace(" ", "_")
        safe_slug = self.dataset_slug.lower().replace("-", "_").replace(" ", "_")
        return f"observatory_{safe_category}_{safe_slug}"

    @abstractmethod
    async def fetch_data(self) -> Any:
        """
        Fetch raw data from external source.

        Returns:
            Raw data in source format
        """
        pass

    @abstractmethod
    def transform_data(self, raw_data: Any) -> gpd.GeoDataFrame:
        """
        Transform raw data to GeoDataFrame.

        Args:
            raw_data: Data from fetch_data()

        Returns:
            GeoDataFrame with geometry column
        """
        pass

    @abstractmethod
    def get_schema(self) -> list[dict[str, Any]]:
        """
        Get column schema definitions.

        Returns:
            List of column definitions with name, type, description
        """
        pass

    def validate_and_fix_geometries(self, gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """
        Validate and fix geometries in a GeoDataFrame.

        Args:
            gdf: GeoDataFrame to validate

        Returns:
            GeoDataFrame with valid geometries
        """
        if gdf.empty:
            return gdf

        # Count invalid geometries
        invalid_mask = ~gdf.geometry.is_valid
        invalid_count = invalid_mask.sum()

        if invalid_count > 0:
            logger.warning(f"Found {invalid_count} invalid geometries, attempting to fix...")

            # Fix invalid geometries
            gdf.loc[invalid_mask, "geometry"] = gdf.loc[invalid_mask, "geometry"].apply(
                make_valid
            )

            # Check again
            still_invalid = (~gdf.geometry.is_valid).sum()
            if still_invalid > 0:
                logger.warning(f"{still_invalid} geometries still invalid after fix, removing...")
                gdf = gdf[gdf.geometry.is_valid]

        # Ensure CRS is WGS84
        if gdf.crs is None:
            logger.warning("No CRS detected, assuming EPSG:4326")
            gdf = gdf.set_crs(epsg=4326)
        elif gdf.crs.to_epsg() != 4326:
            logger.info(f"Converting from {gdf.crs} to EPSG:4326")
            gdf = gdf.to_crs(epsg=4326)

        # Remove null geometries
        null_geom = gdf.geometry.isna().sum()
        if null_geom > 0:
            logger.warning(f"Removing {null_geom} rows with null geometry")
            gdf = gdf[~gdf.geometry.isna()]

        return gdf

    async def create_table(self, db: AsyncSession, gdf: gpd.GeoDataFrame) -> None:
        """
        Create PostGIS table for the dataset.

        Args:
            db: Database session
            gdf: GeoDataFrame with sample data for schema inference
        """
        # Detect geometry type
        geom_type = self._detect_geometry_type(gdf)
        columns = self._gdf_to_columns(gdf)

        # Build column definitions
        col_defs = []
        for col in columns:
            pg_type = self._python_type_to_pg(col["type"])
            col_defs.append(f'"{col["name"]}" {pg_type}')

        columns_sql = ",\n    ".join(col_defs) if col_defs else ""
        if columns_sql:
            columns_sql = ",\n    " + columns_sql

        # Drop existing table if exists
        await db.execute(text(f"DROP TABLE IF EXISTS {self.table_name}"))

        # Create table
        sql = f"""
            CREATE TABLE {self.table_name} (
                id SERIAL PRIMARY KEY,
                geom GEOMETRY({geom_type}, 4326) NOT NULL{columns_sql},
                created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
            )
        """

        try:
            await db.execute(text(sql))
            logger.info(f"Created table {self.table_name}")

            # Create spatial index
            idx_name = f"idx_{self.table_name}_geom"
            await db.execute(
                text(f"CREATE INDEX {idx_name} ON {self.table_name} USING GIST (geom)")
            )
            logger.info(f"Created spatial index {idx_name}")

        except Exception as e:
            logger.error(f"Failed to create table {self.table_name}: {e}")
            raise TableCreationError(f"Failed to create table: {e}") from e

    async def insert_data(
        self,
        db: AsyncSession,
        gdf: gpd.GeoDataFrame,
        batch_size: int = 1000,
    ) -> int:
        """
        Insert GeoDataFrame data into the table.

        Args:
            db: Database session
            gdf: GeoDataFrame to insert
            batch_size: Number of rows per batch

        Returns:
            Number of rows inserted
        """
        if gdf.empty:
            return 0

        # Get column names (excluding geometry and id)
        columns = [c for c in gdf.columns if c != "geometry" and c != "id"]
        db_columns = ["geom"] + [f'"{c}"' for c in columns]

        # Build INSERT statement
        placeholders = ", ".join([f":col{i}" for i in range(len(db_columns))])
        columns_sql = ", ".join(db_columns)
        insert_sql = f"INSERT INTO {self.table_name} ({columns_sql}) VALUES ({placeholders})"

        inserted = 0
        for start in range(0, len(gdf), batch_size):
            batch = gdf.iloc[start : start + batch_size]

            for _, row in batch.iterrows():
                params = {"col0": row.geometry.wkt}
                for i, col in enumerate(columns, start=1):
                    val = row.get(col)
                    # Handle NaN/None
                    if val is None or (isinstance(val, float) and val != val):
                        params[f"col{i}"] = None
                    else:
                        params[f"col{i}"] = val

                await db.execute(text(insert_sql), params)
                inserted += 1

            logger.info(f"Inserted batch: {inserted}/{len(gdf)} rows")

        logger.info(f"Inserted {inserted} features into {self.table_name}")
        return inserted

    async def create_or_update_catalog(
        self,
        db: AsyncSession,
        gdf: gpd.GeoDataFrame,
    ) -> ObservatoryDataset:
        """
        Create or update the dataset in the catalog.

        Args:
            db: Database session
            gdf: GeoDataFrame with data

        Returns:
            ObservatoryDataset record
        """
        from sqlalchemy import select

        # Check if dataset exists
        query = select(ObservatoryDataset).where(
            ObservatoryDataset.slug == self.dataset_slug
        )
        result = await db.execute(query)
        dataset = result.scalar_one_or_none()

        geom_type = self._detect_geometry_type(gdf)
        schema = self.get_schema()

        # Get sample data
        sample = self._get_sample_geojson(gdf, limit=5)

        if dataset:
            # Update existing
            dataset.name = self.name
            dataset.description = self.description
            dataset.category = self.category
            dataset.source = self.source
            dataset.source_url = self.source_url
            dataset.license = self.license
            dataset.tier = self.tier.value
            dataset.geometry_type = geom_type
            dataset.row_count = len(gdf)
            dataset.update_frequency = self.update_frequency
            dataset.last_updated = datetime.now(UTC)
            dataset.schema = schema
            dataset.tags = self.tags
            dataset.sample_data = sample
            logger.info(f"Updated catalog entry for {self.dataset_slug}")
        else:
            # Create new
            dataset = ObservatoryDataset(
                name=self.name,
                slug=self.dataset_slug,
                description=self.description,
                category=self.category,
                source=self.source,
                source_url=self.source_url,
                license=self.license,
                tier=self.tier.value,
                geometry_type=geom_type,
                row_count=len(gdf),
                update_frequency=self.update_frequency,
                last_updated=datetime.now(UTC),
                schema=schema,
                tags=self.tags,
                sample_data=sample,
                is_active=True,
            )
            db.add(dataset)
            logger.info(f"Created catalog entry for {self.dataset_slug}")

        await db.flush()
        await db.refresh(dataset)
        return dataset

    async def ingest(self, db: AsyncSession) -> ObservatoryDataset:
        """
        Run the full ingestion pipeline.

        1. Fetch data from external source
        2. Transform to GeoDataFrame
        3. Validate and fix geometries
        4. Create PostGIS table
        5. Insert data
        6. Update catalog

        Args:
            db: Database session

        Returns:
            ObservatoryDataset record
        """
        logger.info(f"Starting ingestion for {self.dataset_slug}")

        # Fetch data
        logger.info("Fetching data...")
        raw_data = await self.fetch_data()

        # Transform
        logger.info("Transforming data...")
        gdf = self.transform_data(raw_data)
        logger.info(f"Transformed {len(gdf)} features")

        # Validate
        logger.info("Validating geometries...")
        gdf = self.validate_and_fix_geometries(gdf)
        logger.info(f"Validated {len(gdf)} features")

        if gdf.empty:
            raise ValidationError("No valid features after geometry validation")

        # Create table
        logger.info("Creating table...")
        await self.create_table(db, gdf)

        # Insert data
        logger.info("Inserting data...")
        inserted = await self.insert_data(db, gdf)
        logger.info(f"Inserted {inserted} rows")

        # Update catalog
        logger.info("Updating catalog...")
        dataset = await self.create_or_update_catalog(db, gdf)

        logger.info(f"Ingestion complete for {self.dataset_slug}")
        return dataset

    def _detect_geometry_type(self, gdf: gpd.GeoDataFrame) -> str:
        """Detect the primary geometry type in a GeoDataFrame."""
        if gdf.empty:
            return "GEOMETRY"

        geom_types = gdf.geometry.geom_type.value_counts()
        primary_type = geom_types.index[0] if len(geom_types) > 0 else "Geometry"

        # Map to PostGIS types
        type_mapping = {
            "Point": "Point",
            "MultiPoint": "MultiPoint",
            "LineString": "LineString",
            "MultiLineString": "MultiLineString",
            "Polygon": "Polygon",
            "MultiPolygon": "MultiPolygon",
            "GeometryCollection": "GeometryCollection",
        }

        return type_mapping.get(primary_type, "Geometry")

    def _gdf_to_columns(self, gdf: gpd.GeoDataFrame) -> list[dict[str, str]]:
        """Extract column definitions from a GeoDataFrame."""
        columns = []
        for col in gdf.columns:
            if col == "geometry":
                continue

            dtype = str(gdf[col].dtype)
            col_type = self._dtype_to_simple(dtype)
            columns.append({"name": col, "type": col_type})

        return columns

    def _dtype_to_simple(self, dtype: str) -> str:
        """Convert pandas dtype to simple type string."""
        if "int" in dtype.lower():
            return "integer"
        elif "float" in dtype.lower():
            return "float"
        elif "bool" in dtype.lower():
            return "boolean"
        elif "datetime" in dtype.lower():
            return "datetime"
        else:
            return "string"

    def _python_type_to_pg(self, py_type: str) -> str:
        """Convert Python type to PostgreSQL type."""
        mapping = {
            "string": "TEXT",
            "integer": "INTEGER",
            "float": "DOUBLE PRECISION",
            "boolean": "BOOLEAN",
            "datetime": "TIMESTAMP WITH TIME ZONE",
        }
        return mapping.get(py_type, "TEXT")

    def _get_sample_geojson(self, gdf: gpd.GeoDataFrame, limit: int = 5) -> dict:
        """Get sample features as GeoJSON."""
        if gdf.empty:
            return {"type": "FeatureCollection", "features": []}

        sample = gdf.head(limit)
        # Use to_json instead of __geo_interface__ to avoid serialization issues
        return gpd.GeoDataFrame(sample, geometry="geometry").to_geo_dict()
