"""
Pydantic schemas for vision API requests and responses.
"""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

# =============================================================================
# Enums
# =============================================================================


class AnalysisType(str, Enum):
    """Types of vision analysis."""

    SATELLITE = "satellite"
    PHOTO = "photo"
    MAP = "map"
    DOCUMENT = "document"
    LANDMARK = "landmark"
    GENERAL = "general"


class AnalysisStatus(str, Enum):
    """Status of a vision analysis."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class GeocodingAccuracy(str, Enum):
    """Accuracy levels for geocoding results."""

    ROOFTOP = "rooftop"
    STREET = "street"
    CITY = "city"
    REGION = "region"
    COUNTRY = "country"


# =============================================================================
# Request Schemas
# =============================================================================


class ImageAnalysisRequest(BaseModel):
    """Request for image analysis."""

    prompt: str = Field(
        default="Describe this image in the context of geographic information.",
        max_length=2000,
        description="Custom prompt for image analysis",
    )
    analysis_type: AnalysisType = Field(
        default=AnalysisType.GENERAL,
        description="Type of analysis to perform",
    )
    extract_locations: bool = Field(
        default=True,
        description="Attempt to extract location references from the image",
    )
    max_tokens: int = Field(
        default=1000,
        ge=100,
        le=4000,
        description="Maximum tokens for LLM response",
    )


class AddressExtractionRequest(BaseModel):
    """Request for address extraction from document."""

    geocode_addresses: bool = Field(
        default=True,
        description="Automatically geocode extracted addresses",
    )
    country_bias: str | None = Field(
        default=None,
        max_length=2,
        description="ISO 3166-1 alpha-2 country code for geocoding bias",
    )
    max_addresses: int = Field(
        default=100,
        ge=1,
        le=500,
        description="Maximum addresses to extract",
    )


class ReferencePoint(BaseModel):
    """A known point for georeferencing map images."""

    pixel_x: int = Field(..., ge=0, description="X pixel coordinate in the image")
    pixel_y: int = Field(..., ge=0, description="Y pixel coordinate in the image")
    lat: float = Field(..., ge=-90, le=90, description="Latitude of the reference point")
    lon: float = Field(..., ge=-180, le=180, description="Longitude of the reference point")


class MapToGeoJSONRequest(BaseModel):
    """Request for map image to GeoJSON conversion."""

    reference_points: list[ReferencePoint] = Field(
        default_factory=list,
        max_length=10,
        description="Known reference points for georeferencing",
    )
    feature_types: list[str] = Field(
        default_factory=lambda: ["point", "line", "polygon"],
        description="Types of features to extract",
    )


class LandmarkDetectionRequest(BaseModel):
    """Request for landmark detection and geolocation."""

    search_radius_km: float = Field(
        default=100,
        ge=1,
        le=1000,
        description="Search radius for landmark matching in kilometers",
    )


# =============================================================================
# Response Schemas
# =============================================================================


class BoundingBox(BaseModel):
    """Bounding box coordinates (normalized 0-1)."""

    x_min: float = Field(ge=0, le=1)
    y_min: float = Field(ge=0, le=1)
    x_max: float = Field(ge=0, le=1)
    y_max: float = Field(ge=0, le=1)


class DetectedFeature(BaseModel):
    """A feature detected in an image."""

    feature_type: str
    description: str
    bounding_box: BoundingBox | None = None
    confidence: float = Field(ge=0, le=1)


class LocationReference(BaseModel):
    """A location reference found in analysis."""

    text: str
    location_type: str  # city, landmark, address, coordinates
    geocoded_lat: float | None = None
    geocoded_lon: float | None = None
    confidence: float = Field(ge=0, le=1)


class ImageAnalysisResult(BaseModel):
    """Result of image analysis."""

    analysis_id: UUID
    description: str
    detected_features: list[DetectedFeature] = Field(default_factory=list)
    location_references: list[LocationReference] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    model_used: str
    processing_time_ms: int


class AddressComponents(BaseModel):
    """Parsed address components."""

    street: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None


class GeocodedLocation(BaseModel):
    """Geocoding result for an address."""

    lat: float
    lon: float
    accuracy: GeocodingAccuracy
    source: str


class ExtractedAddressResponse(BaseModel):
    """An extracted address with geocoding result."""

    raw_text: str
    normalized: str | None = None
    components: AddressComponents | None = None
    confidence: float = Field(ge=0, le=1)
    geocoded: GeocodedLocation | None = None


class AddressExtractionResult(BaseModel):
    """Result of address extraction from document."""

    analysis_id: UUID
    document_pages: int
    total_addresses_found: int
    addresses: list[ExtractedAddressResponse]
    geojson: dict[str, Any] | None = None  # FeatureCollection of geocoded addresses
    processing_time_ms: int


class MapToGeoJSONResult(BaseModel):
    """Result of map image to GeoJSON conversion."""

    analysis_id: UUID
    geojson: dict[str, Any]  # FeatureCollection
    feature_count: int
    georeferenced: bool
    crs: str
    warnings: list[str] = Field(default_factory=list)
    processing_time_ms: int


class LandmarkLocation(BaseModel):
    """A possible location for a detected landmark."""

    name: str
    lat: float
    lon: float
    country: str
    match_score: float = Field(ge=0, le=1)


class DetectedLandmark(BaseModel):
    """A detected landmark with potential location."""

    name: str
    description: str
    confidence: float = Field(ge=0, le=1)
    possible_locations: list[LandmarkLocation] = Field(default_factory=list)


class LandmarkDetectionResult(BaseModel):
    """Result of landmark detection."""

    analysis_id: UUID
    landmarks: list[DetectedLandmark]
    most_likely_location: GeocodedLocation | None = None
    confidence: float = Field(ge=0, le=1)
    processing_time_ms: int


# =============================================================================
# List/History Schemas
# =============================================================================


class VisionAnalysisSummary(BaseModel):
    """Summary of a vision analysis for listings."""

    id: UUID
    analysis_type: AnalysisType
    original_filename: str | None
    status: AnalysisStatus
    result_summary: str | None = None
    feature_count: int | None = None
    address_count: int | None = None
    created_at: datetime
    completed_at: datetime | None = None


class VisionAnalysisListResponse(BaseModel):
    """Response for listing vision analyses."""

    analyses: list[VisionAnalysisSummary]
    total: int
    page: int
    page_size: int
    has_more: bool


class VisionAnalysisDetail(BaseModel):
    """Detailed view of a vision analysis."""

    id: UUID
    analysis_type: AnalysisType
    original_filename: str | None
    content_type: str | None
    file_size_bytes: int
    status: AnalysisStatus
    analysis_result: dict[str, Any]
    extracted_features: dict[str, Any] | None = None
    extracted_addresses: list[dict[str, Any]] | None = None
    processing_time_ms: int | None = None
    model_used: str | None = None
    tokens_used: int | None = None
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None = None
