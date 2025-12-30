"""
Workflow cleanup service for archiving and deleting old workflows.

Prevents unbounded database growth by removing old completed/failed workflows.
"""
import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.workflow import Workflow, WorkflowStatus, WorkflowStep

logger = logging.getLogger(__name__)


class WorkflowCleanupService:
    """Service for cleaning up old workflows."""

    def __init__(
        self,
        retention_days: int | None = None,
        max_workflows_per_user: int | None = None,
    ):
        """
        Initialize cleanup service.

        Args:
            retention_days: Days to retain completed workflows (default from settings)
            max_workflows_per_user: Max workflows per user before cleanup (default from settings)
        """
        self.retention_days = retention_days or getattr(settings, "workflow_retention_days", 30)
        self.max_workflows_per_user = max_workflows_per_user or settings.max_workflow_history_per_user

    async def cleanup_old_workflows(
        self,
        db: AsyncSession,
        user_id: UUID | None = None,
        dry_run: bool = False,
    ) -> dict:
        """
        Delete workflows older than retention period.

        Args:
            db: Database session
            user_id: Optional user ID to limit cleanup scope
            dry_run: If True, only count without deleting

        Returns:
            Dict with cleanup statistics
        """
        cutoff_date = datetime.now(UTC) - timedelta(days=self.retention_days)

        # Statuses eligible for cleanup
        cleanup_statuses = [
            WorkflowStatus.COMPLETED.value,
            WorkflowStatus.FAILED.value,
            WorkflowStatus.CANCELLED.value,
        ]

        # Build query for old workflows
        query = select(Workflow.id).where(
            Workflow.status.in_(cleanup_statuses),
            Workflow.completed_at < cutoff_date,
        )

        if user_id:
            query = query.where(Workflow.user_id == user_id)

        result = await db.execute(query)
        workflow_ids = [row[0] for row in result.fetchall()]

        if dry_run:
            logger.info(f"Dry run: Would delete {len(workflow_ids)} workflows older than {self.retention_days} days")
            return {
                "deleted_workflows": 0,
                "deleted_steps": 0,
                "would_delete": len(workflow_ids),
                "dry_run": True,
            }

        if not workflow_ids:
            logger.info("No workflows to cleanup")
            return {
                "deleted_workflows": 0,
                "deleted_steps": 0,
                "dry_run": False,
            }

        # Delete steps first (foreign key constraint)
        steps_result = await db.execute(
            delete(WorkflowStep).where(WorkflowStep.workflow_id.in_(workflow_ids))
        )
        deleted_steps = steps_result.rowcount

        # Delete workflows
        workflows_result = await db.execute(
            delete(Workflow).where(Workflow.id.in_(workflow_ids))
        )
        deleted_workflows = workflows_result.rowcount

        logger.info(
            f"Cleaned up {deleted_workflows} workflows and {deleted_steps} steps "
            f"older than {self.retention_days} days"
        )

        return {
            "deleted_workflows": deleted_workflows,
            "deleted_steps": deleted_steps,
            "dry_run": False,
        }

    async def cleanup_excess_workflows(
        self,
        db: AsyncSession,
        user_id: UUID,
        dry_run: bool = False,
    ) -> dict:
        """
        Delete oldest workflows when user exceeds max limit.

        Keeps the most recent workflows up to max_workflows_per_user.

        Args:
            db: Database session
            user_id: User ID to cleanup
            dry_run: If True, only count without deleting

        Returns:
            Dict with cleanup statistics
        """
        # Count user's workflows
        count_result = await db.execute(
            select(func.count()).select_from(Workflow).where(Workflow.user_id == user_id)
        )
        total_count = count_result.scalar() or 0

        if total_count <= self.max_workflows_per_user:
            return {
                "deleted_workflows": 0,
                "deleted_steps": 0,
                "total_before": total_count,
                "dry_run": dry_run,
            }

        # Calculate how many to delete
        to_delete = total_count - self.max_workflows_per_user

        # Get oldest completed/failed/cancelled workflows to delete
        # Exclude executing and awaiting_approval workflows
        protected_statuses = [
            WorkflowStatus.PLANNING.value,
            WorkflowStatus.AWAITING_APPROVAL.value,
            WorkflowStatus.EXECUTING.value,
        ]

        oldest_query = (
            select(Workflow.id)
            .where(
                Workflow.user_id == user_id,
                Workflow.status.notin_(protected_statuses),
            )
            .order_by(Workflow.created_at.asc())
            .limit(to_delete)
        )

        result = await db.execute(oldest_query)
        workflow_ids = [row[0] for row in result.fetchall()]

        if dry_run:
            logger.info(f"Dry run: Would delete {len(workflow_ids)} excess workflows for user {user_id}")
            return {
                "deleted_workflows": 0,
                "deleted_steps": 0,
                "would_delete": len(workflow_ids),
                "total_before": total_count,
                "dry_run": True,
            }

        if not workflow_ids:
            return {
                "deleted_workflows": 0,
                "deleted_steps": 0,
                "total_before": total_count,
                "dry_run": False,
            }

        # Delete steps first
        steps_result = await db.execute(
            delete(WorkflowStep).where(WorkflowStep.workflow_id.in_(workflow_ids))
        )
        deleted_steps = steps_result.rowcount

        # Delete workflows
        workflows_result = await db.execute(
            delete(Workflow).where(Workflow.id.in_(workflow_ids))
        )
        deleted_workflows = workflows_result.rowcount

        logger.info(
            f"Cleaned up {deleted_workflows} excess workflows for user {user_id} "
            f"(had {total_count}, limit {self.max_workflows_per_user})"
        )

        return {
            "deleted_workflows": deleted_workflows,
            "deleted_steps": deleted_steps,
            "total_before": total_count,
            "total_after": total_count - deleted_workflows,
            "dry_run": False,
        }

    async def get_cleanup_stats(self, db: AsyncSession) -> dict:
        """
        Get statistics about workflows eligible for cleanup.

        Args:
            db: Database session

        Returns:
            Dict with cleanup statistics
        """
        cutoff_date = datetime.now(UTC) - timedelta(days=self.retention_days)

        cleanup_statuses = [
            WorkflowStatus.COMPLETED.value,
            WorkflowStatus.FAILED.value,
            WorkflowStatus.CANCELLED.value,
        ]

        # Count workflows eligible for age-based cleanup
        old_count_result = await db.execute(
            select(func.count())
            .select_from(Workflow)
            .where(
                Workflow.status.in_(cleanup_statuses),
                Workflow.completed_at < cutoff_date,
            )
        )
        old_count = old_count_result.scalar() or 0

        # Count total workflows
        total_result = await db.execute(select(func.count()).select_from(Workflow))
        total_count = total_result.scalar() or 0

        # Count by status
        status_counts = {}
        for status in WorkflowStatus:
            result = await db.execute(
                select(func.count())
                .select_from(Workflow)
                .where(Workflow.status == status.value)
            )
            status_counts[status.value] = result.scalar() or 0

        return {
            "total_workflows": total_count,
            "eligible_for_cleanup": old_count,
            "retention_days": self.retention_days,
            "cutoff_date": cutoff_date.isoformat(),
            "status_breakdown": status_counts,
        }


# Singleton instance
_cleanup_service: WorkflowCleanupService | None = None


def get_cleanup_service() -> WorkflowCleanupService:
    """Get or create the cleanup service singleton."""
    global _cleanup_service
    if _cleanup_service is None:
        _cleanup_service = WorkflowCleanupService()
    return _cleanup_service
