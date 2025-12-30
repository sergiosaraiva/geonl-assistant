"""Unit tests for WorkflowPlanner service."""

import pytest
from unittest.mock import AsyncMock, MagicMock
import json

from app.services.agents.planner import WorkflowPlanner
from app.schemas.workflow import WorkflowPlan, PlannedStep, OperationType
from app.services.llm.prompts import LayerInfo


@pytest.fixture
def mock_openai_client():
    """Create a mock OpenAI client."""
    client = MagicMock()
    client.chat = MagicMock()
    client.chat.completions = MagicMock()
    return client


@pytest.fixture
def planner(mock_openai_client):
    """Create a WorkflowPlanner instance with mocked client."""
    return WorkflowPlanner(client=mock_openai_client)


@pytest.fixture
def sample_plan_response():
    """Sample LLM response for a workflow plan."""
    return {
        "goal": "Find the best location for a coffee shop in downtown Seattle",
        "reasoning": "To find the best location for a coffee shop, we need to analyze competitor density and accessibility.",
        "steps": [
            {
                "step_number": 1,
                "operation": "spatial_query",
                "description": "Find all existing coffee shops in downtown Seattle",
                "parameters": {
                    "layer": "geo_restaurants",
                    "filters": [{"column": "cuisine", "operator": "ILIKE", "value": "%coffee%"}]
                },
                "depends_on": []
            },
            {
                "step_number": 2,
                "operation": "buffer",
                "description": "Create 500m buffer zones around existing coffee shops",
                "parameters": {
                    "input_layer": "step_1_result",
                    "distance_meters": 500
                },
                "depends_on": [1]
            },
            {
                "step_number": 3,
                "operation": "score",
                "description": "Score areas based on accessibility",
                "parameters": {
                    "input_layer": "step_2_result",
                    "scoring_factors": [{"layer": "geo_transit_stops", "weight": 1.0}]
                },
                "depends_on": [2]
            }
        ],
        "estimated_steps": 3
    }


@pytest.fixture
def sample_user_layers():
    """Sample user layers for testing."""
    return [
        LayerInfo(
            table_name="geo_user_abc12345_stores",
            display_name="My Stores",
            geometry_type="POINT",
            columns=["id", "name", "address", "geom"]
        )
    ]


class TestWorkflowPlanner:
    """Tests for WorkflowPlanner class."""

    @pytest.mark.asyncio
    async def test_create_plan_success(self, planner, mock_openai_client, sample_plan_response):
        """Test successful plan creation."""
        # Setup mock response
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(sample_plan_response)
        mock_openai_client.chat.completions.create = AsyncMock(return_value=mock_response)

        # Execute
        goal = "Find the best location for a coffee shop in downtown Seattle"
        plan = await planner.create_plan(goal)

        # Verify
        assert isinstance(plan, WorkflowPlan)
        assert plan.reasoning == sample_plan_response["reasoning"]
        assert len(plan.steps) == 3
        assert plan.steps[0].operation == OperationType.SPATIAL_QUERY
        assert plan.steps[1].operation == OperationType.BUFFER
        assert plan.steps[2].operation == OperationType.SCORE

    @pytest.mark.asyncio
    async def test_create_plan_validates_dependencies(self, planner, mock_openai_client):
        """Test that steps with invalid dependencies are rejected."""
        invalid_plan = {
            "goal": "Test",
            "reasoning": "Test plan with invalid dependencies",
            "steps": [
                {
                    "step_number": 1,
                    "operation": "spatial_query",
                    "description": "Step 1",
                    "parameters": {"layer": "geo_parks"},
                    "depends_on": [2]  # Invalid: depends on future step
                },
                {
                    "step_number": 2,
                    "operation": "buffer",
                    "description": "Step 2",
                    "parameters": {"input_layer": "step_1_result", "distance_meters": 100},
                    "depends_on": [1]
                }
            ],
            "estimated_steps": 2
        }

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(invalid_plan)
        mock_openai_client.chat.completions.create = AsyncMock(return_value=mock_response)

        with pytest.raises(ValueError, match="Invalid dependency"):
            await planner.create_plan("Some goal")

    @pytest.mark.asyncio
    async def test_create_plan_empty_goal_rejected(self, planner):
        """Test that empty goals are rejected."""
        with pytest.raises(ValueError, match="Goal cannot be empty"):
            await planner.create_plan("")

        with pytest.raises(ValueError, match="Goal cannot be empty"):
            await planner.create_plan("   ")

    @pytest.mark.asyncio
    async def test_create_plan_invalid_operation_rejected(self, planner, mock_openai_client):
        """Test that steps with invalid operations are rejected."""
        invalid_plan = {
            "goal": "Test",
            "reasoning": "Test plan",
            "steps": [
                {
                    "step_number": 1,
                    "operation": "delete_table",  # Invalid operation
                    "description": "Invalid step",
                    "parameters": {},
                    "depends_on": []
                }
            ],
            "estimated_steps": 1
        }

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(invalid_plan)
        mock_openai_client.chat.completions.create = AsyncMock(return_value=mock_response)

        with pytest.raises(ValueError, match="Invalid operation"):
            await planner.create_plan("Some goal")

    @pytest.mark.asyncio
    async def test_create_plan_invalid_json_response(self, planner, mock_openai_client):
        """Test handling of invalid JSON response."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "not valid json"
        mock_openai_client.chat.completions.create = AsyncMock(return_value=mock_response)

        with pytest.raises(ValueError):
            await planner.create_plan("Some goal")

    @pytest.mark.asyncio
    async def test_create_plan_empty_steps_rejected(self, planner, mock_openai_client):
        """Test that plans with no steps are rejected."""
        empty_plan = {
            "goal": "Test",
            "reasoning": "Test plan",
            "steps": [],
            "estimated_steps": 0
        }

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(empty_plan)
        mock_openai_client.chat.completions.create = AsyncMock(return_value=mock_response)

        with pytest.raises(ValueError, match="no steps"):
            await planner.create_plan("Some goal")


class TestOperationValidation:
    """Tests for operation validation."""

    @pytest.fixture
    def planner_instance(self, mock_openai_client):
        return WorkflowPlanner(client=mock_openai_client)

    def test_valid_operations(self, planner_instance):
        """Test that all valid operations are recognized."""
        valid_ops = [
            "spatial_query", "buffer", "intersection",
            "union", "difference", "aggregate", "score", "filter"
        ]
        for op in valid_ops:
            assert planner_instance._is_valid_operation(op)
            assert planner_instance._is_valid_operation(op.upper())

    def test_invalid_operations(self, planner_instance):
        """Test that invalid operations are rejected."""
        invalid_ops = ["delete", "drop", "truncate", "update", "insert", "execute", "unknown"]
        for op in invalid_ops:
            assert not planner_instance._is_valid_operation(op)


class TestDependencyValidation:
    """Tests for dependency validation."""

    @pytest.fixture
    def planner_instance(self, mock_openai_client):
        return WorkflowPlanner(client=mock_openai_client)

    def test_valid_dependencies(self, planner_instance):
        """Test valid dependency chain."""
        steps = [
            PlannedStep(step_number=1, operation=OperationType.SPATIAL_QUERY, description="",
                       parameters={}, depends_on=[]),
            PlannedStep(step_number=2, operation=OperationType.BUFFER, description="",
                       parameters={}, depends_on=[1]),
            PlannedStep(step_number=3, operation=OperationType.INTERSECTION, description="",
                       parameters={}, depends_on=[1, 2]),
        ]
        assert planner_instance._validate_dependencies(steps)

    def test_invalid_forward_reference(self, planner_instance):
        """Test that forward references are rejected."""
        steps = [
            PlannedStep(step_number=1, operation=OperationType.SPATIAL_QUERY, description="",
                       parameters={}, depends_on=[2]),  # Invalid: references future step
            PlannedStep(step_number=2, operation=OperationType.BUFFER, description="",
                       parameters={}, depends_on=[]),
        ]
        assert not planner_instance._validate_dependencies(steps)

    def test_invalid_nonexistent_dependency(self, planner_instance):
        """Test that nonexistent dependencies are rejected."""
        steps = [
            PlannedStep(step_number=1, operation=OperationType.SPATIAL_QUERY, description="",
                       parameters={}, depends_on=[]),
            PlannedStep(step_number=2, operation=OperationType.BUFFER, description="",
                       parameters={}, depends_on=[99]),  # Invalid: step 99 doesn't exist
        ]
        assert not planner_instance._validate_dependencies(steps)

    def test_self_reference_invalid(self, planner_instance):
        """Test that self-references are rejected."""
        steps = [
            PlannedStep(step_number=1, operation=OperationType.SPATIAL_QUERY, description="",
                       parameters={}, depends_on=[1]),  # Invalid: self-reference
        ]
        assert not planner_instance._validate_dependencies(steps)

    def test_empty_dependencies_valid(self, planner_instance):
        """Test that steps with no dependencies are valid."""
        steps = [
            PlannedStep(step_number=1, operation=OperationType.SPATIAL_QUERY, description="",
                       parameters={}, depends_on=[]),
            PlannedStep(step_number=2, operation=OperationType.SPATIAL_QUERY, description="",
                       parameters={}, depends_on=[]),
        ]
        assert planner_instance._validate_dependencies(steps)
