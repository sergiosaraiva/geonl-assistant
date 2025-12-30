"""
Operation schemas - Models for geometric operations via natural language.

These schemas define the structure for:
- Operation types (buffer, union, intersection, etc.)
- Operation parameters (distances, units, filters)
- Operation requests and responses
- Chained operations
"""
from datetime import datetime
from enum import Enum
from typing import Any, Literal, Union
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


# =============================================================================
# Enums
# =============================================================================

class OperationType(str, Enum):
    """Supported geometric operation types."""
    BUFFER = "buffer"
    UNION = "union"
    INTERSECTION = "intersection"
    DIFFERENCE = "difference"
    CENTROID = "centroid"
    AREA = "area"
    LENGTH = "length"
    DISSOLVE = "dissolve"
    CLIP = "clip"
    CONVEX_HULL = "convex_hull"


class DistanceUnit(str, Enum):
    """Supported distance units."""
    METERS = "meters"
    KILOMETERS = "kilometers"
    MILES = "miles"
    FEET = "feet"


class AreaUnit(str, Enum):
    """Supported area units."""
    SQUARE_METERS = "square_meters"
    SQUARE_KILOMETERS = "square_kilometers"
    ACRES = "acres"
    HECTARES = "hectares"
    SQUARE_MILES = "square_miles"


class LengthUnit(str, Enum):
    """Supported length units."""
    METERS = "meters"
    KILOMETERS = "kilometers"
    MILES = "miles"
    FEET = "feet"


class AggregateFunction(str, Enum):
    """Supported aggregate functions for dissolve operations."""
    SUM = "SUM"
    COUNT = "COUNT"
    AVG = "AVG"
    MIN = "MIN"
    MAX = "MAX"
    FIRST = "FIRST"
    LAST = "LAST"


class CapStyle(str, Enum):
    """Buffer end cap styles."""
    ROUND = "round"
    FLAT = "flat"
    SQUARE = "square"


# =============================================================================
# Value Objects
# =============================================================================

class Distance(BaseModel):
    """Distance specification with unit conversion."""
    value: float = Field(..., gt=0, description="Distance value (must be positive)")
    unit: DistanceUnit = Field(default=DistanceUnit.METERS)

    # Conversion factors to meters
    _TO_METERS = {
        DistanceUnit.METERS: 1.0,
        DistanceUnit.KILOMETERS: 1000.0,
        DistanceUnit.MILES: 1609.34,
        DistanceUnit.FEET: 0.3048,
    }

    def to_meters(self) -> float:
        """Convert to meters for PostGIS."""
        return self.value * self._TO_METERS[self.unit]

    def __str__(self) -> str:
        return f"{self.value} {self.unit.value}"


class OperationFilter(BaseModel):
    """Filter condition for source data in operations."""
    column: str = Field(..., min_length=1, max_length=63)
    operator: str = Field(
        default="=",
        pattern=r"^(=|!=|>|<|>=|<=|LIKE|ILIKE|IN)$"
    )
    value: Union[str, int, float, list[Any]]

    @field_validator("column")
    @classmethod
    def validate_column_name(cls, v: str) -> str:
        """Ensure column name is safe (alphanumeric + underscore only)."""
        if not v.replace("_", "").isalnum():
            raise ValueError("Column name must be alphanumeric with underscores only")
        return v.lower()


class Aggregation(BaseModel):
    """Aggregation specification for dissolve operations."""
    column: str = Field(..., min_length=1, max_length=63)
    function: AggregateFunction
    alias: str | None = Field(default=None, max_length=63)

    @field_validator("column")
    @classmethod
    def validate_column_name(cls, v: str) -> str:
        """Ensure column name is safe."""
        if not v.replace("_", "").isalnum():
            raise ValueError("Column name must be alphanumeric with underscores only")
        return v.lower()


# =============================================================================
# Operation Parameters
# =============================================================================

class BufferParameters(BaseModel):
    """Parameters specific to buffer operations."""
    distance: Distance
    dissolve: bool = Field(default=False, description="Merge overlapping buffers")
    cap_style: CapStyle = Field(default=CapStyle.ROUND)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "distance": {"value": 500, "unit": "meters"},
                "dissolve": False,
                "cap_style": "round"
            }
        }
    )


class UnionParameters(BaseModel):
    """Parameters specific to union operations."""
    group_by: str | None = Field(
        default=None,
        description="Optional column to group by before union"
    )


class IntersectionParameters(BaseModel):
    """Parameters specific to intersection operations."""
    target_layer: str = Field(..., description="Second layer for intersection")
    target_filter: OperationFilter | None = None


class DifferenceParameters(BaseModel):
    """Parameters specific to difference operations."""
    subtract_layer: str = Field(..., description="Layer to subtract")
    subtract_filter: OperationFilter | None = None


class DissolveParameters(BaseModel):
    """Parameters specific to dissolve operations."""
    group_by: str = Field(..., description="Column to group features by")
    aggregations: list[Aggregation] = Field(default_factory=list)

    @field_validator("group_by")
    @classmethod
    def validate_group_by(cls, v: str) -> str:
        """Ensure group_by column name is safe."""
        if not v.replace("_", "").isalnum():
            raise ValueError("Column name must be alphanumeric with underscores only")
        return v.lower()


class AreaParameters(BaseModel):
    """Parameters specific to area calculations."""
    unit: AreaUnit = Field(default=AreaUnit.SQUARE_METERS)
    aggregate: bool = Field(
        default=False,
        description="Return total area vs per-feature"
    )

    # Conversion factors from square meters
    _FROM_SQM = {
        AreaUnit.SQUARE_METERS: 1.0,
        AreaUnit.SQUARE_KILOMETERS: 1e-6,
        AreaUnit.ACRES: 0.000247105,
        AreaUnit.HECTARES: 0.0001,
        AreaUnit.SQUARE_MILES: 3.861e-7,
    }

    def get_conversion_factor(self) -> float:
        """Get conversion factor from square meters."""
        return self._FROM_SQM[self.unit]


class LengthParameters(BaseModel):
    """Parameters specific to length calculations."""
    unit: LengthUnit = Field(default=LengthUnit.METERS)
    aggregate: bool = Field(
        default=False,
        description="Return total length vs per-feature"
    )

    # Conversion factors from meters
    _FROM_METERS = {
        LengthUnit.METERS: 1.0,
        LengthUnit.KILOMETERS: 0.001,
        LengthUnit.MILES: 0.000621371,
        LengthUnit.FEET: 3.28084,
    }

    def get_conversion_factor(self) -> float:
        """Get conversion factor from meters."""
        return self._FROM_METERS[self.unit]


class ClipParameters(BaseModel):
    """Parameters specific to clip operations."""
    clip_layer: str = Field(..., description="Layer defining clip boundary")
    clip_filter: OperationFilter | None = None


class CentroidParameters(BaseModel):
    """Parameters for centroid operations (no special params needed)."""
    pass


class ConvexHullParameters(BaseModel):
    """Parameters for convex hull operations."""
    aggregate: bool = Field(
        default=False,
        description="Create single hull from all features vs per-feature"
    )


# Type union for all parameter types
OperationParameters = Union[
    BufferParameters,
    UnionParameters,
    IntersectionParameters,
    DifferenceParameters,
    DissolveParameters,
    AreaParameters,
    LengthParameters,
    ClipParameters,
    CentroidParameters,
    ConvexHullParameters,
    dict,  # Fallback for simple operations with no parameters
]


# =============================================================================
# Operation Intent
# =============================================================================

class OperationIntent(BaseModel):
    """
    Structured representation of a geometric operation request.
    Parsed from natural language by the LLM.
    """
    operation: OperationType
    source_layer: str = Field(..., description="Layer to perform operation on")
    source_filter: OperationFilter | None = None
    parameters: OperationParameters = Field(default_factory=dict)
    output_name: str | None = Field(
        default=None,
        description="User-specified name for the result layer"
    )
    limit: int = Field(default=10000, ge=1, le=50000)

    @field_validator("source_layer")
    @classmethod
    def validate_layer_name(cls, v: str) -> str:
        """Ensure layer name is safe (alphanumeric + underscore only)."""
        if not v.replace("_", "").isalnum():
            raise ValueError("Layer name must be alphanumeric with underscores only")
        return v.lower()

    @field_validator("output_name")
    @classmethod
    def validate_output_name(cls, v: str | None) -> str | None:
        """Ensure output name is safe if provided."""
        if v is None:
            return None
        if not v.replace("_", "").replace(" ", "").isalnum():
            raise ValueError("Output name must be alphanumeric with underscores/spaces only")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "operation": "buffer",
                "source_layer": "hospitals",
                "source_filter": {
                    "column": "emergency_services",
                    "operator": "=",
                    "value": True
                },
                "parameters": {
                    "distance": {"value": 1, "unit": "kilometers"},
                    "dissolve": False
                },
                "output_name": "hospital_coverage_zones"
            }
        }
    )


class ChainedOperationIntent(BaseModel):
    """Multi-step operation chain for complex workflows."""
    chain: list[OperationIntent] = Field(..., min_length=1, max_length=5)

    @field_validator("chain")
    @classmethod
    def validate_chain(cls, v: list[OperationIntent]) -> list[OperationIntent]:
        """Validate chain has proper output aliases for references."""
        output_names = set()
        for i, op in enumerate(v):
            if op.output_name:
                output_names.add(op.output_name)
        return v


# =============================================================================
# API Request/Response Models
# =============================================================================

class OperationRequest(BaseModel):
    """API request for geometric operation."""
    query: str = Field(..., min_length=3, max_length=2000)
    session_id: UUID | None = None
    auto_confirm: bool = Field(
        default=False,
        description="Skip confirmation for trusted operations"
    )


class OperationPreview(BaseModel):
    """Preview of operation before execution."""
    operation_id: str
    operation_type: OperationType
    description: str
    estimated_features: int
    estimated_execution_time_ms: int
    source_feature_count: int
    warnings: list[str] = Field(default_factory=list)
    requires_confirmation: bool = True
    preview_geojson: dict | None = Field(
        default=None,
        description="Optional sample of affected features"
    )


class OperationConfirmRequest(BaseModel):
    """Request to confirm and execute a previewed operation."""
    operation_id: str
    output_name: str | None = Field(
        default=None,
        description="Optional name for the result layer"
    )


class OperationResult(BaseModel):
    """Result of a completed geometric operation."""
    success: bool
    operation_id: str
    operation_type: OperationType
    query: str
    generated_sql: str | None = None
    result_count: int
    geojson: dict  # FeatureCollection
    explanation: str
    output_layer_id: str = Field(
        ...,
        description="Reference ID for follow-up queries (e.g., $buffer_result)"
    )
    execution_time_ms: int
    warnings: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)


class OperationError(BaseModel):
    """Error response for failed operations."""
    success: bool = False
    error_code: str
    message: str
    details: dict | None = None
    suggestions: list[str] = Field(default_factory=list)


# =============================================================================
# Session & Temporary Layer Models
# =============================================================================

class TemporaryLayer(BaseModel):
    """Metadata for a session-scoped temporary result layer."""
    layer_id: str  # UUID string
    session_id: str
    name: str  # User-friendly name
    created_at: datetime
    expires_at: datetime
    operation_type: OperationType
    source_query: str
    feature_count: int
    geometry_type: str  # Point, LineString, Polygon, MultiPolygon, etc.
    bbox: list[float] = Field(..., min_length=4, max_length=4)  # [minx, miny, maxx, maxy]
    properties: list[str] = Field(default_factory=list)  # Available property columns

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "layer_id": "550e8400-e29b-41d4-a716-446655440000",
                "session_id": "session_123",
                "name": "hospital_buffers",
                "created_at": "2024-12-24T10:00:00Z",
                "expires_at": "2024-12-24T12:00:00Z",
                "operation_type": "buffer",
                "source_query": "Create 1km buffer around hospitals",
                "feature_count": 45,
                "geometry_type": "Polygon",
                "bbox": [-74.1, 40.6, -73.7, 40.9],
                "properties": ["id", "name", "buffer_distance_m"]
            }
        }
    )


class SessionState(BaseModel):
    """Session state including temporary layers."""
    session_id: str
    temporary_layers: list[TemporaryLayer] = Field(default_factory=list)
    max_temp_layers: int = 10

    def get_layer_by_name(self, name: str) -> TemporaryLayer | None:
        """Find a temporary layer by name."""
        for layer in self.temporary_layers:
            if layer.name == name:
                return layer
        return None

    def get_layer_by_id(self, layer_id: str) -> TemporaryLayer | None:
        """Find a temporary layer by ID."""
        for layer in self.temporary_layers:
            if layer.layer_id == layer_id:
                return layer
        return None
