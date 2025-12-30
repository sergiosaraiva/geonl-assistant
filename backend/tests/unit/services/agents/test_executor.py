"""Unit tests for WorkflowExecutor service."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from datetime import datetime

from app.services.agents.executor import WorkflowExecutor
from app.models.workflow import WorkflowStatus, StepStatus
from app.schemas.workflow import StepExecutionResult


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    db = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    return db


@pytest.fixture
def mock_state_manager():
    """Create a mock state manager."""
    manager = AsyncMock()
    return manager


@pytest.fixture
def mock_tool_registry():
    """Create a mock tool registry."""
    registry = MagicMock()
    return registry


@pytest.fixture
def mock_openai_client():
    """Create a mock OpenAI client."""
    client = MagicMock()
    client.chat = MagicMock()
    client.chat.completions = MagicMock()
    return client


@pytest.fixture
def executor(mock_state_manager, mock_tool_registry, mock_openai_client):
    """Create a WorkflowExecutor instance with mocks."""
    return WorkflowExecutor(
        state_manager=mock_state_manager,
        tool_registry=mock_tool_registry,
        client=mock_openai_client
    )


@pytest.fixture
def sample_workflow():
    """Create a sample workflow for testing."""
    workflow = MagicMock()
    workflow.id = uuid4()
    workflow.user_id = uuid4()
    workflow.goal = "Find parks near hospitals"
    workflow.status = WorkflowStatus.AWAITING_APPROVAL.value
    workflow.current_step = 0
    workflow.plan = {
        "reasoning": "Test plan",
        "steps": [
            {
                "step_number": 1,
                "operation": "spatial_query",
                "description": "Find all hospitals",
                "parameters": {"layer": "geo_hospitals"},
                "depends_on": []
            },
            {
                "step_number": 2,
                "operation": "spatial_query",
                "description": "Find parks within 1km of hospitals",
                "parameters": {
                    "layer": "geo_parks",
                    "spatial_filter": {
                        "type": "dwithin",
                        "reference_layer": "step_1_result",
                        "distance_meters": 1000
                    }
                },
                "depends_on": [1]
            }
        ]
    }

    # Create mock steps
    step1 = MagicMock()
    step1.id = uuid4()
    step1.step_number = 1
    step1.operation_type = "spatial_query"
    step1.parameters = {"layer": "geo_hospitals"}
    step1.depends_on = []
    step1.status = StepStatus.PENDING.value

    step2 = MagicMock()
    step2.id = uuid4()
    step2.step_number = 2
    step2.operation_type = "spatial_query"
    step2.parameters = {"layer": "geo_parks"}
    step2.depends_on = [1]
    step2.status = StepStatus.PENDING.value

    workflow.steps = [step1, step2]

    return workflow


class TestWorkflowExecutor:
    """Tests for WorkflowExecutor class."""

    @pytest.mark.asyncio
    async def test_execute_workflow_not_found(self, executor, mock_db, mock_state_manager):
        """Test execution with non-existent workflow."""
        mock_state_manager.get_workflow_for_user.return_value = None

        with pytest.raises(ValueError, match="not found"):
            await executor.execute_workflow(
                db=mock_db,
                workflow_id=uuid4(),
                user_id=uuid4()
            )

    @pytest.mark.asyncio
    async def test_execute_workflow_wrong_status(
        self, executor, mock_db, mock_state_manager, sample_workflow
    ):
        """Test execution of workflow with wrong status."""
        sample_workflow.status = WorkflowStatus.COMPLETED.value
        mock_state_manager.get_workflow_for_user.return_value = sample_workflow

        with pytest.raises(ValueError, match="cannot be executed"):
            await executor.execute_workflow(
                db=mock_db,
                workflow_id=sample_workflow.id,
                user_id=sample_workflow.user_id
            )


class TestRecommendationsGeneration:
    """Tests for recommendations generation."""

    @pytest.fixture
    def executor_instance(self, mock_state_manager, mock_tool_registry, mock_openai_client):
        return WorkflowExecutor(
            state_manager=mock_state_manager,
            tool_registry=mock_tool_registry,
            client=mock_openai_client
        )

    def test_generate_recommendations_no_results(self, executor_instance):
        """Test recommendations when no results found."""
        step_results = [
            StepExecutionResult(
                step_number=1,
                status=StepStatus.COMPLETED,
                result_count=0,
                execution_time_ms=100
            )
        ]

        recommendations = executor_instance._generate_recommendations(step_results, "completed")

        assert len(recommendations) > 0
        assert any("criteria" in r.lower() or "broaden" in r.lower() for r in recommendations)

    def test_generate_recommendations_failed(self, executor_instance):
        """Test recommendations for failed workflow."""
        step_results = [
            StepExecutionResult(
                step_number=1,
                status=StepStatus.FAILED,
                error_message="Connection timeout",
                execution_time_ms=30000
            )
        ]

        recommendations = executor_instance._generate_recommendations(step_results, "failed")

        assert len(recommendations) > 0
        assert any("error" in r.lower() or "adjust" in r.lower() for r in recommendations)

    def test_generate_recommendations_success(self, executor_instance):
        """Test recommendations for successful workflow."""
        step_results = [
            StepExecutionResult(
                step_number=1,
                status=StepStatus.COMPLETED,
                result_count=50,
                execution_time_ms=500
            )
        ]

        recommendations = executor_instance._generate_recommendations(step_results, "completed")

        # Should have suggestions for next steps
        assert isinstance(recommendations, list)
        assert len(recommendations) > 0

    def test_generate_recommendations_large_result(self, executor_instance):
        """Test recommendations when many results found."""
        step_results = [
            StepExecutionResult(
                step_number=1,
                status=StepStatus.COMPLETED,
                result_count=500,
                execution_time_ms=1000
            )
        ]

        recommendations = executor_instance._generate_recommendations(step_results, "completed")

        # Should suggest filtering
        assert any("filter" in r.lower() for r in recommendations)


class TestResolveStepReferences:
    """Tests for step reference resolution."""

    @pytest.fixture
    def executor_instance(self, mock_state_manager, mock_tool_registry, mock_openai_client):
        return WorkflowExecutor(
            state_manager=mock_state_manager,
            tool_registry=mock_tool_registry,
            client=mock_openai_client
        )

    def test_resolve_step_reference_string_format(self, executor_instance):
        """Test resolving step_N_result format."""
        accumulated_results = {
            1: {"geojson": {"type": "FeatureCollection", "features": []}, "count": 5}
        }

        parameters = {
            "input_layer": "step_1_result",
            "distance": 500
        }

        resolved = executor_instance._resolve_step_references(parameters, accumulated_results)

        assert resolved["input_layer"] == {"type": "FeatureCollection", "features": []}
        assert resolved["distance"] == 500

    def test_resolve_step_reference_dict_format(self, executor_instance):
        """Test resolving from_step format."""
        accumulated_results = {
            2: {"geojson": {"type": "FeatureCollection", "features": [{"id": 1}]}, "count": 1}
        }

        parameters = {
            "layer_a": {"from_step": 2},
            "buffer_distance": 1000
        }

        resolved = executor_instance._resolve_step_references(parameters, accumulated_results)

        assert resolved["layer_a"] == {"type": "FeatureCollection", "features": [{"id": 1}]}
        assert resolved["buffer_distance"] == 1000

    def test_resolve_step_reference_missing(self, executor_instance):
        """Test resolving reference to missing step."""
        accumulated_results = {}

        parameters = {
            "input_layer": "step_99_result"
        }

        resolved = executor_instance._resolve_step_references(parameters, accumulated_results)

        # Should keep original value when step not found
        assert resolved["input_layer"] == "step_99_result"

    def test_resolve_preserves_regular_params(self, executor_instance):
        """Test that non-reference params are preserved."""
        accumulated_results = {}

        parameters = {
            "layer": "geo_parks",
            "filters": [{"column": "name", "value": "Central"}],
            "limit": 100
        }

        resolved = executor_instance._resolve_step_references(parameters, accumulated_results)

        assert resolved == parameters
