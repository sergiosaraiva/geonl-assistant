"""
Workflow Planner - LLM-based task planning for multi-step spatial analysis.

The planner takes a natural language goal and generates a step-by-step plan
using available GIS operations.
"""
import json
import logging
import time
from functools import lru_cache
from typing import Any
from uuid import UUID

from openai import AsyncOpenAI

from app.core.config import settings
from app.core.metrics import record_llm_usage
from app.schemas.workflow import OperationType, PlannedStep, WorkflowPlan
from app.services.llm.prompt_guard import ThreatLevel, get_prompt_guard
from app.services.llm.prompts import LayerInfo

logger = logging.getLogger(__name__)


# =============================================================================
# Prompt Templates
# =============================================================================

PLANNING_SYSTEM_PROMPT = """You are a GIS analysis planner. Your job is to break down complex spatial analysis goals into executable steps.

## Available Operations

1. **spatial_query**: Query a layer with filters and spatial predicates
   - Parameters: layer, columns, filters, spatial_relation, limit
   - Example: Find restaurants within 500m of parks

2. **buffer**: Create buffer zones around features
   - Parameters: source_layer_or_step, distance_meters
   - Example: Create 1km buffer around hospitals

3. **intersection**: Find overlapping areas between two layers
   - Parameters: layer_a, layer_b (can reference previous step results)
   - Example: Find parks that intersect with flood zones

4. **union**: Combine multiple layers into one
   - Parameters: layers (list of layer names or step references)
   - Example: Combine all district boundaries

5. **difference**: Subtract one layer from another
   - Parameters: layer_a, layer_b
   - Example: Find areas in district A but not in flood zones

6. **aggregate**: Calculate statistics on a layer
   - Parameters: layer_or_step, group_by, aggregations (count, sum, avg, min, max)
   - Example: Count restaurants by cuisine type

7. **score**: Assign scores based on multiple criteria
   - Parameters: layer_or_step, criteria (list of scoring rules)
   - Example: Score locations based on foot traffic and competition

8. **filter**: Filter results from a previous step
   - Parameters: source_step, filters
   - Example: Filter to only show top 10 scored locations

## Available Layers
{available_layers}

## User's Custom Layers
{user_layers}

## Planning Guidelines

1. Break complex goals into 3-7 manageable steps
2. Each step should have a clear, measurable output
3. Use `depends_on` to reference previous step outputs (e.g., "step_1_result")
4. For location analysis, consider: competition, demographics, accessibility
5. Always include a final scoring or ranking step for "best location" queries
6. Be specific in descriptions - users will see these

## Output Format

Return a JSON object with:
- goal: The original goal (rephrased if needed for clarity)
- reasoning: Brief explanation of your approach (1-2 sentences)
- steps: Array of step objects, each with:
  - step_number: Sequential number starting from 1
  - operation: One of the operation types above
  - description: Human-readable description of what this step does
  - parameters: Operation-specific parameters
  - depends_on: Array of step numbers this step depends on (empty for first steps)
- estimated_steps: Total number of steps

Important: Return ONLY valid JSON, no markdown or explanations outside the JSON."""


USER_PROMPT_TEMPLATE = """
User Goal: {goal}

Create a step-by-step plan to achieve this goal using the available GIS operations and layers.
Return ONLY a JSON object with the plan.
"""


# =============================================================================
# Default Layers Info
# =============================================================================

DEFAULT_LAYERS = [
    LayerInfo(
        table_name="geo_parks",
        display_name="Parks",
        description="Public parks and green spaces",
        geometry_type="MultiPolygon",
        columns=["id", "name", "area_acres", "district"],
    ),
    LayerInfo(
        table_name="geo_restaurants",
        display_name="Restaurants",
        description="Restaurants and food establishments",
        geometry_type="Point",
        columns=["id", "name", "cuisine", "rating", "price_level"],
    ),
    LayerInfo(
        table_name="geo_hospitals",
        display_name="Hospitals",
        description="Hospitals and medical facilities",
        geometry_type="Point",
        columns=["id", "name", "beds", "emergency_services", "type"],
    ),
    LayerInfo(
        table_name="geo_districts",
        display_name="Districts",
        description="Administrative districts/neighborhoods",
        geometry_type="MultiPolygon",
        columns=["id", "name", "population", "area_sq_km"],
    ),
    LayerInfo(
        table_name="geo_flood_zones",
        display_name="Flood Zones",
        description="FEMA flood risk zones",
        geometry_type="MultiPolygon",
        columns=["id", "zone_type", "risk_level"],
    ),
]


# =============================================================================
# Planner Service
# =============================================================================

class WorkflowPlanner:
    """
    Plans multi-step GIS workflows using LLM.

    Takes a natural language goal and generates a structured plan
    with executable steps.
    """

    # Valid operations for planning
    VALID_OPERATIONS = frozenset([
        "spatial_query", "buffer", "intersection",
        "union", "difference", "aggregate", "score", "filter"
    ])

    def __init__(self, client: AsyncOpenAI | None = None):
        self.client = client or AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model

    def _is_valid_operation(self, operation: str) -> bool:
        """Check if an operation type is valid."""
        return operation.lower() in self.VALID_OPERATIONS

    def _validate_dependencies(self, steps: list[PlannedStep]) -> bool:
        """
        Validate that step dependencies are valid.

        Returns True if all dependencies are valid, False otherwise.
        A dependency is valid if:
        - It references a step that exists
        - It references a step that comes before the current step
        """
        step_numbers = {step.step_number for step in steps}

        for step in steps:
            for dep in step.depends_on:
                # Dependency must exist
                if dep not in step_numbers:
                    return False
                # Dependency must come before this step
                if dep >= step.step_number:
                    return False

        return True

    async def create_plan(
        self,
        goal: str,
        user_layers: list[LayerInfo] | None = None,
    ) -> WorkflowPlan:
        """
        Generate a workflow plan from a natural language goal.

        Args:
            goal: The analysis goal in natural language
            user_layers: Optional list of user-uploaded layers

        Returns:
            WorkflowPlan with structured steps

        Raises:
            ValueError: If the goal cannot be planned or contains security threats
        """
        # Validate input
        if not goal or not goal.strip():
            raise ValueError("Goal cannot be empty")

        # Sanitize input against prompt injection
        prompt_guard = get_prompt_guard()
        sanitization_result = prompt_guard.validate_workflow_goal(goal)

        if sanitization_result.threat_level == ThreatLevel.HIGH:
            logger.warning(
                f"Blocked high-threat workflow goal: threats={sanitization_result.threats_detected}"
            )
            raise ValueError(
                "Your request could not be processed due to security concerns. "
                "Please rephrase your goal using standard GIS terminology."
            )

        if sanitization_result.threat_level == ThreatLevel.BLOCKED:
            raise ValueError("Request blocked for security reasons.")

        # Use sanitized goal
        sanitized_goal = sanitization_result.sanitized_text

        start_time = time.time()
        success = False
        response = None
        try:
            # Format available layers for prompt
            default_layers_str = self._format_layers(DEFAULT_LAYERS)
            user_layers_str = self._format_layers(user_layers) if user_layers else "None"

            system_prompt = PLANNING_SYSTEM_PROMPT.format(
                available_layers=default_layers_str,
                user_layers=user_layers_str,
            )

            user_prompt = USER_PROMPT_TEMPLATE.format(goal=sanitized_goal)

            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.2,  # Low temperature for consistent planning
                max_tokens=2000,
            )

            content = response.choices[0].message.content
            if not content:
                raise ValueError("Empty response from LLM")

            plan_data = json.loads(content)

            # Validate and convert to WorkflowPlan
            success = True
            return self._parse_plan(plan_data, goal)

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM plan response: {e}")
            raise ValueError(f"Invalid plan response: {e}") from e
        except Exception as e:
            logger.error(f"Planning failed: {e}")
            raise ValueError(f"Failed to create plan: {e}") from e
        finally:
            # Record LLM usage metrics
            duration = time.time() - start_time
            if response and response.usage:
                try:
                    prompt_tokens = int(response.usage.prompt_tokens or 0)
                    completion_tokens = int(response.usage.completion_tokens or 0)
                    record_llm_usage(
                        model=self.model,
                        operation="workflow_planning",
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        duration_seconds=duration,
                        success=success,
                    )
                except (TypeError, ValueError):
                    pass

    def _format_layers(self, layers: list[LayerInfo]) -> str:
        """Format layer info for the prompt."""
        if not layers:
            return "None"

        lines = []
        for layer in layers:
            cols = ", ".join(layer.columns[:5])  # Limit columns shown
            if len(layer.columns) > 5:
                cols += f"... (+{len(layer.columns) - 5} more)"
            lines.append(
                f"- {layer.table_name} ({layer.display_name}): "
                f"{layer.description}. Columns: {cols}"
            )
        return "\n".join(lines)

    def _parse_plan(self, plan_data: dict, original_goal: str) -> WorkflowPlan:
        """Parse and validate the plan data from LLM."""
        # Extract fields with defaults
        goal = plan_data.get("goal", original_goal)
        reasoning = plan_data.get("reasoning", "Plan generated by AI")
        steps_data = plan_data.get("steps", [])
        estimated_steps = plan_data.get("estimated_steps", len(steps_data))

        if not steps_data:
            raise ValueError("Plan contains no steps")

        # Parse each step
        steps = []
        for step_data in steps_data:
            # Validate operation type
            operation_str = step_data.get("operation", "").lower()

            # Strict validation - reject invalid operations
            if not self._is_valid_operation(operation_str):
                raise ValueError(f"Invalid operation: {operation_str}")

            try:
                operation = OperationType(operation_str)
            except ValueError:
                raise ValueError(f"Invalid operation: {operation_str}")

            step = PlannedStep(
                step_number=step_data.get("step_number", len(steps) + 1),
                operation=operation,
                description=step_data.get("description", f"Step {len(steps) + 1}"),
                parameters=step_data.get("parameters", {}),
                depends_on=step_data.get("depends_on", []),
            )
            steps.append(step)

        if not steps:
            raise ValueError("No valid steps in plan")

        # Validate dependencies
        if not self._validate_dependencies(steps):
            raise ValueError("Invalid dependency: step depends on a future or non-existent step")

        return WorkflowPlan(
            goal=goal,
            steps=steps,
            estimated_steps=estimated_steps,
            reasoning=reasoning,
        )

    async def refine_plan(
        self,
        original_plan: WorkflowPlan,
        feedback: str,
    ) -> WorkflowPlan:
        """
        Refine an existing plan based on user feedback.

        Args:
            original_plan: The plan to refine
            feedback: User feedback on what to change

        Returns:
            Refined WorkflowPlan
        """
        refinement_prompt = f"""
Original Goal: {original_plan.goal}

Current Plan:
{json.dumps([s.model_dump() for s in original_plan.steps], indent=2)}

User Feedback: {feedback}

Please provide an updated plan that addresses the feedback.
Return ONLY a JSON object with the updated plan in the same format.
"""

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": PLANNING_SYSTEM_PROMPT.format(
                    available_layers=self._format_layers(DEFAULT_LAYERS),
                    user_layers="None",
                )},
                {"role": "user", "content": refinement_prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
            max_tokens=2000,
        )

        content = response.choices[0].message.content
        if not content:
            raise ValueError("Empty response from LLM")

        plan_data = json.loads(content)
        return self._parse_plan(plan_data, original_plan.goal)


@lru_cache(maxsize=1)
def get_workflow_planner() -> WorkflowPlanner:
    """Get or create the workflow planner singleton."""
    return WorkflowPlanner()
