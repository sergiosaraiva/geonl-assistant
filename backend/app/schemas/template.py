"""
Template schemas for request/response validation.
"""
from datetime import datetime
from enum import Enum
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

# =============================================================================
# Enums
# =============================================================================

class TemplateCategory(str, Enum):
    """Template categories."""
    RETAIL_REAL_ESTATE = "retail_real_estate"
    LOGISTICS_OPERATIONS = "logistics_operations"
    MARKETING_SALES = "marketing_sales"
    PUBLIC_SECTOR = "public_sector"
    CUSTOM = "custom"


class StepType(str, Enum):
    """Wizard step types."""
    INPUT = "input"
    SELECT = "select"
    MULTI_SELECT = "multi_select"
    MAP_SELECT = "map_select"  # Draw area on map
    LAYER_SELECT = "layer_select"  # Select from available layers
    LOCATION_SELECT = "location_select"  # Pick a point on map
    NUMBER = "number"
    CONFIRMATION = "confirmation"


class ExecutionStatus(str, Enum):
    """Template execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


# =============================================================================
# Step Definition Schemas
# =============================================================================

class StepOption(BaseModel):
    """Option for select-type steps."""
    value: str
    label: str
    description: str | None = None
    icon: str | None = None


class StepValidation(BaseModel):
    """Validation rules for a step."""
    required: bool = True
    min_length: int | None = None
    max_length: int | None = None
    min_value: float | None = None
    max_value: float | None = None
    pattern: str | None = None  # Regex pattern
    custom_message: str | None = None


class TemplateStep(BaseModel):
    """
    Definition of a single wizard step.

    Steps can collect various types of input from users,
    from simple text to map selections.
    """
    id: str = Field(..., min_length=1, max_length=50)
    type: StepType
    title: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    field: str = Field(..., min_length=1, max_length=100)  # Field name for collected data
    placeholder: str | None = None
    default_value: Any | None = None
    options: list[StepOption] | None = None  # For select types
    validation: StepValidation | None = None

    # Conditional display
    show_if: dict[str, Any] | None = None  # {"field_name": "expected_value"}

    # Map-specific options
    geometry_type: Literal["polygon", "circle", "rectangle", "point"] | None = None
    buffer_enabled: bool = False  # Show buffer slider


class WorkflowConfig(BaseModel):
    """
    Configuration for the workflow that executes after wizard completion.
    """
    goal_template: str  # Template string with {field_name} placeholders
    required_layers: list[str] = Field(default_factory=list)
    operations: list[dict[str, Any]] = Field(default_factory=list)


class OutputConfig(BaseModel):
    """Configuration for template outputs."""
    primary: Literal["map", "table", "report"] = "map"
    include_table: bool = True
    include_export: bool = True
    include_report: bool = False
    visualization_type: str | None = None  # e.g., "choropleth", "heatmap"


class TemplateDefinition(BaseModel):
    """
    Complete template definition structure.

    This defines the wizard steps, workflow configuration,
    and output options for a template.
    """
    steps: list[TemplateStep] = Field(..., min_length=1)
    workflow: WorkflowConfig
    outputs: OutputConfig = Field(default_factory=OutputConfig)

    @field_validator("steps")
    @classmethod
    def validate_unique_step_ids(cls, v: list[TemplateStep]) -> list[TemplateStep]:
        """Ensure all step IDs are unique."""
        ids = [step.id for step in v]
        if len(ids) != len(set(ids)):
            raise ValueError("Step IDs must be unique")
        return v


# =============================================================================
# Request Schemas
# =============================================================================

class CreateTemplateRequest(BaseModel):
    """Request to create a new template."""
    name: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")
    description: str | None = None
    short_description: str | None = Field(None, max_length=500)
    category: TemplateCategory = TemplateCategory.CUSTOM
    tags: list[str] = Field(default_factory=list, max_length=10)
    definition: TemplateDefinition
    icon: str | None = Field(None, max_length=100)
    thumbnail_url: str | None = Field(None, max_length=500)
    color: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")
    is_public: bool = False


class UpdateTemplateRequest(BaseModel):
    """Request to update a template."""
    name: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = None
    short_description: str | None = Field(None, max_length=500)
    category: TemplateCategory | None = None
    tags: list[str] | None = Field(None, max_length=10)
    definition: TemplateDefinition | None = None
    icon: str | None = Field(None, max_length=100)
    thumbnail_url: str | None = Field(None, max_length=500)
    color: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")
    is_public: bool | None = None
    is_active: bool | None = None


class ExecuteTemplateRequest(BaseModel):
    """Request to execute a template with user inputs."""
    template_id: UUID | None = None
    template_slug: str | None = None
    inputs: dict[str, Any] = Field(...)

    @field_validator("inputs")
    @classmethod
    def validate_inputs(cls, v: dict[str, Any]) -> dict[str, Any]:
        """Validate inputs are not empty."""
        if not v:
            raise ValueError("At least one input is required")
        return v


# =============================================================================
# Response Schemas
# =============================================================================

class TemplateSummary(BaseModel):
    """Summary of a template for listings."""
    id: UUID
    name: str
    slug: str
    short_description: str | None
    category: str
    tags: list[str]
    icon: str | None
    thumbnail_url: str | None
    color: str | None
    is_system: bool
    is_public: bool
    use_count: int
    featured_order: int | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TemplateResponse(BaseModel):
    """Full template details."""
    id: UUID
    name: str
    slug: str
    description: str | None
    short_description: str | None
    category: str
    tags: list[str]
    definition: dict  # TemplateDefinition as dict
    icon: str | None
    thumbnail_url: str | None
    color: str | None
    is_system: bool
    is_public: bool
    created_by: UUID | None
    use_count: int
    featured_order: int | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TemplateListResponse(BaseModel):
    """Paginated list of templates."""
    templates: list[TemplateSummary]
    total: int
    categories: list[str] = Field(default_factory=list)


class TemplateExecutionResponse(BaseModel):
    """Response for template execution."""
    id: UUID
    template_id: UUID
    template_name: str
    status: ExecutionStatus
    workflow_id: UUID | None
    result_summary: dict | None
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class TemplateExecutionListResponse(BaseModel):
    """List of template executions."""
    executions: list[TemplateExecutionResponse]
    total: int


# =============================================================================
# Category Descriptions
# =============================================================================

CATEGORY_DESCRIPTIONS: dict[str, dict[str, str]] = {
    TemplateCategory.RETAIL_REAL_ESTATE.value: {
        "name": "Retail & Real Estate",
        "description": "Site selection, competitor analysis, trade areas, and demographic profiling",
        "icon": "store",
    },
    TemplateCategory.LOGISTICS_OPERATIONS.value: {
        "name": "Logistics & Operations",
        "description": "Delivery zones, fleet coverage, service areas, and route optimization",
        "icon": "truck",
    },
    TemplateCategory.MARKETING_SALES.value: {
        "name": "Marketing & Sales",
        "description": "Customer density, market penetration, territory planning, and lead scoring",
        "icon": "target",
    },
    TemplateCategory.PUBLIC_SECTOR.value: {
        "name": "Public Sector",
        "description": "Emergency response, resource allocation, constituent services, and infrastructure",
        "icon": "building",
    },
    TemplateCategory.CUSTOM.value: {
        "name": "Custom",
        "description": "User-created templates",
        "icon": "settings",
    },
}
