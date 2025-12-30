"""
Admin API endpoints for system management.

These endpoints require superuser privileges.
"""
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import SuperUser
from app.core.database import get_db
from app.models.user import User
from app.services.workflow_cleanup import get_cleanup_service

logger = logging.getLogger(__name__)

router = APIRouter()


class CleanupResponse(BaseModel):
    """Response for cleanup operations."""
    deleted_workflows: int
    deleted_steps: int
    dry_run: bool
    message: str


class CleanupStatsResponse(BaseModel):
    """Response for cleanup statistics."""
    total_workflows: int
    eligible_for_cleanup: int
    retention_days: int
    cutoff_date: str
    status_breakdown: dict[str, int]


@router.post("/cleanup/workflows", response_model=CleanupResponse)
async def cleanup_old_workflows(
    current_user: SuperUser,
    db: AsyncSession = Depends(get_db),
    dry_run: bool = Query(default=True, description="If true, only report what would be deleted"),
) -> CleanupResponse:
    """
    Clean up old completed/failed/cancelled workflows.

    Requires superuser privileges.
    Deletes workflows older than the retention period (default 30 days).

    Args:
        dry_run: If true, only count without deleting

    Returns:
        Cleanup statistics
    """
    cleanup_service = get_cleanup_service()

    try:
        result = await cleanup_service.cleanup_old_workflows(db, dry_run=dry_run)

        if not dry_run:
            await db.commit()

        message = (
            f"Would delete {result.get('would_delete', 0)} workflows"
            if dry_run
            else f"Deleted {result['deleted_workflows']} workflows and {result['deleted_steps']} steps"
        )

        return CleanupResponse(
            deleted_workflows=result["deleted_workflows"],
            deleted_steps=result["deleted_steps"],
            dry_run=dry_run,
            message=message,
        )
    except Exception as e:
        logger.exception(f"Cleanup failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Cleanup operation failed",
        )


@router.get("/cleanup/stats", response_model=CleanupStatsResponse)
async def get_cleanup_stats(
    current_user: SuperUser,
    db: AsyncSession = Depends(get_db),
) -> CleanupStatsResponse:
    """
    Get statistics about workflows eligible for cleanup.

    Requires superuser privileges.

    Returns:
        Cleanup statistics including counts by status
    """
    cleanup_service = get_cleanup_service()

    try:
        stats = await cleanup_service.get_cleanup_stats(db)
        return CleanupStatsResponse(**stats)
    except Exception as e:
        logger.exception(f"Failed to get cleanup stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve cleanup statistics",
        )
