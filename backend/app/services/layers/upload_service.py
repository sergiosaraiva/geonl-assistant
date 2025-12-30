"""
UploadService - Orchestrate file upload, parsing, preview, and confirmation.

Handles:
- Processing uploaded files
- Generating previews with schema detection
- Temporary storage of parsed data
- Confirming uploads and creating layers
"""
import json
import logging
import re
import secrets
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, BinaryIO
from uuid import UUID

import geopandas as gpd
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.layers import (
    LayerCreated,
    LayerPreview,
)
from app.services.layers.geo_parser import GeoParser, get_geo_parser
from app.services.layers.layer_service import (
    LayerExistsError,
    LayerService,
    get_layer_service,
)
from app.services.layers.quota_service import QuotaError, QuotaService, get_quota_service
from app.services.layers.schema_discovery import SchemaDiscovery, get_schema_discovery

logger = logging.getLogger(__name__)

# Temp storage settings
TEMP_STORAGE_DIR = Path(tempfile.gettempdir()) / "geonl_uploads"
TEMP_STORAGE_TTL = timedelta(hours=1)
MAX_SAMPLE_FEATURES = 10
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB hard limit


class UploadError(Exception):
    """Base exception for upload errors."""

    pass


class FileTooLargeError(UploadError):
    """Raised when file exceeds size limit."""

    pass


class UploadExpiredError(UploadError):
    """Raised when upload ID has expired."""

    pass


class UploadService:
    """
    Orchestrate file upload, preview, and confirmation.

    The upload flow:
    1. User uploads file -> process_upload() returns preview
    2. User reviews preview and confirms -> confirm_upload() creates layer
    """

    def __init__(
        self,
        geo_parser: GeoParser | None = None,
        schema_discovery: SchemaDiscovery | None = None,
        layer_service: LayerService | None = None,
        quota_service: QuotaService | None = None,
    ):
        """
        Initialize UploadService.

        Args:
            geo_parser: GeoParser instance
            schema_discovery: SchemaDiscovery instance
            layer_service: LayerService instance
            quota_service: QuotaService instance
        """
        self.geo_parser = geo_parser or get_geo_parser()
        self.schema_discovery = schema_discovery or get_schema_discovery()
        self.layer_service = layer_service or get_layer_service()
        self.quota_service = quota_service or get_quota_service()

        # Ensure temp directory exists
        TEMP_STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    async def process_upload(
        self,
        file: BinaryIO,
        filename: str,
        content_type: str | None,
        file_size: int,
        user_id: UUID,
        db: AsyncSession,
    ) -> LayerPreview:
        """
        Process uploaded file and return preview.

        Args:
            file: File-like object with uploaded data
            filename: Original filename
            content_type: MIME type
            file_size: File size in bytes
            user_id: User's UUID
            db: Database session

        Returns:
            LayerPreview with schema and sample data

        Raises:
            FileTooLargeError: If file exceeds size limit
            GeoParserError: If file cannot be parsed
            QuotaError: If user quota would be exceeded
        """
        # Check file size
        if file_size > MAX_FILE_SIZE:
            raise FileTooLargeError(
                f"File too large: {file_size / (1024*1024):.1f}MB (max {MAX_FILE_SIZE / (1024*1024):.0f}MB)"
            )

        # Check quota
        can_upload, error = await self.quota_service.check_can_upload(db, user_id, file_size)
        if not can_upload:
            raise QuotaError(error or "Quota exceeded", 0, 0)

        # Parse file
        gdf = self.geo_parser.parse(file, filename, content_type)

        # Validate geometries
        gdf, validation_warnings = self.geo_parser.validate_geometries(gdf)

        if len(gdf) == 0:
            raise UploadError("No valid features found in file after validation")

        # Discover schema
        columns = self.schema_discovery.discover_schema(gdf)
        geometry_type = self.schema_discovery.detect_geometry_type(gdf)
        bounds = self.schema_discovery.calculate_bounds(gdf)

        # Generate upload ID and store temporarily
        upload_id = self._generate_upload_id()
        await self._store_temp_data(upload_id, user_id, gdf, filename, file_size)

        # Generate sample GeoJSON for preview
        sample_geojson = self._generate_sample_geojson(gdf)

        # Calculate quota after upload
        quota_after = await self.quota_service.calculate_quota_after_upload(db, user_id, file_size)

        # Generate suggested name from filename
        suggested_name = self._suggest_layer_name(filename)

        return LayerPreview(
            upload_id=upload_id,
            filename=filename,
            file_size_bytes=file_size,
            detected_geometry_type=geometry_type,
            detected_crs="EPSG:4326",  # We always transform to WGS84
            row_count=len(gdf),
            columns=columns,
            bounds=bounds,
            sample_geojson=sample_geojson,
            validation_warnings=validation_warnings,
            suggested_name=suggested_name,
            quota_after_upload=quota_after,
        )

    async def confirm_upload(
        self,
        upload_id: str,
        user_id: UUID,
        layer_name: str,
        display_name: str,
        description: str | None,
        db: AsyncSession,
    ) -> LayerCreated:
        """
        Confirm upload and create the layer.

        Args:
            upload_id: Temporary upload ID from preview
            user_id: User's UUID
            layer_name: User-chosen layer name
            display_name: Human-readable display name
            description: Optional description
            db: Database session

        Returns:
            LayerCreated with new layer info

        Raises:
            UploadExpiredError: If upload ID has expired
            LayerExistsError: If layer name already exists
            QuotaError: If quota would be exceeded
        """
        # Load temporary data
        gdf, metadata = await self._load_temp_data(upload_id, user_id)

        # Check layer name doesn't exist
        if await self.layer_service.layer_name_exists(db, user_id, layer_name):
            raise LayerExistsError(f"Layer name '{layer_name}' already exists")

        # Generate table name
        table_name = self.layer_service.generate_table_name(user_id, layer_name)

        # Discover schema (again, from stored data)
        columns = self.schema_discovery.discover_schema(gdf)
        geometry_type = self.schema_discovery.detect_geometry_type(gdf)
        bounds = self.schema_discovery.calculate_bounds(gdf)

        # Create PostGIS table
        await self.layer_service.create_table(
            db,
            table_name,
            columns,
            geometry_type,
        )

        # Insert features
        feature_count = await self.layer_service.insert_features(
            db,
            table_name,
            gdf,
            columns,
        )

        # Create spatial index
        await self.layer_service.create_spatial_index(db, table_name)

        # Create layer metadata record
        layer = await self.layer_service.create_layer_record(
            db,
            user_id=user_id,
            layer_name=layer_name,
            display_name=display_name,
            description=description,
            geometry_type=geometry_type,
            feature_count=feature_count,
            bounds=bounds,
            columns=columns,
            file_size_bytes=metadata["file_size"],
            source_filename=metadata["filename"],
        )

        # Update quota
        await self.quota_service.add_layer_usage(db, user_id, metadata["file_size"])

        # Clean up temp data
        await self._cleanup_temp_data(upload_id)

        return LayerCreated(
            id=layer.id,
            table_name=table_name,
            display_name=display_name,
            feature_count=feature_count,
            geometry_type=geometry_type,
            queryable=True,
            message=f"Layer '{display_name}' created successfully. You can now query it with natural language.",
        )

    def _generate_upload_id(self) -> str:
        """Generate a unique upload ID."""
        return f"temp_{secrets.token_urlsafe(16)}"

    async def _store_temp_data(
        self,
        upload_id: str,
        user_id: UUID,
        gdf: gpd.GeoDataFrame,
        filename: str,
        file_size: int,
    ) -> None:
        """Store parsed GeoDataFrame temporarily."""
        # Create user-specific temp directory
        user_dir = TEMP_STORAGE_DIR / str(user_id)
        user_dir.mkdir(parents=True, exist_ok=True)

        # Store GeoDataFrame as GeoJSON
        data_path = user_dir / f"{upload_id}.geojson"
        gdf.to_file(data_path, driver="GeoJSON")

        # Store metadata
        meta_path = user_dir / f"{upload_id}.meta.json"
        metadata = {
            "filename": filename,
            "file_size": file_size,
            "created_at": datetime.now(UTC).isoformat(),
            "user_id": str(user_id),
        }
        meta_path.write_text(json.dumps(metadata))

        logger.info(f"Stored temp upload {upload_id} for user {user_id}")

    async def _load_temp_data(
        self,
        upload_id: str,
        user_id: UUID,
    ) -> tuple[gpd.GeoDataFrame, dict[str, Any]]:
        """Load temporarily stored data."""
        user_dir = TEMP_STORAGE_DIR / str(user_id)
        data_path = user_dir / f"{upload_id}.geojson"
        meta_path = user_dir / f"{upload_id}.meta.json"

        if not data_path.exists() or not meta_path.exists():
            raise UploadExpiredError(f"Upload {upload_id} has expired or does not exist")

        # Check TTL
        metadata = json.loads(meta_path.read_text())
        created_at = datetime.fromisoformat(metadata["created_at"])
        if datetime.now(UTC) - created_at > TEMP_STORAGE_TTL:
            await self._cleanup_temp_data(upload_id, user_id)
            raise UploadExpiredError(f"Upload {upload_id} has expired")

        # Verify user
        if metadata["user_id"] != str(user_id):
            raise UploadExpiredError("Upload not found")

        # Load GeoDataFrame
        gdf = gpd.read_file(data_path)

        return gdf, metadata

    async def _cleanup_temp_data(
        self,
        upload_id: str,
        user_id: UUID | None = None,
    ) -> None:
        """Clean up temporary upload data."""
        # If user_id not provided, search all user dirs
        if user_id:
            user_dirs = [TEMP_STORAGE_DIR / str(user_id)]
        else:
            user_dirs = list(TEMP_STORAGE_DIR.iterdir()) if TEMP_STORAGE_DIR.exists() else []

        for user_dir in user_dirs:
            if not user_dir.is_dir():
                continue

            data_path = user_dir / f"{upload_id}.geojson"
            meta_path = user_dir / f"{upload_id}.meta.json"

            if data_path.exists():
                data_path.unlink()
            if meta_path.exists():
                meta_path.unlink()

        logger.debug(f"Cleaned up temp upload {upload_id}")

    def _generate_sample_geojson(self, gdf: gpd.GeoDataFrame) -> dict[str, Any]:
        """Generate sample GeoJSON for preview (first N features)."""
        sample = gdf.head(MAX_SAMPLE_FEATURES)
        return json.loads(sample.to_json())

    def _suggest_layer_name(self, filename: str) -> str:
        """Suggest a layer name based on filename."""
        # Remove extension
        name = Path(filename).stem

        # Convert to lowercase and replace invalid chars
        name = re.sub(r"[^a-z0-9]", "_", name.lower())

        # Remove leading digits
        name = re.sub(r"^[0-9_]+", "", name)

        # Remove consecutive underscores
        name = re.sub(r"_+", "_", name)

        # Trim underscores
        name = name.strip("_")

        # Ensure not empty
        if not name:
            name = "layer"

        # Truncate if too long
        if len(name) > 40:
            name = name[:40]

        return name


def get_upload_service() -> UploadService:
    """Get or create the UploadService."""
    return UploadService()
