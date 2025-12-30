"""Unit tests for WorkflowStateManager service."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
from datetime import datetime, UTC

from app.services.agents.state_manager import WorkflowStateManager
from app.models.workflow import Workflow, WorkflowStep, WorkflowStatus, StepStatus
from app.schemas.workflow import WorkflowPlan, PlannedStep, OperationType


@pytest.fixture
def state_manager():
    """Create a WorkflowStateManager instance."""
    return WorkflowStateManager()


@pytest.fixture
def sample_plan():
    """Create a sample workflow plan."""
    return WorkflowPlan(
        goal="Find parks near hospitals",
        reasoning="Test reasoning",
        steps=[
            PlannedStep(
                step_number=1,
                operation=OperationType.SPATIAL_QUERY,
                description="Find all hospitals",
                parameters={"layer": "geo_hospitals"},
                depends_on=[]
            ),
            PlannedStep(
                step_number=2,
                operation=OperationType.BUFFER,
                description="Create 1km buffer around hospitals",
                parameters={"input_layer": "step_1_result", "distance_meters": 1000},
                depends_on=[1]
            ),
        ],
        estimated_steps=2
    )


class TestToResponse:
    """Tests for response conversion."""

    def test_to_response_basic(self, state_manager):
        """Test converting workflow to response."""
        workflow = MagicMock(spec=Workflow)
        workflow.id = uuid4()
        workflow.user_id = uuid4()
        workflow.goal = "Test goal"
        workflow.status = WorkflowStatus.PLANNING.value
        workflow.plan = None
        workflow.current_step = 0
        workflow.steps = []
        workflow.results = None
        workflow.final_summary = None
        workflow.error_message = None
        workflow.created_at = datetime.now(UTC)
        workflow.started_at = None
        workflow.completed_at = None

        response = state_manager.to_response(workflow)

        assert response.id == workflow.id
        assert response.goal == workflow.goal
        assert response.status == workflow.status

    def test_to_response_with_steps(self, state_manager):
        """Test converting workflow with steps to response."""
        workflow = MagicMock(spec=Workflow)
        workflow.id = uuid4()
        workflow.user_id = uuid4()
        workflow.goal = "Test goal"
        workflow.status = WorkflowStatus.AWAITING_APPROVAL.value
        workflow.plan = {
            "goal": "Test",
            "reasoning": "Test",
            "steps": [{"step_number": 1, "operation": "spatial_query", "description": "", "parameters": {}, "depends_on": []}],
            "estimated_steps": 1
        }
        workflow.current_step = 0
        workflow.results = None
        workflow.final_summary = None
        workflow.error_message = None
        workflow.created_at = datetime.now(UTC)
        workflow.started_at = None
        workflow.completed_at = None

        # Create mock step
        step = MagicMock(spec=WorkflowStep)
        step.id = uuid4()
        step.workflow_id = workflow.id
        step.step_number = 1
        step.operation_type = "spatial_query"
        step.description = "Test step"
        step.parameters = {}
        step.depends_on = []
        step.status = StepStatus.PENDING.value
        step.result = None
        step.result_count = None
        step.error_message = None
        step.started_at = None
        step.completed_at = None

        workflow.steps = [step]

        response = state_manager.to_response(workflow)

        assert response.total_steps == 1
        assert len(response.steps) == 1
        assert response.steps[0].step_number == 1


class TestToSummary:
    """Tests for summary conversion."""

    def test_to_summary(self, state_manager):
        """Test converting workflow to summary."""
        workflow = MagicMock(spec=Workflow)
        workflow.id = uuid4()
        workflow.goal = "Test goal"
        workflow.status = WorkflowStatus.EXECUTING.value
        workflow.current_step = 2
        workflow.steps = [MagicMock(), MagicMock(), MagicMock()]
        workflow.plan = {"estimated_steps": 3}
        workflow.created_at = datetime.now(UTC)
        workflow.completed_at = None

        summary = state_manager.to_summary(workflow)

        assert summary.id == workflow.id
        assert summary.goal == workflow.goal
        assert summary.total_steps == 3
        assert summary.current_step == 2

    def test_to_summary_no_steps(self, state_manager):
        """Test summary when no steps loaded."""
        workflow = MagicMock(spec=Workflow)
        workflow.id = uuid4()
        workflow.goal = "Test goal"
        workflow.status = WorkflowStatus.PLANNING.value
        workflow.current_step = 0
        workflow.steps = []
        workflow.plan = {"estimated_steps": 5}
        workflow.created_at = datetime.now(UTC)
        workflow.completed_at = None

        summary = state_manager.to_summary(workflow)

        assert summary.total_steps == 5  # Falls back to plan's estimated_steps
