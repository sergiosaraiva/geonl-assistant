"""
Background task execution service for long-running operations.

Provides utilities for running workflows and other operations in the background
without blocking HTTP requests.
"""
import asyncio
import logging
import time
from functools import wraps
from typing import Any, Callable, Coroutine
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_maker
from app.core.metrics import (
    active_background_tasks,
    background_task_duration_seconds,
    background_tasks_total,
    workflow_execution_duration_seconds,
)
from app.models.workflow import WorkflowStatus
from app.services.agents.executor import get_workflow_executor
from app.services.agents.state_manager import get_state_manager

logger = logging.getLogger(__name__)

# Task timeout in seconds (10 minutes)
TASK_TIMEOUT_SECONDS = 600


def with_timeout(timeout_seconds: int = TASK_TIMEOUT_SECONDS):
    """
    Decorator to add timeout to async functions.

    Args:
        timeout_seconds: Maximum execution time in seconds

    Returns:
        Decorated function that will raise TimeoutError if exceeded
    """

    def decorator(func: Callable[..., Coroutine[Any, Any, Any]]):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            try:
                return await asyncio.wait_for(
                    func(*args, **kwargs), timeout=timeout_seconds
                )
            except asyncio.TimeoutError:
                logger.error(
                    f"Task {func.__name__} timed out after {timeout_seconds} seconds"
                )
                raise TimeoutError(
                    f"Operation timed out after {timeout_seconds} seconds"
                )

        return wrapper

    return decorator


async def run_workflow_execution_background(
    workflow_id: UUID,
    user_id: UUID,
    continue_on_error: bool = False,
) -> None:
    """
    Execute a workflow in the background.

    This function is designed to be run as a FastAPI background task.
    It creates its own database session and handles all errors internally,
    updating the workflow status accordingly.

    Args:
        workflow_id: Workflow to execute
        user_id: User ID for layer access
        continue_on_error: Whether to continue if a step fails
    """
    logger.info(f"Starting background execution of workflow {workflow_id}")
    start_time = time.time()

    # Track active background task
    active_background_tasks.labels(task_type="workflow").inc()

    # Create a new database session for the background task
    async with async_session_maker() as db:
        try:
            # Execute the workflow with timeout
            await _execute_workflow_with_timeout(
                db=db,
                workflow_id=workflow_id,
                user_id=user_id,
                continue_on_error=continue_on_error,
            )

            await db.commit()
            logger.info(f"Successfully completed workflow {workflow_id}")

            # Record successful task execution
            execution_time = time.time() - start_time
            background_tasks_total.labels(
                task_type="workflow", status="completed"
            ).inc()
            background_task_duration_seconds.labels(task_type="workflow").observe(
                execution_time
            )

        except TimeoutError as e:
            logger.error(f"Workflow {workflow_id} timed out: {e}")
            await _handle_workflow_error(
                db=db,
                workflow_id=workflow_id,
                error_message=f"Workflow execution timed out after {TASK_TIMEOUT_SECONDS} seconds",
            )
            await db.commit()

            # Record timeout
            execution_time = time.time() - start_time
            background_tasks_total.labels(task_type="workflow", status="timeout").inc()
            background_task_duration_seconds.labels(task_type="workflow").observe(
                execution_time
            )
            workflow_execution_duration_seconds.labels(status="timeout").observe(
                execution_time
            )

        except Exception as e:
            logger.exception(f"Background execution failed for workflow {workflow_id}: {e}")
            await _handle_workflow_error(
                db=db,
                workflow_id=workflow_id,
                error_message=str(e),
            )
            await db.commit()

            # Record failure
            execution_time = time.time() - start_time
            background_tasks_total.labels(task_type="workflow", status="failed").inc()
            background_task_duration_seconds.labels(task_type="workflow").observe(
                execution_time
            )

        finally:
            # Decrement active task counter
            active_background_tasks.labels(task_type="workflow").dec()
            await db.close()


@with_timeout(timeout_seconds=TASK_TIMEOUT_SECONDS)
async def _execute_workflow_with_timeout(
    db: AsyncSession,
    workflow_id: UUID,
    user_id: UUID,
    continue_on_error: bool,
) -> None:
    """
    Execute workflow with timeout protection.

    Args:
        db: Database session
        workflow_id: Workflow to execute
        user_id: User ID for layer access
        continue_on_error: Whether to continue if a step fails
    """
    executor = get_workflow_executor()

    # Execute the workflow
    # The executor handles its own status updates and error handling
    await executor.execute_workflow(
        db=db,
        workflow_id=workflow_id,
        user_id=user_id,
        continue_on_error=continue_on_error,
    )


async def _handle_workflow_error(
    db: AsyncSession,
    workflow_id: UUID,
    error_message: str,
) -> None:
    """
    Handle workflow execution errors by updating status.

    Args:
        db: Database session
        workflow_id: Workflow that failed
        error_message: Error description
    """
    try:
        state_manager = get_state_manager()
        await state_manager.update_workflow_status(
            db=db,
            workflow_id=workflow_id,
            status=WorkflowStatus.FAILED,
            error_message=error_message,
        )
    except Exception as e:
        logger.error(f"Failed to update workflow status after error: {e}")


class BackgroundTaskService:
    """
    Service for managing background tasks.

    This is a simple implementation using FastAPI's BackgroundTasks.
    For production with multiple workers, consider using Celery or similar.
    """

    @staticmethod
    def create_workflow_execution_task(
        workflow_id: UUID,
        user_id: UUID,
        continue_on_error: bool = False,
    ) -> Callable:
        """
        Create a background task for workflow execution.

        Returns a callable that can be added to FastAPI's BackgroundTasks.

        Args:
            workflow_id: Workflow to execute
            user_id: User ID for layer access
            continue_on_error: Whether to continue if a step fails

        Returns:
            Callable that executes the workflow in the background
        """

        async def task():
            await run_workflow_execution_background(
                workflow_id=workflow_id,
                user_id=user_id,
                continue_on_error=continue_on_error,
            )

        return task


def get_background_task_service() -> BackgroundTaskService:
    """Get the background task service singleton."""
    return BackgroundTaskService()
