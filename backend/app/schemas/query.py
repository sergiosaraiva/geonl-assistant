"""
Query schemas - Request/Response models and QueryIntent for NL parsing.
"""
from enum import Enum
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

# =============================================================================
# Enums
# =============================================================================

class SpatialPredicate(str, Enum):
    """Supported spatial relationship predicates."""
    WITHIN = "within"
    CONTAINS = "contains"
    INTERSECTS = "intersects"
    DWITHIN = "dwithin"  # Distance within


class FilterOperator(str, Enum):
    """Supported filter operators."""
    EQ = "="
    NE = "!="
    GT = ">"
    GE = ">="
    LT = "<"
    LE = "<="
    LIKE = "LIKE"
    ILIKE = "ILIKE"
    IN = "IN"
    IS_NULL = "IS NULL"
    IS_NOT_NULL = "IS NOT NULL"


class OrderDirection(str, Enum):
    """Sort direction."""
    ASC = "ASC"
    DESC = "DESC"


# =============================================================================
# Spatial Context Models (for visual query builder)
# =============================================================================

class DrawnGeometry(BaseModel):
    """GeoJSON geometry drawn by user on map."""
    type: Literal["Polygon", "Point", "Circle"]
    coordinates: list[Any] = Field(default_factory=list)
    radius_meters: float | None = Field(default=None, ge=0, le=100000)
    center: list[float] | None = None  # [lng, lat] for Circle type

    model_config = ConfigDict(validate_default=True)

    @field_validator("coordinates")
    @classmethod
    def validate_coordinates(cls, v: list[Any], info) -> list[Any]:
        """Validate coordinate structure and bounds."""
        geom_type = info.data.get("type")
        if not v and geom_type != "Circle":
            # Circle type uses center instead of coordinates
            # For Polygon/Point, coordinates are required
            if geom_type == "Polygon":
                raise ValueError("Polygon requires coordinates")
            if geom_type == "Point":
                raise ValueError("Point requires coordinates")
        return v

    @field_validator("center")
    @classmethod
    def validate_center(cls, v: list[float] | None, info) -> list[float] | None:
        """Validate center coordinates for Circle type."""
        geom_type = info.data.get("type")
        if geom_type == "Circle" and v is None:
            raise ValueError("Circle requires center coordinates [lng, lat]")
        if v is not None:
            if len(v) != 2:
                raise ValueError("Center must have exactly 2 coordinates [lng, lat]")
            lng, lat = v
            if not (-180 <= lng <= 180):
                raise ValueError(f"Longitude {lng} out of range [-180, 180]")
            if not (-90 <= lat <= 90):
                raise ValueError(f"Latitude {lat} out of range [-90, 90]")
        return v

    @field_validator("radius_meters")
    @classmethod
    def validate_radius(cls, v: float | None, info) -> float | None:
        """Validate radius for Circle type."""
        geom_type = info.data.get("type")
        if geom_type == "Circle":
            if v is None or v <= 0:
                raise ValueError("Circle requires a positive radius_meters value")
        return v


class SelectedFeature(BaseModel):
    """Reference to a feature selected on the map."""
    layer_name: str = Field(..., min_length=1, max_length=100)
    feature_id: str | int | None = None
    geometry: dict | None = None  # GeoJSON geometry
    properties: dict | None = None  # Feature properties for context


class SpatialContext(BaseModel):
    """Spatial context from user map interactions (drawing/selection)."""
    drawn_geometry: DrawnGeometry | None = None
    selected_features: list[SelectedFeature] = Field(default_factory=list, max_length=100)
    buffer_meters: float | None = Field(default=None, ge=0, le=100000)


# =============================================================================
# QueryIntent Components
# =============================================================================

class Filter(BaseModel):
    """A single filter condition."""
    column: str
    operator: FilterOperator | str = FilterOperator.EQ
    value: Any


class ReferenceFilter(BaseModel):
    """Filter to identify reference geometry (e.g., 'Central Park')."""
    column: str
    operator: FilterOperator | str = FilterOperator.ILIKE
    value: str


class SpatialRelation(BaseModel):
    """Spatial relationship with another layer or spatial context."""
    predicate: SpatialPredicate | str
    reference_layer: str | None = None  # Optional if using spatial context
    reference_filter: ReferenceFilter | None = None
    distance_meters: float | None = None  # For dwithin queries
    # Spatial context references (for visual query builder)
    use_drawn_geometry: bool = False
    use_selected_feature: bool = False
    selected_feature_index: int | None = Field(default=None, ge=0, le=99)


class OrderBy(BaseModel):
    """Sort specification."""
    column: str
    direction: OrderDirection | str = OrderDirection.ASC


class QueryIntent(BaseModel):
    """
    Structured representation of a natural language GIS query.
    This is what the LLM outputs after parsing the user's question.
    """
    action: Literal["select", "count", "aggregate"] = "select"
    target_layer: str
    columns: list[str] = Field(default_factory=lambda: ["*"])
    filters: list[Filter] = Field(default_factory=list)
    spatial_relation: SpatialRelation | None = None
    order_by: OrderBy | None = None
    limit: int = Field(default=100, ge=1, le=1000)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "action": "select",
                "target_layer": "geo_restaurants",
                "columns": ["*"],
                "filters": [
                    {"column": "cuisine", "operator": "ILIKE", "value": "%pizza%"}
                ],
                "spatial_relation": {
                    "predicate": "dwithin",
                    "reference_layer": "geo_parks",
                    "reference_filter": {
                        "column": "name",
                        "operator": "ILIKE",
                        "value": "%Central Park%"
                    },
                    "distance_meters": 500
                },
                "limit": 100
            }
        }
    )


# =============================================================================
# API Request/Response Models
# =============================================================================

class QueryRequest(BaseModel):
    """Request body for natural language query."""
    query: str = Field(..., min_length=3, max_length=1000)
    session_id: UUID | None = Field(default=None, description="Optional session ID for context tracking")
    spatial_context: SpatialContext | None = Field(
        default=None,
        description="Optional spatial context from map drawing/selection"
    )


class QueryResponse(BaseModel):
    """Response from query execution."""
    success: bool
    query: str
    generated_sql: str | None = None
    result_count: int = 0
    geojson: dict | None = None
    explanation: str | None = None
    suggestions: list[str] = Field(default_factory=list)
    execution_time_ms: int = 0
    query_intent: QueryIntent | None = None


class ErrorDetail(BaseModel):
    """Error detail structure."""
    code: str
    message: str
    details: str | None = None


class ErrorResponse(BaseModel):
    """Standard error response."""
    success: bool = False
    error: ErrorDetail


# =============================================================================
# Query History Models
# =============================================================================

class QueryHistoryItem(BaseModel):
    """A single query history item."""
    id: UUID
    natural_query: str
    generated_sql: str | None = None
    result_count: int = 0
    execution_time_ms: int = 0
    success: bool = True
    error_message: str | None = None
    created_at: str  # ISO format datetime string

    model_config = ConfigDict(from_attributes=True)


class QueryHistoryResponse(BaseModel):
    """Response for query history endpoint."""
    items: list[QueryHistoryItem]
    total: int
    page: int
    page_size: int
    has_more: bool


class QueryHistoryParams(BaseModel):
    """Query parameters for history endpoint."""
    page: int = Field(default=1, ge=1, description="Page number (1-indexed)")
    page_size: int = Field(default=20, ge=1, le=100, description="Items per page")
    session_id: UUID | None = Field(default=None, description="Filter by session ID")
    success_only: bool = Field(default=False, description="Only return successful queries")
