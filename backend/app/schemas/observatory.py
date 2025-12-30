"""
Pydantic schemas for the Geospatial Data Observatory API.

These schemas define request/response models for browsing, searching,
and enabling observatory datasets.
"""
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# =============================================================================
# Enums
# =============================================================================


class DatasetTier(str, Enum):
    """Dataset access tier levels."""
    FREE = "free"
    PRO = "pro"
    ENTERPRISE = "enterprise"


class DatasetCategory(str, Enum):
    """Categories for observatory datasets."""
    DEMOGRAPHICS = "demographics"
    ADMINISTRATIVE = "administrative"
    INFRASTRUCTURE = "infrastructure"
    ENVIRONMENT = "environment"
    POINTS_OF_INTEREST = "points_of_interest"
    FOOT_TRAFFIC = "foot_traffic"
    BUSINESS = "business"
    REAL_ESTATE = "real_estate"
    CONSUMER = "consumer"
    MOBILITY = "mobility"


class GeometryType(str, Enum):
    """Supported geometry types."""
    POINT = "Point"
    LINESTRING = "LineString"
    POLYGON = "Polygon"
    MULTIPOINT = "MultiPoint"
    MULTILINESTRING = "MultiLineString"
    MULTIPOLYGON = "MultiPolygon"


# =============================================================================
# Shared Schemas
# =============================================================================


class ColumnDefinition(BaseModel):
    """Schema definition for a single column in a dataset."""
    name: str = Field(..., description="Column name")
    type: str = Field(..., description="Data type (string, integer, float, boolean)")
    description: str | None = Field(default=None, description="Column description")
    sample_values: list[Any] | None = Field(default=None, description="Sample values")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "population",
                "type": "integer",
                "description": "Total population in the census tract",
                "sample_values": [4521, 8320, 12045]
            }
        }
    )


class BoundsSchema(BaseModel):
    """Geographic bounding box."""
    minx: float = Field(..., description="Minimum longitude (west)")
    miny: float = Field(..., description="Minimum latitude (south)")
    maxx: float = Field(..., description="Maximum longitude (east)")
    maxy: float = Field(..., description="Maximum latitude (north)")


# =============================================================================
# Dataset Schemas
# =============================================================================


class DatasetSummary(BaseModel):
    """Summarized dataset info for catalog listings."""
    id: UUID
    name: str
    slug: str
    description: str | None = None
    category: DatasetCategory | str
    tier: DatasetTier | str
    geometry_type: GeometryType | str
    row_count: int | None = None
    source: str | None = None
    tags: list[str] | None = None
    last_updated: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class DatasetDetail(BaseModel):
    """Full dataset details including schema and preview."""
    id: UUID
    name: str
    slug: str
    description: str | None = None
    category: DatasetCategory | str
    tier: DatasetTier | str
    geometry_type: GeometryType | str
    row_count: int | None = None
    source: str | None = None
    source_url: str | None = None
    license: str | None = None
    update_frequency: str | None = None
    last_updated: datetime | None = None
    column_schema: list[ColumnDefinition] = Field(default_factory=list, description="Column definitions")
    tags: list[str] | None = None
    bounds: BoundsSchema | None = None
    sample_data: dict[str, Any] | None = Field(default=None, description="Sample GeoJSON features")
    table_name: str = Field(..., description="Actual PostGIS table name for queries")
    is_enabled: bool = Field(default=False, description="Whether user has enabled this dataset")
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EnabledDatasetInfo(BaseModel):
    """Info about a dataset enabled by a user."""
    id: UUID
    name: str
    slug: str
    category: DatasetCategory | str
    tier: DatasetTier | str
    geometry_type: GeometryType | str
    row_count: int | None = None
    table_name: str
    enabled_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# Request Schemas
# =============================================================================


class DatasetSearchParams(BaseModel):
    """Parameters for searching datasets."""
    search: str | None = Field(default=None, description="Search term for name, description, tags")
    category: DatasetCategory | str | None = Field(default=None, description="Filter by category")
    tier: DatasetTier | str | None = Field(default=None, description="Filter by tier")
    geometry_type: GeometryType | str | None = Field(default=None, description="Filter by geometry type")
    tags: list[str] | None = Field(default=None, description="Filter by tags (any match)")
    limit: int = Field(default=50, ge=1, le=100, description="Maximum results to return")
    offset: int = Field(default=0, ge=0, description="Number of results to skip")


class DatasetPreviewParams(BaseModel):
    """Parameters for previewing dataset data."""
    bbox: str | None = Field(
        default=None,
        description="Bounding box filter (minx,miny,maxx,maxy)",
        pattern=r'^-?\d+\.?\d*,-?\d+\.?\d*,-?\d+\.?\d*,-?\d+\.?\d*$'
    )
    limit: int = Field(default=100, ge=1, le=1000, description="Maximum features to return")


# =============================================================================
# Response Schemas
# =============================================================================


class DatasetCatalogResponse(BaseModel):
    """Response listing available datasets."""
    datasets: list[DatasetSummary] = Field(..., description="Available datasets")
    total: int = Field(..., description="Total matching datasets")
    categories: list[str] = Field(default_factory=list, description="Available categories")
    tiers: list[str] = Field(default_factory=list, description="Available tiers")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "datasets": [
                    {
                        "id": "550e8400-e29b-41d4-a716-446655440000",
                        "name": "US Census Tracts",
                        "slug": "census_tracts",
                        "description": "Census tract boundaries with demographic data",
                        "category": "demographics",
                        "tier": "free",
                        "geometry_type": "MultiPolygon",
                        "row_count": 84000,
                        "source": "US Census Bureau",
                        "tags": ["census", "demographics", "population"],
                        "last_updated": "2024-01-15T00:00:00Z"
                    }
                ],
                "total": 45,
                "categories": ["demographics", "infrastructure", "environment"],
                "tiers": ["free", "pro"]
            }
        }
    )


class EnableDatasetResponse(BaseModel):
    """Response after enabling a dataset."""
    success: bool = True
    dataset: EnabledDatasetInfo
    message: str = Field(default="Dataset enabled successfully")


class DisableDatasetResponse(BaseModel):
    """Response after disabling a dataset."""
    success: bool = True
    message: str = Field(default="Dataset disabled successfully")


class EnabledDatasetsResponse(BaseModel):
    """Response listing user's enabled datasets."""
    datasets: list[EnabledDatasetInfo] = Field(..., description="User's enabled datasets")
    total: int = Field(..., description="Total enabled datasets")


class DatasetPreviewResponse(BaseModel):
    """Response with dataset preview data."""
    dataset_id: UUID
    dataset_name: str
    features: dict[str, Any] = Field(..., description="GeoJSON FeatureCollection")
    total_in_bbox: int = Field(..., description="Total features in bounding box")
    returned: int = Field(..., description="Number of features returned")


# =============================================================================
# Error Schemas
# =============================================================================


class ObservatoryErrorCode(str, Enum):
    """Error codes for observatory operations."""
    DATASET_NOT_FOUND = "DATASET_NOT_FOUND"
    DATASET_ALREADY_ENABLED = "DATASET_ALREADY_ENABLED"
    DATASET_NOT_ENABLED = "DATASET_NOT_ENABLED"
    TIER_ACCESS_DENIED = "TIER_ACCESS_DENIED"
    MAX_DATASETS_EXCEEDED = "MAX_DATASETS_EXCEEDED"
    INVALID_BBOX = "INVALID_BBOX"
    QUERY_ERROR = "QUERY_ERROR"


class ObservatoryError(BaseModel):
    """Observatory operation error response."""
    success: bool = False
    error_code: ObservatoryErrorCode
    message: str
    details: str | None = None
    upgrade_required: bool = Field(
        default=False,
        description="Whether upgrading tier would resolve the error"
    )
