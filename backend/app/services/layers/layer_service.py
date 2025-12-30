"""
LayerService - CRUD operations for user layers and public datasets.

Handles:
- Creating PostGIS tables dynamically
- Inserting features from GeoDataFrames
- Creating spatial indexes
- Layer metadata management
- Public dataset enablement
"""
import logging
import re
from functools import lru_cache
from uuid import UUID

import geopandas as gpd
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.layers import PublicDataset, UserEnabledDataset, UserLayer
from app.schemas.layers import (
    BoundsSchema,
    ColumnSchema,
    ColumnType,
    GeometryType,
)

logger = logging.getLogger(__name__)

# Default sample tables that are always available
DEFAULT_TABLES = frozenset([
    "geo_parks",
    "geo_restaurants",
    "geo_hospitals",
    "geo_districts",
    "geo_flood_zones",
])


class LayerServiceError(Exception):
    """Base exception for LayerService errors."""

    pass


class LayerNotFoundError(LayerServiceError):
    """Raised when a layer is not found."""

    pass


class LayerExistsError(LayerServiceError):
    """Raised when trying to create a layer that already exists."""

    pass


class TableCreationError(LayerServiceError):
    """Raised when table creation fails."""

    pass


class LayerService:
    """
    Manage user layers and public datasets.

    Provides methods for:
    - Creating/dropping PostGIS tables
    - Inserting features
    - Creating spatial indexes
    - CRUD operations on layer metadata
    - Managing public dataset access
    """

    def generate_table_name(self, user_id: UUID, layer_name: str) -> str:
        """
        Generate a PostGIS table name for a user layer.

        Format: geo_user_{user_prefix}_{layer_name}

        Args:
            user_id: User's UUID
            layer_name: Short layer name

        Returns:
            Full table name
        """
        # Use first 8 chars of user_id (no dashes) for shorter names
        user_prefix = str(user_id).replace("-", "")[:8]
        # Sanitize layer name
        safe_name = re.sub(r"[^a-z0-9_]", "_", layer_name.lower())
        return f"geo_user_{user_prefix}_{safe_name}"

    async def create_table(
        self,
        db: AsyncSession,
        table_name: str,
        columns: list[ColumnSchema],
        geometry_type: GeometryType | str,
        srid: int = 4326,
    ) -> None:
        """
        Create a PostGIS table with dynamic schema.

        Args:
            db: Database session
            table_name: Name for the new table
            columns: Column schemas
            geometry_type: Geometry type (Point, Polygon, etc.)
            srid: Spatial reference ID

        Raises:
            TableCreationError: If table creation fails
        """
        try:
            # Build column definitions
            col_defs = []
            for col in columns:
                pg_type = self._column_type_to_pg(col.type)
                nullable = "" if col.nullable else " NOT NULL"
                safe_name = self._sanitize_column_name(col.name)
                col_defs.append(f"{safe_name} {pg_type}{nullable}")

            # Get geometry type value
            geom_type = geometry_type.value if isinstance(geometry_type, GeometryType) else geometry_type

            # Build CREATE TABLE statement
            columns_sql = ",\n    ".join(col_defs) if col_defs else ""
            if columns_sql:
                columns_sql = ",\n    " + columns_sql

            sql = f"""
                CREATE TABLE {table_name} (
                    id SERIAL PRIMARY KEY,
                    geom GEOMETRY({geom_type}, {srid}) NOT NULL{columns_sql},
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
                )
            """

            await db.execute(text(sql))
            logger.info(f"Created table {table_name}")

        except Exception as e:
            logger.error(f"Failed to create table {table_name}: {e}")
            raise TableCreationError(f"Failed to create table: {e}") from e

    async def create_spatial_index(
        self,
        db: AsyncSession,
        table_name: str,
    ) -> None:
        """
        Create a GiST spatial index on the geometry column.

        Args:
            db: Database session
            table_name: Table to index
        """
        index_name = f"idx_{table_name}_geom"
        sql = f"CREATE INDEX {index_name} ON {table_name} USING GIST (geom)"

        try:
            await db.execute(text(sql))
            logger.info(f"Created spatial index {index_name}")
        except Exception as e:
            logger.warning(f"Failed to create spatial index: {e}")

    async def insert_features(
        self,
        db: AsyncSession,
        table_name: str,
        gdf: gpd.GeoDataFrame,
        columns: list[ColumnSchema],
    ) -> int:
        """
        Insert features from a GeoDataFrame into a table.

        Args:
            db: Database session
            table_name: Target table
            gdf: GeoDataFrame with features
            columns: Column schemas (for mapping)

        Returns:
            Number of features inserted
        """
        if len(gdf) == 0:
            return 0

        # Build column list
        db_columns = ["geom"]
        for col in columns:
            db_columns.append(self._sanitize_column_name(col.name))

        # Build INSERT statement with placeholders
        placeholders = ", ".join([f":col{i}" for i in range(len(db_columns))])
        columns_sql = ", ".join(db_columns)
        insert_sql = f"INSERT INTO {table_name} ({columns_sql}) VALUES ({placeholders})"

        # Insert in batches
        batch_size = 500
        inserted = 0

        for start in range(0, len(gdf), batch_size):
            batch = gdf.iloc[start : start + batch_size]
            params_list = []

            for _idx, row in batch.iterrows():
                params = {"col0": row.geometry.wkt}
                for i, col in enumerate(columns, start=1):
                    val = row.get(col.name)
                    # Handle NaN/None
                    if val is None or (isinstance(val, float) and val != val):
                        params[f"col{i}"] = None
                    else:
                        params[f"col{i}"] = val
                params_list.append(params)

            # Execute batch
            for params in params_list:
                await db.execute(text(insert_sql), params)
                inserted += 1

        logger.info(f"Inserted {inserted} features into {table_name}")
        return inserted

    async def drop_table(
        self,
        db: AsyncSession,
        table_name: str,
    ) -> None:
        """
        Drop a user layer table.

        Args:
            db: Database session
            table_name: Table to drop
        """
        # Verify table name follows user table pattern (security)
        if not table_name.startswith("geo_user_"):
            raise LayerServiceError("Can only drop user tables (geo_user_*)")

        sql = f"DROP TABLE IF EXISTS {table_name}"
        await db.execute(text(sql))
        logger.info(f"Dropped table {table_name}")

    async def create_layer_record(
        self,
        db: AsyncSession,
        user_id: UUID,
        layer_name: str,
        display_name: str,
        description: str | None,
        geometry_type: GeometryType | str,
        feature_count: int,
        bounds: BoundsSchema | None,
        columns: list[ColumnSchema],
        file_size_bytes: int,
        source_filename: str | None,
    ) -> UserLayer:
        """
        Create a user layer metadata record.

        Args:
            db: Database session
            user_id: User's UUID
            layer_name: Short layer name
            display_name: Human-readable name
            description: Optional description
            geometry_type: Geometry type
            feature_count: Number of features
            bounds: Bounding box
            columns: Column schemas
            file_size_bytes: Size of source file
            source_filename: Original filename

        Returns:
            Created UserLayer
        """
        # Convert geometry type to string
        geom_type = geometry_type.value if isinstance(geometry_type, GeometryType) else geometry_type

        # Convert bounds to dict
        bounds_dict = bounds.model_dump() if bounds else None

        # Convert columns to list of dicts
        columns_list = [col.model_dump() for col in columns]

        layer = UserLayer(
            user_id=user_id,
            layer_name=layer_name,
            display_name=display_name,
            description=description,
            geometry_type=geom_type,
            feature_count=feature_count,
            bounds=bounds_dict,
            columns=columns_list,
            file_size_bytes=file_size_bytes,
            source_filename=source_filename,
        )

        db.add(layer)
        await db.flush()
        await db.refresh(layer)

        logger.info(f"Created layer record: {layer.id} for user {user_id}")
        return layer

    async def get_user_layer(
        self,
        db: AsyncSession,
        layer_id: UUID,
        user_id: UUID,
    ) -> UserLayer | None:
        """
        Get a specific user layer.

        Args:
            db: Database session
            layer_id: Layer UUID
            user_id: User's UUID (for authorization)

        Returns:
            UserLayer or None if not found
        """
        result = await db.execute(
            select(UserLayer).where(
                UserLayer.id == layer_id,
                UserLayer.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_user_layers(
        self,
        db: AsyncSession,
        user_id: UUID,
    ) -> list[UserLayer]:
        """
        Get all layers for a user.

        Args:
            db: Database session
            user_id: User's UUID

        Returns:
            List of UserLayer records
        """
        result = await db.execute(
            select(UserLayer)
            .where(UserLayer.user_id == user_id)
            .order_by(UserLayer.created_at.desc())
        )
        return list(result.scalars().all())

    async def delete_layer(
        self,
        db: AsyncSession,
        layer_id: UUID,
        user_id: UUID,
    ) -> UserLayer:
        """
        Delete a user layer (table and metadata).

        Args:
            db: Database session
            layer_id: Layer UUID
            user_id: User's UUID

        Returns:
            Deleted UserLayer

        Raises:
            LayerNotFoundError: If layer not found
        """
        layer = await self.get_user_layer(db, layer_id, user_id)
        if not layer:
            raise LayerNotFoundError(f"Layer {layer_id} not found")

        # Drop the PostGIS table
        table_name = layer.get_table_name()
        await self.drop_table(db, table_name)

        # Delete metadata
        await db.delete(layer)
        await db.flush()

        logger.info(f"Deleted layer {layer_id} ({table_name})")
        return layer

    async def get_allowed_tables(
        self,
        db: AsyncSession,
        user_id: UUID,
    ) -> frozenset[str]:
        """
        Get all table names a user can query.

        Includes:
        - Default sample tables
        - User's custom tables
        - Enabled public datasets
        - Enabled observatory datasets

        Args:
            db: Database session
            user_id: User's UUID

        Returns:
            Set of allowed table names
        """
        allowed = set(DEFAULT_TABLES)

        # Add user's custom tables
        layers = await self.get_user_layers(db, user_id)
        for layer in layers:
            allowed.add(layer.get_table_name())

        # Add enabled public datasets
        enabled = await self.get_enabled_datasets(db, user_id)
        for dataset in enabled:
            allowed.add(dataset.layer_name)

        # Add enabled observatory datasets
        observatory_tables = await self.get_enabled_observatory_tables(db, user_id)
        allowed.update(observatory_tables)

        return frozenset(allowed)

    async def get_enabled_observatory_tables(
        self,
        db: AsyncSession,
        user_id: UUID,
    ) -> frozenset[str]:
        """
        Get PostGIS table names for all enabled observatory datasets.

        Args:
            db: Database session
            user_id: User's UUID

        Returns:
            Frozenset of table names (e.g., {"observatory_demographics_census_tracts"})
        """
        from app.services.observatory import get_catalog_service

        catalog_service = get_catalog_service()
        return await catalog_service.get_enabled_table_names(db, user_id)

    async def get_public_datasets(
        self,
        db: AsyncSession,
        category: str | None = None,
    ) -> list[PublicDataset]:
        """
        Get all public datasets, optionally filtered by category.

        Args:
            db: Database session
            category: Optional category filter

        Returns:
            List of PublicDataset records
        """
        query = select(PublicDataset).order_by(PublicDataset.display_name)
        if category:
            query = query.where(PublicDataset.category == category)

        result = await db.execute(query)
        return list(result.scalars().all())

    async def get_enabled_datasets(
        self,
        db: AsyncSession,
        user_id: UUID,
    ) -> list[PublicDataset]:
        """
        Get public datasets enabled by a user.

        Args:
            db: Database session
            user_id: User's UUID

        Returns:
            List of enabled PublicDataset records
        """
        result = await db.execute(
            select(PublicDataset)
            .join(UserEnabledDataset)
            .where(UserEnabledDataset.user_id == user_id)
            .order_by(PublicDataset.display_name)
        )
        return list(result.scalars().all())

    async def enable_dataset(
        self,
        db: AsyncSession,
        user_id: UUID,
        dataset_id: UUID,
    ) -> PublicDataset:
        """
        Enable a public dataset for a user.

        Args:
            db: Database session
            user_id: User's UUID
            dataset_id: Dataset UUID

        Returns:
            Enabled PublicDataset

        Raises:
            LayerNotFoundError: If dataset not found
        """
        # Get dataset
        result = await db.execute(
            select(PublicDataset).where(PublicDataset.id == dataset_id)
        )
        dataset = result.scalar_one_or_none()
        if not dataset:
            raise LayerNotFoundError(f"Dataset {dataset_id} not found")

        # Check if already enabled
        existing = await db.execute(
            select(UserEnabledDataset).where(
                UserEnabledDataset.user_id == user_id,
                UserEnabledDataset.dataset_id == dataset_id,
            )
        )
        if existing.scalar_one_or_none():
            return dataset  # Already enabled

        # Enable it
        enabled = UserEnabledDataset(user_id=user_id, dataset_id=dataset_id)
        db.add(enabled)
        await db.flush()

        logger.info(f"User {user_id} enabled dataset {dataset_id}")
        return dataset

    async def disable_dataset(
        self,
        db: AsyncSession,
        user_id: UUID,
        dataset_id: UUID,
    ) -> None:
        """
        Disable a public dataset for a user.

        Args:
            db: Database session
            user_id: User's UUID
            dataset_id: Dataset UUID
        """
        await db.execute(
            delete(UserEnabledDataset).where(
                UserEnabledDataset.user_id == user_id,
                UserEnabledDataset.dataset_id == dataset_id,
            )
        )
        logger.info(f"User {user_id} disabled dataset {dataset_id}")

    async def layer_name_exists(
        self,
        db: AsyncSession,
        user_id: UUID,
        layer_name: str,
    ) -> bool:
        """
        Check if a layer name already exists for a user.

        Args:
            db: Database session
            user_id: User's UUID
            layer_name: Layer name to check

        Returns:
            True if exists
        """
        result = await db.execute(
            select(UserLayer.id).where(
                UserLayer.user_id == user_id,
                UserLayer.layer_name == layer_name,
            )
        )
        return result.scalar_one_or_none() is not None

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
        sanitized = re.sub(r"[^a-zA-Z0-9_]", "_", name)
        if sanitized and sanitized[0].isdigit():
            sanitized = "_" + sanitized
        return sanitized.lower()


@lru_cache(maxsize=1)
def get_layer_service() -> LayerService:
    """Get or create the LayerService singleton."""
    return LayerService()
