"""
Workflow Executor - Executes workflow steps sequentially.

Coordinates the execution of planned steps, managing dependencies,
collecting results, and handling errors.
"""
import json
import logging
import time
from functools import lru_cache
from typing import Any
from uuid import UUID

from openai import AsyncOpenAI
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.metrics import (
    active_workflows,
    step_errors_total,
    step_execution_duration_seconds,
    step_results_count,
    workflow_created_total,
    workflow_errors_total,
    workflow_execution_duration_seconds,
    workflow_steps_per_workflow,
    workflow_steps_total,
)
from app.models.workflow import StepStatus, Workflow, WorkflowStatus
from app.schemas.workflow import (
    OperationType,
    StepExecutionResult,
    WorkflowFinalResult,
    WorkflowPlan,
    WorkflowProgressResponse,
)
from app.services.agents.state_manager import WorkflowStateManager, get_state_manager
from app.services.agents.tools import ToolRegistry, get_tool_registry
from app.services.websocket_manager import get_websocket_manager

logger = logging.getLogger(__name__)


SUMMARY_PROMPT = """You are a GIS analyst summarizing the results of a multi-step spatial analysis.

Goal: {goal}

Steps Completed:
{steps_summary}

Final Results:
- Total features found: {total_features}
- Key statistics: {statistics}

Please provide:
1. A concise summary (2-3 sentences) of what was found
2. Top 3-5 recommendations based on the analysis
3. Any caveats or limitations to note

Format your response as JSON with keys: "summary", "recommendations" (array), "caveats" (array)
"""


class WorkflowExecutor:
    """
    Executes workflow steps sequentially.

    Manages the execution lifecycle, coordinates tool calls,
    and aggregates results.
    """

    def __init__(
        self,
        state_manager: WorkflowStateManager | None = None,
        tool_registry: ToolRegistry | None = None,
        client: AsyncOpenAI | None = None,
    ):
        self.state_manager = state_manager or get_state_manager()
        self.tool_registry = tool_registry or get_tool_registry()
        self.client = client or AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model

    def _generate_recommendations(
        self,
        step_results: list[StepExecutionResult],
        status: str,
    ) -> list[str]:
        """
        Generate recommendations based on workflow results.

        Args:
            step_results: Results from each step
            status: Final workflow status

        Returns:
            List of recommendation strings
        """
        recommendations = []

        # Check for failures
        if status == "failed":
            recommendations.append(
                "Review the error messages and try adjusting your query parameters."
            )
            recommendations.append(
                "Consider breaking down your request into simpler steps."
            )
            return recommendations

        # Check for empty results
        no_results = all(
            (r.result_count or 0) == 0
            for r in step_results
            if r.status == StepStatus.COMPLETED
        )
        if no_results:
            recommendations.append(
                "Try broadening your search criteria or expanding the geographic area."
            )
            recommendations.append(
                "Consider adjusting filter conditions to be less restrictive."
            )
            return recommendations

        # Success case - suggest next steps
        total_features = sum(
            r.result_count or 0
            for r in step_results
            if r.status == StepStatus.COMPLETED
        )

        if total_features > 100:
            recommendations.append(
                "Consider filtering results further to focus on the most relevant features."
            )
        if total_features > 0:
            recommendations.append(
                "Export the results for further analysis in your preferred GIS tool."
            )
            recommendations.append(
                "View the results on the map to explore the spatial patterns."
            )

        return recommendations

    async def execute_workflow(
        self,
        db: AsyncSession,
        workflow_id: UUID,
        user_id: UUID,
        continue_on_error: bool = False,
    ) -> WorkflowFinalResult:
        """
        Execute all steps in a workflow.

        Args:
            db: Database session
            workflow_id: Workflow to execute
            user_id: User ID for layer access
            continue_on_error: Whether to continue if a step fails

        Returns:
            WorkflowFinalResult with all results

        Raises:
            ValueError: If workflow not found or not ready
        """
        start_time = time.time()

        # Get workflow
        workflow = await self.state_manager.get_workflow_for_user(
            db, workflow_id, user_id
        )
        if not workflow:
            raise ValueError(f"Workflow {workflow_id} not found")

        if workflow.status not in (
            WorkflowStatus.AWAITING_APPROVAL.value,
            WorkflowStatus.EXECUTING.value,
        ):
            raise ValueError(
                f"Workflow is in '{workflow.status}' status and cannot be executed"
            )

        # Update status to executing
        await self.state_manager.update_workflow_status(
            db, workflow_id, WorkflowStatus.EXECUTING
        )

        # Track metrics
        active_workflows.inc()
        workflow_steps_per_workflow.observe(len(workflow.steps))

        # Execute each step
        step_results: list[StepExecutionResult] = []
        accumulated_results: dict[int, dict] = {}  # step_number -> result
        successful_steps = 0
        final_geojson = None

        try:
            for step in sorted(workflow.steps, key=lambda s: s.step_number):
                # Check dependencies
                if step.depends_on:
                    missing_deps = [
                        dep for dep in step.depends_on
                        if dep not in accumulated_results
                    ]
                    if missing_deps:
                        logger.warning(
                            f"Step {step.step_number} missing dependencies: {missing_deps}"
                        )
                        if not continue_on_error:
                            raise ValueError(
                                f"Step {step.step_number} depends on incomplete steps: {missing_deps}"
                            )
                        continue

                # Update current step
                await self.state_manager.update_current_step(
                    db, workflow_id, step.step_number
                )

                # Execute step
                result = await self._execute_step(
                    db=db,
                    workflow=workflow,
                    step_number=step.step_number,
                    operation_type=step.operation_type,
                    parameters=step.parameters or {},
                    accumulated_results=accumulated_results,
                    user_id=user_id,
                )

                step_results.append(result)

                if result.status == StepStatus.COMPLETED:
                    successful_steps += 1
                    accumulated_results[step.step_number] = {
                        "geojson": result.geojson,
                        "count": result.result_count,
                        "summary": result.summary,
                    }
                    # Keep track of latest geojson for final result
                    if result.geojson:
                        final_geojson = result.geojson
                elif not continue_on_error:
                    # Stop on error if not continuing
                    raise ValueError(
                        f"Step {step.step_number} failed: {result.error_message}"
                    )

            # Generate final summary
            final_summary = await self._generate_summary(
                workflow=workflow,
                step_results=step_results,
                accumulated_results=accumulated_results,
            )

            # Save results
            await self.state_manager.save_workflow_results(
                db=db,
                workflow_id=workflow_id,
                results={"step_results": [r.model_dump() for r in step_results]},
                final_summary=final_summary.get("summary", ""),
            )

            # Update status to completed
            await self.state_manager.update_workflow_status(
                db, workflow_id, WorkflowStatus.COMPLETED
            )

            execution_time = int((time.time() - start_time) * 1000)
            execution_time_seconds = time.time() - start_time

            # Record metrics for completed workflow
            active_workflows.dec()
            workflow_execution_duration_seconds.labels(status="completed").observe(
                execution_time_seconds
            )
            workflow_created_total.labels(status="completed").inc()

            # Broadcast workflow completion via WebSocket
            ws_manager = get_websocket_manager()
            await ws_manager.broadcast_workflow_complete(
                workflow_id=workflow_id,
                status="completed",
                summary=final_summary.get("summary", "Analysis complete."),
            )

            return WorkflowFinalResult(
                workflow_id=workflow_id,
                goal=workflow.goal,
                status=WorkflowStatus.COMPLETED,
                total_steps=len(workflow.steps),
                successful_steps=successful_steps,
                final_summary=final_summary.get("summary", "Analysis complete."),
                recommendations=final_summary.get("recommendations", []),
                geojson=final_geojson,
                step_results=step_results,
                execution_time_ms=execution_time,
            )

        except Exception as e:
            logger.exception(f"Workflow execution failed: {e}")

            # Update status to failed
            await self.state_manager.update_workflow_status(
                db, workflow_id, WorkflowStatus.FAILED, error_message=str(e)
            )

            execution_time = int((time.time() - start_time) * 1000)
            execution_time_seconds = time.time() - start_time

            # Record metrics for failed workflow
            active_workflows.dec()
            workflow_execution_duration_seconds.labels(status="failed").observe(
                execution_time_seconds
            )
            workflow_created_total.labels(status="failed").inc()

            # Categorize error type
            error_type = "execution_error"
            if "timeout" in str(e).lower():
                error_type = "timeout_error"
            elif "validation" in str(e).lower():
                error_type = "validation_error"
            elif "dependency" in str(e).lower() or "depends on" in str(e).lower():
                error_type = "dependency_error"

            workflow_errors_total.labels(error_type=error_type).inc()

            # Broadcast workflow failure via WebSocket
            ws_manager = get_websocket_manager()
            await ws_manager.broadcast_workflow_complete(
                workflow_id=workflow_id,
                status="failed",
                error=str(e),
            )

            return WorkflowFinalResult(
                workflow_id=workflow_id,
                goal=workflow.goal,
                status=WorkflowStatus.FAILED,
                total_steps=len(workflow.steps),
                successful_steps=successful_steps,
                final_summary=f"Workflow failed: {e}",
                recommendations=[],
                geojson=final_geojson,
                step_results=step_results,
                execution_time_ms=execution_time,
            )

    async def _execute_step(
        self,
        db: AsyncSession,
        workflow: Workflow,
        step_number: int,
        operation_type: str,
        parameters: dict,
        accumulated_results: dict[int, dict],
        user_id: UUID,
    ) -> StepExecutionResult:
        """Execute a single workflow step."""
        step_start = time.time()

        # Get step record
        step = await self.state_manager.get_step(db, workflow.id, step_number)
        if not step:
            return StepExecutionResult(
                step_number=step_number,
                status=StepStatus.FAILED,
                error_message=f"Step {step_number} not found",
            )

        # Update step status to in_progress
        await self.state_manager.update_step_status(
            db, step.id, StepStatus.IN_PROGRESS
        )

        try:
            # Get the appropriate tool
            tool = self.tool_registry.get_tool(operation_type)
            if not tool:
                raise ValueError(f"Unknown operation type: {operation_type}")

            # Resolve step references in parameters
            resolved_params = self._resolve_step_references(
                parameters, accumulated_results
            )

            # Execute the tool
            result = await tool.execute(
                db=db,
                user_id=user_id,
                parameters=resolved_params,
            )

            # Update step with results
            await self.state_manager.update_step_status(
                db=db,
                step_id=step.id,
                status=StepStatus.COMPLETED,
                result=result.get("geojson"),
                result_count=result.get("count", 0),
            )

            execution_time = int((time.time() - step_start) * 1000)
            execution_time_seconds = time.time() - step_start

            # Record step metrics
            workflow_steps_total.labels(
                operation=operation_type, status="completed"
            ).inc()
            step_execution_duration_seconds.labels(
                operation_type=operation_type, status="completed"
            ).observe(execution_time_seconds)

            # Record result count if available
            if result.get("count") is not None:
                step_results_count.labels(operation_type=operation_type).observe(
                    result.get("count")
                )

            # Broadcast step completion via WebSocket
            ws_manager = get_websocket_manager()
            await ws_manager.broadcast_step_complete(
                workflow_id=workflow.id,
                step_number=step_number,
                step_description=step.description or f"Step {step_number}",
                result_count=result.get("count"),
            )

            return StepExecutionResult(
                step_number=step_number,
                status=StepStatus.COMPLETED,
                result_count=result.get("count"),
                geojson=result.get("geojson"),
                summary=result.get("summary"),
                execution_time_ms=execution_time,
            )

        except Exception as e:
            logger.error(f"Step {step_number} failed: {e}")

            # Update step with error
            await self.state_manager.update_step_status(
                db=db,
                step_id=step.id,
                status=StepStatus.FAILED,
                error_message=str(e),
            )

            execution_time = int((time.time() - step_start) * 1000)
            execution_time_seconds = time.time() - step_start

            # Record step failure metrics
            workflow_steps_total.labels(
                operation=operation_type, status="failed"
            ).inc()
            step_execution_duration_seconds.labels(
                operation_type=operation_type, status="failed"
            ).observe(execution_time_seconds)

            # Categorize error type for step errors
            error_type = "execution_error"
            if "not found" in str(e).lower():
                error_type = "not_found_error"
            elif "validation" in str(e).lower():
                error_type = "validation_error"
            elif "permission" in str(e).lower() or "access" in str(e).lower():
                error_type = "permission_error"

            step_errors_total.labels(
                operation_type=operation_type, error_type=error_type
            ).inc()

            # Broadcast step failure via WebSocket
            ws_manager = get_websocket_manager()
            await ws_manager.broadcast_step_complete(
                workflow_id=workflow.id,
                step_number=step_number,
                step_description=step.description or f"Step {step_number}",
                error=str(e),
            )

            return StepExecutionResult(
                step_number=step_number,
                status=StepStatus.FAILED,
                error_message=str(e),
                execution_time_ms=execution_time,
            )

    def _resolve_step_references(
        self,
        parameters: dict,
        accumulated_results: dict[int, dict],
    ) -> dict:
        """
        Resolve references to previous step results in parameters.

        Handles patterns like:
        - "step_1_result" -> geojson from step 1
        - {"from_step": 1} -> geojson from step 1
        """
        resolved = {}

        for key, value in parameters.items():
            if isinstance(value, str) and value.startswith("step_") and value.endswith("_result"):
                # Parse step number from "step_N_result"
                try:
                    step_num = int(value.split("_")[1])
                    if step_num in accumulated_results:
                        resolved[key] = accumulated_results[step_num].get("geojson")
                    else:
                        resolved[key] = value
                except (IndexError, ValueError):
                    resolved[key] = value
            elif isinstance(value, dict) and "from_step" in value:
                step_num = value["from_step"]
                if step_num in accumulated_results:
                    resolved[key] = accumulated_results[step_num].get("geojson")
                else:
                    resolved[key] = value
            else:
                resolved[key] = value

        return resolved

    async def _generate_summary(
        self,
        workflow: Workflow,
        step_results: list[StepExecutionResult],
        accumulated_results: dict[int, dict],
    ) -> dict:
        """Generate a final summary using LLM."""
        try:
            # Build steps summary
            steps_lines = []
            for result in step_results:
                status_emoji = "✓" if result.status == StepStatus.COMPLETED else "✗"
                count_str = f"{result.result_count} features" if result.result_count else "no features"
                steps_lines.append(
                    f"{status_emoji} Step {result.step_number}: {count_str}"
                )

            # Calculate statistics
            total_features = sum(
                r.get("count", 0) for r in accumulated_results.values()
            )

            # Get statistics from last step
            last_step_num = max(accumulated_results.keys()) if accumulated_results else 0
            statistics = "N/A"
            if last_step_num and accumulated_results.get(last_step_num):
                last_result = accumulated_results[last_step_num]
                statistics = f"{last_result.get('count', 0)} final results"

            prompt = SUMMARY_PROMPT.format(
                goal=workflow.goal,
                steps_summary="\n".join(steps_lines),
                total_features=total_features,
                statistics=statistics,
            )

            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                temperature=0.3,
                max_tokens=500,
            )

            content = response.choices[0].message.content
            if content:
                return json.loads(content)

        except Exception as e:
            logger.warning(f"Failed to generate summary: {e}")

        # Fallback summary
        return {
            "summary": f"Completed {len([r for r in step_results if r.status == StepStatus.COMPLETED])} of {len(step_results)} steps.",
            "recommendations": [],
            "caveats": ["Summary generation encountered an error."],
        }

    async def get_progress(
        self,
        db: AsyncSession,
        workflow_id: UUID,
        user_id: UUID,
    ) -> WorkflowProgressResponse:
        """Get current progress of a workflow."""
        workflow = await self.state_manager.get_workflow_for_user(
            db, workflow_id, user_id
        )
        if not workflow:
            raise ValueError(f"Workflow {workflow_id} not found")

        # Find current step description
        current_description = None
        latest_result = None

        for step in workflow.steps:
            if step.step_number == workflow.current_step:
                current_description = step.description

            if step.status == StepStatus.COMPLETED.value and step.result:
                latest_result = StepExecutionResult(
                    step_number=step.step_number,
                    status=StepStatus.COMPLETED,
                    result_count=step.result_count,
                    geojson=step.result,
                )

        is_complete = workflow.status in (
            WorkflowStatus.COMPLETED.value,
            WorkflowStatus.FAILED.value,
            WorkflowStatus.CANCELLED.value,
        )

        return WorkflowProgressResponse(
            workflow_id=workflow_id,
            status=workflow.status,
            current_step=workflow.current_step,
            total_steps=len(workflow.steps),
            current_step_description=current_description,
            latest_result=latest_result,
            is_complete=is_complete,
        )

    async def cancel_workflow(
        self,
        db: AsyncSession,
        workflow_id: UUID,
        user_id: UUID,
    ) -> bool:
        """Cancel a running workflow."""
        workflow = await self.state_manager.get_workflow_for_user(
            db, workflow_id, user_id, with_steps=False
        )
        if not workflow:
            return False

        if workflow.status not in (
            WorkflowStatus.PLANNING.value,
            WorkflowStatus.AWAITING_APPROVAL.value,
            WorkflowStatus.EXECUTING.value,
        ):
            return False

        await self.state_manager.update_workflow_status(
            db, workflow_id, WorkflowStatus.CANCELLED
        )

        logger.info(f"Cancelled workflow {workflow_id}")
        return True


@lru_cache(maxsize=1)
def get_workflow_executor() -> WorkflowExecutor:
    """Get or create the workflow executor singleton."""
    return WorkflowExecutor()
