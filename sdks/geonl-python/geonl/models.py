"""
GeoNL SDK Data Models
"""
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExportFormat(str, Enum):
    """Available export formats."""

    GEOJSON = "geojson"
    SHAPEFILE = "shapefile"
    CSV = "csv"
    KML = "kml"


class GeometryType(str, Enum):
    """Geometry types."""

    POINT = "Point"
    LINE_STRING = "LineString"
    POLYGON = "Polygon"
    MULTI_POINT = "MultiPoint"
    MULTI_LINE_STRING = "MultiLineString"
    MULTI_POLYGON = "MultiPolygon"


class Column(BaseModel):
    """Column metadata."""

    name: str
    type: str
    nullable: bool = True
    sample_values: list[Any] | None = None


class Layer(BaseModel):
    """Layer information."""

    id: str
    name: str
    table_name: str
    geometry_type: GeometryType
    columns: list[Column]
    record_count: int

    model_config = ConfigDict(use_enum_values=True)


class QueryResult(BaseModel):
    """Result of a natural language query."""

    success: bool
    query: str
    generated_sql: str | None = None
    result_count: int
    geojson: dict[str, Any]  # GeoJSON FeatureCollection
    explanation: str
    suggestions: list[str] = Field(default_factory=list)
    execution_time_ms: float

    @property
    def features(self) -> list[dict[str, Any]]:
        """Get the features from the GeoJSON."""
        return self.geojson.get("features", [])

    @property
    def is_empty(self) -> bool:
        """Check if the result has no features."""
        return self.result_count == 0


class TemplateSummary(BaseModel):
    """Summary of a template."""

    id: str
    name: str
    slug: str
    short_description: str | None = None
    category: str
    tags: list[str] = Field(default_factory=list)
    icon: str | None = None
    color: str | None = None
    is_system: bool
    is_public: bool
    use_count: int
    featured_order: int | None = None
    created_at: datetime


class Template(TemplateSummary):
    """Full template details."""

    description: str | None = None
    definition: dict[str, Any]
    created_by: str | None = None
    is_active: bool
    updated_at: datetime


class ExecutionStatus(str, Enum):
    """Template execution status."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class TemplateExecution(BaseModel):
    """Template execution record."""

    id: str
    template_id: str
    template_name: str
    status: ExecutionStatus
    workflow_id: str | None = None
    result_summary: dict[str, Any] | None = None
    error_message: str | None = None
    started_at: datetime
    completed_at: datetime | None = None

    model_config = ConfigDict(use_enum_values=True)

    @property
    def is_complete(self) -> bool:
        """Check if execution is complete."""
        return self.status in (ExecutionStatus.COMPLETED, ExecutionStatus.FAILED)

    @property
    def is_successful(self) -> bool:
        """Check if execution completed successfully."""
        return self.status == ExecutionStatus.COMPLETED


class APIKeyInfo(BaseModel):
    """API key information (returned after creation)."""

    id: str
    name: str
    key: str  # Only returned once at creation
    key_prefix: str
    scopes: list[str]
    rate_limit_per_minute: int
    expires_at: datetime | None = None
    created_at: datetime


class UsageSummary(BaseModel):
    """Usage statistics."""

    total_requests: int
    total_errors: int
    total_tokens: int
    requests_by_endpoint: dict[str, int]
    requests_by_day: list[dict[str, Any]]
