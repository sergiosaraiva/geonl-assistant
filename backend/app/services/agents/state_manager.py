"""
Workflow State Manager - Tracks and persists workflow execution state.

Manages the lifecycle of workflows from creation through completion,
including step state transitions and result storage.
"""
import logging
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.workflow import (
    StepStatus,
    Workflow,
    WorkflowStatus,
    WorkflowStep,
)
from app.schemas.workflow import (
    PlannedStep,
    WorkflowPlan,
    WorkflowResponse,
    WorkflowStepResponse,
    WorkflowSummaryResponse,
)

logger = logging.getLogger(__name__)


class WorkflowStateManager:
    """
    Manages workflow state in the database.

    Handles CRUD operations and state transitions for workflows and steps.
    """

    async def create_workflow(
        self,
        db: AsyncSession,
        user_id: UUID,
        goal: str,
    ) -> Workflow:
        """
        Create a new workflow in planning state.

        Args:
            db: Database session
            user_id: Owner user ID
            goal: The analysis goal

        Returns:
            Created Workflow instance
        """
        workflow = Workflow(
            user_id=user_id,
            goal=goal,
            status=WorkflowStatus.PLANNING.value,
            current_step=0,
        )
        db.add(workflow)
        await db.flush()
        await db.refresh(workflow)

        logger.info(f"Created workflow {workflow.id} for user {user_id}")
        return workflow

    async def save_plan(
        self,
        db: AsyncSession,
        workflow_id: UUID,
        plan: WorkflowPlan,
    ) -> Workflow:
        """
        Save a workflow plan and create step records.

        Args:
            db: Database session
            workflow_id: Workflow to update
            plan: The generated plan

        Returns:
            Updated Workflow instance
        """
        # Get workflow
        workflow = await self.get_workflow(db, workflow_id)
        if not workflow:
            raise ValueError(f"Workflow {workflow_id} not found")

        # Update workflow with plan
        workflow.plan = plan.model_dump()
        workflow.status = WorkflowStatus.AWAITING_APPROVAL.value

        # Create step records
        for planned_step in plan.steps:
            step = WorkflowStep(
                workflow_id=workflow_id,
                step_number=planned_step.step_number,
                operation_type=planned_step.operation.value,
                description=planned_step.description,
                parameters=planned_step.parameters,
                depends_on=planned_step.depends_on,
                status=StepStatus.PENDING.value,
            )
            db.add(step)

        await db.flush()
        await db.refresh(workflow, ["steps"])

        logger.info(f"Saved plan with {len(plan.steps)} steps for workflow {workflow_id}")
        return workflow

    async def get_workflow(
        self,
        db: AsyncSession,
        workflow_id: UUID,
        with_steps: bool = True,
    ) -> Workflow | None:
        """
        Get a workflow by ID.

        Args:
            db: Database session
            workflow_id: Workflow ID
            with_steps: Whether to eagerly load steps

        Returns:
            Workflow instance or None
        """
        query = select(Workflow).where(Workflow.id == workflow_id)

        if with_steps:
            query = query.options(selectinload(Workflow.steps))

        result = await db.execute(query)
        return result.scalar_one_or_none()

    async def get_workflow_for_user(
        self,
        db: AsyncSession,
        workflow_id: UUID,
        user_id: UUID,
        with_steps: bool = True,
    ) -> Workflow | None:
        """
        Get a workflow by ID, ensuring it belongs to the user.

        Args:
            db: Database session
            workflow_id: Workflow ID
            user_id: Expected owner user ID

        Returns:
            Workflow instance or None
        """
        query = select(Workflow).where(
            Workflow.id == workflow_id,
            Workflow.user_id == user_id,
        )

        if with_steps:
            query = query.options(selectinload(Workflow.steps))

        result = await db.execute(query)
        return result.scalar_one_or_none()

    async def list_workflows(
        self,
        db: AsyncSession,
        user_id: UUID,
        page: int = 1,
        page_size: int = 20,
        status_filter: WorkflowStatus | None = None,
    ) -> tuple[list[Workflow], int]:
        """
        List workflows for a user with pagination.

        Args:
            db: Database session
            user_id: Owner user ID
            page: Page number (1-indexed)
            page_size: Items per page
            status_filter: Optional status filter

        Returns:
            Tuple of (workflows, total_count)
        """
        # Base query
        query = select(Workflow).where(Workflow.user_id == user_id)

        if status_filter:
            query = query.where(Workflow.status == status_filter.value)

        # Count total
        from sqlalchemy import func
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar() or 0

        # Paginate
        offset = (page - 1) * page_size
        query = query.order_by(Workflow.created_at.desc())
        query = query.offset(offset).limit(page_size)

        result = await db.execute(query)
        workflows = list(result.scalars().all())

        return workflows, total

    async def count_active_workflows(self, db: AsyncSession, user_id: UUID) -> int:
        """
        Count user's currently executing workflows.

        Args:
            db: Database session
            user_id: User ID to count workflows for

        Returns:
            Number of workflows in EXECUTING status
        """
        from sqlalchemy import func

        query = select(func.count()).select_from(Workflow).where(
            Workflow.user_id == user_id,
            Workflow.status == WorkflowStatus.EXECUTING.value
        )
        result = await db.execute(query)
        return result.scalar() or 0

    async def count_total_workflows(self, db: AsyncSession, user_id: UUID) -> int:
        """
        Count user's total workflows.

        Args:
            db: Database session
            user_id: User ID to count workflows for

        Returns:
            Total number of workflows
        """
        from sqlalchemy import func

        query = select(func.count()).select_from(Workflow).where(
            Workflow.user_id == user_id
        )
        result = await db.execute(query)
        return result.scalar() or 0

    async def update_workflow_status(
        self,
        db: AsyncSession,
        workflow_id: UUID,
        status: WorkflowStatus,
        error_message: str | None = None,
    ) -> None:
        """Update workflow status."""
        updates: dict[str, Any] = {"status": status.value}

        if status == WorkflowStatus.EXECUTING:
            updates["started_at"] = datetime.now(UTC)
        elif status in (WorkflowStatus.COMPLETED, WorkflowStatus.FAILED, WorkflowStatus.CANCELLED):
            updates["completed_at"] = datetime.now(UTC)

        if error_message:
            updates["error_message"] = error_message

        await db.execute(
            update(Workflow)
            .where(Workflow.id == workflow_id)
            .values(**updates)
        )
        await db.flush()

    async def update_current_step(
        self,
        db: AsyncSession,
        workflow_id: UUID,
        step_number: int,
    ) -> None:
        """Update the current step number."""
        await db.execute(
            update(Workflow)
            .where(Workflow.id == workflow_id)
            .values(current_step=step_number)
        )
        await db.flush()

    async def save_workflow_results(
        self,
        db: AsyncSession,
        workflow_id: UUID,
        results: dict,
        final_summary: str | None = None,
    ) -> None:
        """Save workflow results and optional summary."""
        updates = {"results": results}
        if final_summary:
            updates["final_summary"] = final_summary

        await db.execute(
            update(Workflow)
            .where(Workflow.id == workflow_id)
            .values(**updates)
        )
        await db.flush()

    async def get_step(
        self,
        db: AsyncSession,
        workflow_id: UUID,
        step_number: int,
    ) -> WorkflowStep | None:
        """Get a specific step by workflow ID and step number."""
        query = select(WorkflowStep).where(
            WorkflowStep.workflow_id == workflow_id,
            WorkflowStep.step_number == step_number,
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    async def update_step_status(
        self,
        db: AsyncSession,
        step_id: UUID,
        status: StepStatus,
        result: dict | None = None,
        result_count: int | None = None,
        error_message: str | None = None,
    ) -> None:
        """Update step status and optionally save results."""
        updates: dict[str, Any] = {"status": status.value}

        if status == StepStatus.IN_PROGRESS:
            updates["started_at"] = datetime.now(UTC)
        elif status in (StepStatus.COMPLETED, StepStatus.FAILED, StepStatus.SKIPPED):
            updates["completed_at"] = datetime.now(UTC)

        if result is not None:
            updates["result"] = result
        if result_count is not None:
            updates["result_count"] = result_count
        if error_message:
            updates["error_message"] = error_message

        await db.execute(
            update(WorkflowStep)
            .where(WorkflowStep.id == step_id)
            .values(**updates)
        )
        await db.flush()

    async def delete_workflow(
        self,
        db: AsyncSession,
        workflow_id: UUID,
        user_id: UUID,
    ) -> bool:
        """
        Delete a workflow and all its steps.

        Args:
            db: Database session
            workflow_id: Workflow to delete
            user_id: Owner user ID (for validation)

        Returns:
            True if deleted, False if not found
        """
        workflow = await self.get_workflow_for_user(db, workflow_id, user_id, with_steps=False)
        if not workflow:
            return False

        await db.delete(workflow)
        await db.flush()

        logger.info(f"Deleted workflow {workflow_id}")
        return True

    def to_response(self, workflow: Workflow) -> WorkflowResponse:
        """Convert Workflow model to response schema."""
        # Parse plan if exists
        plan = None
        if workflow.plan:
            try:
                plan = WorkflowPlan(**workflow.plan)
            except Exception as e:
                logger.warning(f"Failed to parse workflow plan for workflow {workflow.id}: {e}")
                plan = None

        # Convert steps
        steps = []
        if workflow.steps:
            for step in workflow.steps:
                steps.append(WorkflowStepResponse(
                    id=step.id,
                    workflow_id=step.workflow_id,
                    step_number=step.step_number,
                    operation_type=step.operation_type,
                    description=step.description,
                    parameters=step.parameters,
                    depends_on=step.depends_on,
                    status=step.status,
                    result=step.result,
                    result_count=step.result_count,
                    error_message=step.error_message,
                    started_at=step.started_at,
                    completed_at=step.completed_at,
                ))

        return WorkflowResponse(
            id=workflow.id,
            user_id=workflow.user_id,
            goal=workflow.goal,
            status=workflow.status,
            plan=plan,
            current_step=workflow.current_step,
            total_steps=len(steps),
            steps=steps,
            results=workflow.results,
            final_summary=workflow.final_summary,
            error_message=workflow.error_message,
            created_at=workflow.created_at,
            started_at=workflow.started_at,
            completed_at=workflow.completed_at,
        )

    def to_summary(self, workflow: Workflow) -> WorkflowSummaryResponse:
        """Convert Workflow model to summary response."""
        # Count steps if available
        total_steps = len(workflow.steps) if workflow.steps else 0
        if not total_steps and workflow.plan:
            total_steps = workflow.plan.get("estimated_steps", 0)

        return WorkflowSummaryResponse(
            id=workflow.id,
            goal=workflow.goal,
            status=workflow.status,
            current_step=workflow.current_step,
            total_steps=total_steps,
            created_at=workflow.created_at,
            completed_at=workflow.completed_at,
        )


@lru_cache(maxsize=1)
def get_state_manager() -> WorkflowStateManager:
    """Get or create the state manager singleton."""
    return WorkflowStateManager()
