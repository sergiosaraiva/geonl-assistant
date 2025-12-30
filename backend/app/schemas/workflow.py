"""
Workflow schemas - Request/Response models for agentic GIS workflows.
"""
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# =============================================================================
# Enums
# =============================================================================

class WorkflowStatus(str, Enum):
    """Workflow execution status."""
    PLANNING = "planning"
    AWAITING_APPROVAL = "awaiting_approval"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class StepStatus(str, Enum):
    """Individual step execution status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class OperationType(str, Enum):
    """Available operation types for workflow steps."""
    SPATIAL_QUERY = "spatial_query"
    BUFFER = "buffer"
    INTERSECTION = "intersection"
    UNION = "union"
    DIFFERENCE = "difference"
    AGGREGATE = "aggregate"
    SCORE = "score"
    FILTER = "filter"


# =============================================================================
# Step Schemas
# =============================================================================

class PlannedStep(BaseModel):
    """A planned step in a workflow (before execution)."""
    step_number: int
    operation: OperationType
    description: str
    parameters: dict[str, Any] = Field(default_factory=dict)
    depends_on: list[int] = Field(default_factory=list)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "step_number": 1,
                "operation": "spatial_query",
                "description": "Find all coffee shops in downtown Seattle",
                "parameters": {
                    "layer": "geo_restaurants",
                    "filters": [{"column": "cuisine", "operator": "ILIKE", "value": "%coffee%"}],
                    "spatial_filter": {
                        "predicate": "within",
                        "reference_area": "downtown_seattle"
                    }
                },
                "depends_on": []
            }
        }
    )


class WorkflowStepResponse(BaseModel):
    """Response model for a workflow step."""
    id: UUID
    workflow_id: UUID
    step_number: int
    operation_type: str
    description: str
    parameters: dict[str, Any] | None = None
    depends_on: list[int] | None = None
    status: StepStatus
    result: dict[str, Any] | None = None
    result_count: int | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class StepExecutionResult(BaseModel):
    """Result from executing a single step."""
    step_number: int
    status: StepStatus
    result_count: int | None = None
    geojson: dict[str, Any] | None = None
    summary: str | None = None
    error_message: str | None = None
    execution_time_ms: int = 0


# =============================================================================
# Workflow Plan Schemas
# =============================================================================

class WorkflowPlan(BaseModel):
    """The complete plan for a workflow."""
    goal: str
    steps: list[PlannedStep]
    estimated_steps: int
    reasoning: str = Field(
        ...,
        description="Explanation of why this plan was chosen"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "goal": "Find the best location for a coffee shop in downtown Seattle",
                "steps": [
                    {
                        "step_number": 1,
                        "operation": "spatial_query",
                        "description": "Map existing coffee shops in downtown Seattle",
                        "parameters": {"layer": "geo_restaurants"},
                        "depends_on": []
                    }
                ],
                "estimated_steps": 5,
                "reasoning": "This analysis requires mapping competition, analyzing foot traffic, and scoring locations."
            }
        }
    )


# =============================================================================
# Request Schemas
# =============================================================================

class WorkflowCreateRequest(BaseModel):
    """Request to create a new workflow."""
    goal: str = Field(
        ...,
        min_length=10,
        max_length=1000,
        description="The analysis goal in natural language"
    )
    auto_execute: bool = Field(
        default=False,
        description="If true, start execution immediately after planning"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "goal": "Find the best location for a coffee shop in downtown Seattle",
                "auto_execute": False
            }
        }
    )


class WorkflowApprovalRequest(BaseModel):
    """Request to approve and optionally modify a workflow plan."""
    approved: bool = True
    modified_steps: list[PlannedStep] | None = Field(
        default=None,
        description="Optional modified steps to replace the original plan"
    )


class WorkflowExecuteRequest(BaseModel):
    """Request to execute (or continue) a workflow."""
    continue_on_error: bool = Field(
        default=False,
        description="If true, continue execution even if a step fails"
    )


# =============================================================================
# Response Schemas
# =============================================================================

class WorkflowResponse(BaseModel):
    """Full workflow response."""
    id: UUID
    user_id: UUID
    goal: str
    status: WorkflowStatus
    plan: WorkflowPlan | None = None
    current_step: int = 0
    total_steps: int = 0
    steps: list[WorkflowStepResponse] = Field(default_factory=list)
    results: dict[str, Any] | None = None
    final_summary: str | None = None
    error_message: str | None = None
    schema_version: int = 1
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class WorkflowSummaryResponse(BaseModel):
    """Summary of a workflow (for listing)."""
    id: UUID
    goal: str
    status: WorkflowStatus
    current_step: int = 0
    total_steps: int = 0
    created_at: datetime
    completed_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class WorkflowListResponse(BaseModel):
    """Paginated list of workflows."""
    workflows: list[WorkflowSummaryResponse]
    total: int
    page: int
    page_size: int
    has_more: bool


class WorkflowProgressResponse(BaseModel):
    """Real-time progress update for a workflow."""
    workflow_id: UUID
    status: WorkflowStatus
    current_step: int
    total_steps: int
    current_step_description: str | None = None
    latest_result: StepExecutionResult | None = None
    is_complete: bool = False


class WorkflowFinalResult(BaseModel):
    """Final result of a completed workflow."""
    workflow_id: UUID
    goal: str
    status: WorkflowStatus
    total_steps: int
    successful_steps: int
    final_summary: str
    recommendations: list[str] = Field(default_factory=list)
    geojson: dict[str, Any] | None = None
    step_results: list[StepExecutionResult] = Field(default_factory=list)
    execution_time_ms: int = 0


# =============================================================================
# Error Schemas
# =============================================================================

class WorkflowErrorResponse(BaseModel):
    """Error response for workflow operations."""
    success: bool = False
    error: str
    error_code: str | None = None
    workflow_id: UUID | None = None
    failed_step: int | None = None
    correlation_id: str | None = None
    recoverable: bool = False
    suggestions: list[str] = Field(default_factory=list)
