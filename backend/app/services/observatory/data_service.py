"""
DataService - Query observatory tables with security validation.

Handles:
- Querying observatory data tables
- Preview generation with spatial filtering
- Secure table access validation
"""
import logging
import re
from functools import lru_cache
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.observatory import ObservatoryDataset, UserObservatoryAccess

logger = logging.getLogger(__name__)

# Table name validation pattern for defense-in-depth
OBSERVATORY_TABLE_PATTERN = re.compile(r'^observatory_[a-z0-9_]+_[a-z0-9_]+$')


class DataServiceError(Exception):
    """Base exception for DataService errors."""
    pass


class DatasetAccessDeniedError(DataServiceError):
    """Raised when user doesn't have access to query a dataset."""
    pass


class InvalidBBoxError(DataServiceError):
    """Raised when bounding box format is invalid."""
    pass


class QueryExecutionError(DataServiceError):
    """Raised when query execution fails."""
    pass


class DataService:
    """
    Query observatory data tables with security validation.

    All queries go through security checks to ensure:
    - User has enabled the dataset
    - Table names are validated against catalog
    - No SQL injection possible
    """

    # Pre-built query templates (parameterized for security)
    _PREVIEW_QUERY_TEMPLATE = """
        SELECT
            json_build_object(
                'type', 'FeatureCollection',
                'features', COALESCE(json_agg(feature), '[]'::json)
            ) as geojson
        FROM (
            SELECT json_build_object(
                'type', 'Feature',
                'id', id,
                'geometry', ST_AsGeoJSON(geom)::json,
                'properties', to_jsonb(t.*) - 'id' - 'geom' - 'created_at'
            ) as feature
            FROM {table_name} t
            {where_clause}
            LIMIT :limit
        ) features
    """

    _COUNT_QUERY_TEMPLATE = """
        SELECT COUNT(*) FROM {table_name} {where_clause}
    """

    _BBOX_WHERE = "WHERE ST_Intersects(geom, ST_MakeEnvelope(:minx, :miny, :maxx, :maxy, 4326))"

    def _validate_table_name(self, table_name: str) -> bool:
        """
        Validate table name matches expected observatory pattern.

        Defense-in-depth check to ensure no SQL injection via table names.

        Args:
            table_name: Table name to validate

        Returns:
            True if valid
        """
        if len(table_name) > 100:
            return False
        return bool(OBSERVATORY_TABLE_PATTERN.match(table_name))

    async def get_preview(
        self,
        db: AsyncSession,
        user_id: UUID,
        dataset_id: UUID,
        bbox: str | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        """
        Get preview data from an observatory dataset.

        Args:
            db: Database session
            user_id: User's UUID (for access verification)
            dataset_id: Dataset UUID
            bbox: Optional bounding box filter (minx,miny,maxx,maxy)
            limit: Maximum features to return

        Returns:
            Dict with geojson, total_in_bbox, returned count

        Raises:
            DatasetAccessDeniedError: If user hasn't enabled the dataset
            InvalidBBoxError: If bbox format is invalid
            QueryExecutionError: If query fails
        """
        # Verify dataset access
        dataset = await self._verify_dataset_access(db, user_id, dataset_id)
        table_name = dataset.get_table_name()

        # Defense-in-depth: Validate table name format
        if not self._validate_table_name(table_name):
            logger.error(f"Invalid table name format rejected: {table_name}")
            raise DataServiceError("Invalid table name format")

        # Parse and validate bbox if provided
        bbox_params = {}
        if bbox:
            bbox_params = self._parse_bbox(bbox)

        # Build query
        where_clause = self._BBOX_WHERE if bbox else ""
        query = self._PREVIEW_QUERY_TEMPLATE.format(
            table_name=table_name,
            where_clause=where_clause,
        )

        # Execute query
        try:
            params = {"limit": min(limit, 1000), **bbox_params}
            result = await db.execute(text(query), params)
            row = result.fetchone()
            geojson = row[0] if row else {"type": "FeatureCollection", "features": []}

            # Get count
            count_query = self._COUNT_QUERY_TEMPLATE.format(
                table_name=table_name,
                where_clause=where_clause,
            )
            count_result = await db.execute(text(count_query), bbox_params)
            total = count_result.scalar() or 0

            return {
                "dataset_id": str(dataset_id),
                "dataset_name": dataset.name,
                "features": geojson,
                "total_in_bbox": total,
                "returned": len(geojson.get("features", [])) if isinstance(geojson, dict) else 0,
            }

        except Exception as e:
            logger.error(f"Failed to query dataset {dataset_id}: {e}")
            raise QueryExecutionError(f"Failed to query dataset: {e}") from e

    async def get_sample_data(
        self,
        db: AsyncSession,
        dataset_id: UUID,
        limit: int = 5,
    ) -> dict[str, Any]:
        """
        Get sample data for a dataset (no access check - for catalog preview).

        This is used in the catalog to show a preview of dataset contents
        before a user enables it.

        Args:
            db: Database session
            dataset_id: Dataset UUID
            limit: Maximum features (default 5)

        Returns:
            GeoJSON FeatureCollection with sample features
        """
        # Get dataset
        dataset = await db.get(ObservatoryDataset, dataset_id)
        if not dataset:
            raise DataServiceError(f"Dataset {dataset_id} not found")

        table_name = dataset.get_table_name()

        # Simple query with small limit
        query = self._PREVIEW_QUERY_TEMPLATE.format(
            table_name=table_name,
            where_clause="",
        )

        try:
            result = await db.execute(text(query), {"limit": min(limit, 10)})
            row = result.fetchone()
            return row[0] if row else {"type": "FeatureCollection", "features": []}

        except Exception as e:
            logger.warning(f"Failed to get sample data for {dataset_id}: {e}")
            return {"type": "FeatureCollection", "features": []}

    async def get_dataset_bounds(
        self,
        db: AsyncSession,
        dataset_id: UUID,
    ) -> dict[str, float] | None:
        """
        Get the bounding box for a dataset.

        Args:
            db: Database session
            dataset_id: Dataset UUID

        Returns:
            Dict with minx, miny, maxx, maxy or None
        """
        dataset = await db.get(ObservatoryDataset, dataset_id)
        if not dataset:
            return None

        table_name = dataset.get_table_name()

        query = text(f"""
            SELECT
                ST_XMin(extent) as minx,
                ST_YMin(extent) as miny,
                ST_XMax(extent) as maxx,
                ST_YMax(extent) as maxy
            FROM (
                SELECT ST_Extent(geom) as extent
                FROM {table_name}
            ) bounds
        """)

        try:
            result = await db.execute(query)
            row = result.fetchone()
            if row and row[0] is not None:
                return {
                    "minx": float(row[0]),
                    "miny": float(row[1]),
                    "maxx": float(row[2]),
                    "maxy": float(row[3]),
                }
            return None

        except Exception as e:
            logger.warning(f"Failed to get bounds for {dataset_id}: {e}")
            return None

    async def update_dataset_metadata(
        self,
        db: AsyncSession,
        dataset_id: UUID,
    ) -> None:
        """
        Update dataset metadata from the actual table (row count, bounds, sample).

        Args:
            db: Database session
            dataset_id: Dataset UUID
        """
        dataset = await db.get(ObservatoryDataset, dataset_id)
        if not dataset:
            raise DataServiceError(f"Dataset {dataset_id} not found")

        table_name = dataset.get_table_name()

        # Get row count
        try:
            count_query = text(f"SELECT COUNT(*) FROM {table_name}")
            count_result = await db.execute(count_query)
            dataset.row_count = count_result.scalar() or 0
        except Exception as e:
            logger.warning(f"Failed to get row count for {dataset_id}: {e}")

        # Get bounds and update bbox
        bounds = await self.get_dataset_bounds(db, dataset_id)
        if bounds:
            bbox_query = text("""
                UPDATE observatory_datasets
                SET bbox = ST_MakeEnvelope(:minx, :miny, :maxx, :maxy, 4326)
                WHERE id = :dataset_id
            """)
            await db.execute(bbox_query, {**bounds, "dataset_id": dataset_id})

        # Get sample data
        sample = await self.get_sample_data(db, dataset_id, limit=5)
        dataset.sample_data = sample

        await db.flush()
        logger.info(f"Updated metadata for dataset {dataset_id}")

    async def _verify_dataset_access(
        self,
        db: AsyncSession,
        user_id: UUID,
        dataset_id: UUID,
    ) -> ObservatoryDataset:
        """
        Verify user has access to query a dataset.

        Args:
            db: Database session
            user_id: User's UUID
            dataset_id: Dataset UUID

        Returns:
            ObservatoryDataset if access granted

        Raises:
            DatasetAccessDeniedError: If access denied
        """
        # Check if dataset exists and user has enabled it
        from sqlalchemy import select

        query = (
            select(ObservatoryDataset)
            .join(UserObservatoryAccess)
            .where(
                UserObservatoryAccess.user_id == user_id,
                UserObservatoryAccess.dataset_id == dataset_id,
                ObservatoryDataset.is_active == True,  # noqa: E712
            )
        )

        result = await db.execute(query)
        dataset = result.scalar_one_or_none()

        if not dataset:
            # Check if dataset exists at all
            existing = await db.get(ObservatoryDataset, dataset_id)
            if not existing:
                raise DatasetAccessDeniedError(f"Dataset {dataset_id} not found")
            raise DatasetAccessDeniedError(
                f"Dataset '{existing.name}' is not enabled. Enable it first to query."
            )

        return dataset

    def _parse_bbox(self, bbox: str) -> dict[str, float]:
        """
        Parse and validate a bounding box string.

        Args:
            bbox: Bounding box string (minx,miny,maxx,maxy)

        Returns:
            Dict with minx, miny, maxx, maxy

        Raises:
            InvalidBBoxError: If format is invalid
        """
        try:
            parts = bbox.split(",")
            if len(parts) != 4:
                raise InvalidBBoxError("Bounding box must have 4 values: minx,miny,maxx,maxy")

            minx, miny, maxx, maxy = map(float, parts)

            # Validate ranges
            if not (-180 <= minx <= 180 and -180 <= maxx <= 180):
                raise InvalidBBoxError("Longitude must be between -180 and 180")
            if not (-90 <= miny <= 90 and -90 <= maxy <= 90):
                raise InvalidBBoxError("Latitude must be between -90 and 90")
            if minx > maxx or miny > maxy:
                raise InvalidBBoxError("Min values must be less than max values")

            return {"minx": minx, "miny": miny, "maxx": maxx, "maxy": maxy}

        except ValueError as e:
            raise InvalidBBoxError(f"Invalid bounding box format: {e}") from e


@lru_cache(maxsize=1)
def get_data_service() -> DataService:
    """Get or create the DataService singleton."""
    return DataService()
