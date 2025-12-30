"""
Pydantic schemas for layer management - uploads, previews, and CRUD operations.
"""
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

# =============================================================================
# Enums
# =============================================================================

class GeometryType(str, Enum):
    """Supported geometry types."""
    POINT = "Point"
    LINESTRING = "LineString"
    POLYGON = "Polygon"
    MULTIPOINT = "MultiPoint"
    MULTILINESTRING = "MultiLineString"
    MULTIPOLYGON = "MultiPolygon"
    GEOMETRYCOLLECTION = "GeometryCollection"


class DatasetCategory(str, Enum):
    """Categories for public datasets."""
    DEMOGRAPHICS = "demographics"
    INFRASTRUCTURE = "infrastructure"
    ENVIRONMENT = "environment"
    BOUNDARIES = "boundaries"
    BUSINESS = "business"
    RECREATION = "recreation"
    TRANSPORTATION = "transportation"
    OTHER = "other"


class ColumnType(str, Enum):
    """Detected column types."""
    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    DATE = "date"
    DATETIME = "datetime"
    GEOMETRY = "geometry"
    UNKNOWN = "unknown"


# =============================================================================
# Shared Schemas
# =============================================================================

class ColumnSchema(BaseModel):
    """Schema for a single column in a layer."""
    name: str = Field(..., description="Column name")
    type: ColumnType | str = Field(..., description="Detected data type")
    nullable: bool = Field(default=True, description="Whether column allows nulls")
    sample_values: list[Any] = Field(default_factory=list, description="Sample values from data")
    detected_as: str | None = Field(default=None, description="Special detection (e.g., 'latitude', 'longitude')")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "revenue",
                "type": "float",
                "nullable": True,
                "sample_values": [125000.50, 89000.00, 156000.75],
                "detected_as": None
            }
        }
    )


class BoundsSchema(BaseModel):
    """Geographic bounding box."""
    minx: float = Field(..., description="Minimum longitude")
    miny: float = Field(..., description="Minimum latitude")
    maxx: float = Field(..., description="Maximum longitude")
    maxy: float = Field(..., description="Maximum latitude")


class QuotaInfo(BaseModel):
    """User storage and layer quota information."""
    layers_used: int = Field(..., ge=0, description="Number of layers currently used")
    layers_max: int = Field(..., ge=0, description="Maximum allowed layers")
    storage_used_mb: float = Field(..., ge=0, description="Storage used in megabytes")
    storage_max_mb: float = Field(..., ge=0, description="Maximum storage in megabytes")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "layers_used": 2,
                "layers_max": 3,
                "storage_used_mb": 8.5,
                "storage_max_mb": 10.0
            }
        }
    )


# =============================================================================
# Upload Schemas
# =============================================================================

class LayerPreview(BaseModel):
    """Preview of uploaded file before confirmation."""
    upload_id: str = Field(..., description="Temporary ID for confirmation")
    filename: str = Field(..., description="Original filename")
    file_size_bytes: int = Field(..., ge=0, description="File size in bytes")
    detected_geometry_type: GeometryType | str = Field(..., description="Detected geometry type")
    detected_crs: str = Field(default="EPSG:4326", description="Detected coordinate reference system")
    row_count: int = Field(..., ge=0, description="Number of features/rows")
    columns: list[ColumnSchema] = Field(..., description="Detected column schemas")
    bounds: BoundsSchema | None = Field(default=None, description="Geographic bounding box")
    sample_geojson: dict | None = Field(default=None, description="Sample features as GeoJSON for preview")
    validation_warnings: list[str] = Field(default_factory=list, description="Validation warnings")
    suggested_name: str = Field(..., description="Suggested layer name based on filename")
    quota_after_upload: QuotaInfo | None = Field(default=None, description="Quota status after upload")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "upload_id": "temp_abc123",
                "filename": "my_stores.csv",
                "file_size_bytes": 45230,
                "detected_geometry_type": "Point",
                "detected_crs": "EPSG:4326",
                "row_count": 200,
                "columns": [
                    {"name": "store_id", "type": "string", "nullable": False, "sample_values": ["S001", "S002"]},
                    {"name": "name", "type": "string", "nullable": False, "sample_values": ["Downtown", "Mall"]},
                    {"name": "revenue", "type": "float", "nullable": True, "sample_values": [125000.50, 89000.00]}
                ],
                "bounds": {"minx": -74.1, "miny": 40.6, "maxx": -73.7, "maxy": 40.9},
                "validation_warnings": ["3 rows have invalid coordinates and will be skipped"],
                "suggested_name": "my_stores"
            }
        }
    )


class LayerConfirmRequest(BaseModel):
    """Request to confirm upload and create layer."""
    upload_id: str = Field(..., description="Temporary ID from preview")
    layer_name: str = Field(
        ...,
        min_length=1,
        max_length=50,
        pattern=r'^[a-z][a-z0-9_]*$',
        description="Layer name (lowercase, alphanumeric, underscores, must start with letter)"
    )
    display_name: str = Field(..., min_length=1, max_length=255, description="Human-readable display name")
    description: str | None = Field(default=None, max_length=1000, description="Optional description")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "upload_id": "temp_abc123",
                "layer_name": "my_stores",
                "display_name": "My Store Locations",
                "description": "Retail locations for 2024"
            }
        }
    )


class LayerCreated(BaseModel):
    """Response after layer is successfully created."""
    id: UUID = Field(..., description="Layer UUID")
    table_name: str = Field(..., description="Actual PostGIS table name")
    display_name: str = Field(..., description="Display name")
    feature_count: int = Field(..., ge=0, description="Number of features inserted")
    geometry_type: GeometryType | str = Field(..., description="Geometry type")
    queryable: bool = Field(default=True, description="Whether layer is ready for queries")
    message: str = Field(..., description="Success message")


# =============================================================================
# Layer CRUD Schemas
# =============================================================================

class UserLayerResponse(BaseModel):
    """User layer details."""
    id: UUID
    layer_name: str = Field(..., description="Short layer name")
    table_name: str = Field(..., description="Actual PostGIS table name")
    display_name: str
    description: str | None = None
    geometry_type: GeometryType | str
    feature_count: int
    bounds: BoundsSchema | None = None
    columns: list[ColumnSchema]
    file_size_bytes: int
    source_filename: str | None = None
    is_public: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserLayerSummary(BaseModel):
    """Summarized user layer info for listings."""
    id: UUID
    layer_name: str
    table_name: str
    display_name: str
    geometry_type: GeometryType | str
    feature_count: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PublicDatasetResponse(BaseModel):
    """Public dataset details."""
    id: UUID
    layer_name: str
    display_name: str
    description: str | None = None
    category: DatasetCategory | str | None = None
    geometry_type: GeometryType | str
    feature_count: int | None = None
    bounds: BoundsSchema | None = None
    columns: list[ColumnSchema]
    source_url: str | None = None
    source_attribution: str | None = None
    last_updated: datetime | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PublicDatasetSummary(BaseModel):
    """Summarized public dataset info for catalog listings."""
    id: UUID
    layer_name: str
    display_name: str
    description: str | None = None
    category: DatasetCategory | str | None = None
    geometry_type: GeometryType | str
    feature_count: int | None = None
    source_attribution: str | None = None

    model_config = ConfigDict(from_attributes=True)


class EnabledDatasetInfo(BaseModel):
    """Info about a public dataset enabled by user."""
    id: UUID
    layer_name: str
    display_name: str
    category: DatasetCategory | str | None = None
    geometry_type: GeometryType | str
    feature_count: int | None = None
    enabled_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# List/Index Responses
# =============================================================================

class LayerListResponse(BaseModel):
    """Response listing all layers available to user."""
    user_layers: list[UserLayerSummary] = Field(default_factory=list, description="User's custom layers")
    enabled_public_datasets: list[EnabledDatasetInfo] = Field(default_factory=list, description="Enabled public datasets")
    quota: QuotaInfo = Field(..., description="Current quota status")


class PublicDatasetCatalogResponse(BaseModel):
    """Response listing available public datasets."""
    datasets: list[PublicDatasetSummary] = Field(..., description="Available public datasets")
    categories: list[str] = Field(default_factory=list, description="Available categories")


# =============================================================================
# Enable/Disable Dataset Schemas
# =============================================================================

class EnableDatasetRequest(BaseModel):
    """Request to enable a public dataset for user."""
    dataset_id: UUID = Field(..., description="Public dataset ID to enable")


class EnableDatasetResponse(BaseModel):
    """Response after enabling a dataset."""
    success: bool = True
    dataset: EnabledDatasetInfo
    message: str = Field(default="Dataset enabled successfully")


class DisableDatasetResponse(BaseModel):
    """Response after disabling a dataset."""
    success: bool = True
    message: str = Field(default="Dataset disabled successfully")


# =============================================================================
# Delete Layer Schemas
# =============================================================================

class DeleteLayerResponse(BaseModel):
    """Response after deleting a layer."""
    success: bool = True
    message: str = Field(default="Layer deleted successfully")
    quota: QuotaInfo | None = Field(default=None, description="Updated quota after deletion")


# =============================================================================
# Error Schemas (Layer-specific)
# =============================================================================

class LayerErrorCode(str, Enum):
    """Error codes for layer operations."""
    INVALID_FILE_TYPE = "INVALID_FILE_TYPE"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    QUOTA_EXCEEDED = "QUOTA_EXCEEDED"
    INVALID_GEOMETRY = "INVALID_GEOMETRY"
    PARSE_ERROR = "PARSE_ERROR"
    UPLOAD_EXPIRED = "UPLOAD_EXPIRED"
    LAYER_NOT_FOUND = "LAYER_NOT_FOUND"
    LAYER_NAME_EXISTS = "LAYER_NAME_EXISTS"
    DATASET_NOT_FOUND = "DATASET_NOT_FOUND"
    DATASET_ALREADY_ENABLED = "DATASET_ALREADY_ENABLED"
    PERMISSION_DENIED = "PERMISSION_DENIED"


class LayerError(BaseModel):
    """Layer operation error response."""
    success: bool = False
    error_code: LayerErrorCode
    message: str
    details: str | None = None
