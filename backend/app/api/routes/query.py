"""
Query API endpoint - execute natural language GIS queries.
This is the main endpoint that orchestrates NL parsing, SQL generation, and execution.
"""
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, RateLimitedUser, require_scope, track_api_key_usage
from app.core.config import settings
from app.core.database import get_db
from app.core.tracing import get_correlation_id
from app.models.audit import AuditAction, AuditResourceType
from app.models.user import User
from app.schemas.query import QueryHistoryResponse, QueryRequest, QueryResponse
from app.services.audit import get_audit_service
from app.services.orchestrator import get_orchestrator
from app.services.query_history import get_query_history_service

router = APIRouter()

# Rate limiter instance
limiter = Limiter(key_func=get_remote_address)


@router.post("/query", response_model=QueryResponse)
@limiter.limit(f"{settings.rate_limit_per_minute}/minute")
async def execute_query(
    request: Request,  # Required for rate limiter
    query_request: QueryRequest,
    background_tasks: BackgroundTasks,
    current_user: RateLimitedUser,  # Requires JWT or API key authentication with rate limiting
    scoped_user: User = Depends(require_scope("query")),  # Requires "query" scope for API keys
    db: AsyncSession = Depends(get_db),
) -> QueryResponse:
    """
    Execute a natural language GIS query.

    Takes a natural language question like "Find restaurants near Central Park"
    and returns GeoJSON results with an explanation.

    Flow:
    1. Parse natural language → QueryIntent (via LLM)
    2. Build parameterized SQL from QueryIntent
    3. Validate SQL for security
    4. Execute against PostGIS
    5. Transform results to GeoJSON
    6. Generate explanation and suggestions
    7. Save to query history

    Returns:
        QueryResponse with GeoJSON FeatureCollection, explanation, and suggestions.
    """
    orchestrator = get_orchestrator()
    history_service = get_query_history_service()

    response = await orchestrator.execute(
        natural_query=query_request.query,
        db=db,
        session_id=str(query_request.session_id) if query_request.session_id else None,
        user_id=current_user.id,
        spatial_context=query_request.spatial_context,
    )

    # Save to query history
    await history_service.save_query(
        db=db,
        user_id=current_user.id,
        natural_query=query_request.query,
        generated_sql=response.generated_sql,
        result_count=response.result_count,
        execution_time_ms=response.execution_time_ms,
        success=response.success,
        error_message=None,  # Error handling is in orchestrator
        query_intent=response.query_intent,
        session_id=str(query_request.session_id) if query_request.session_id else None,
    )

    # Log audit event for query execution
    audit_service = get_audit_service()
    await audit_service.log(
        db,
        action=AuditAction.QUERY_EXECUTE if response.success else AuditAction.QUERY_FAILED,
        resource_type=AuditResourceType.QUERY,
        user_id=current_user.id,
        details={
            "query": query_request.query[:500],  # Truncate long queries
            "result_count": response.result_count,
            "execution_time_ms": response.execution_time_ms,
            "session_id": str(query_request.session_id) if query_request.session_id else None,
        },
        ip_address=get_remote_address(request),
        user_agent=request.headers.get("user-agent"),
        request_id=get_correlation_id(),
        success=response.success,
        data_subject_id=current_user.id,
    )

    # Track API key usage if authenticated via API key
    background_tasks.add_task(
        track_api_key_usage,
        db=db,
        user=current_user,
        endpoint="POST /api/v1/query",
        is_error=not response.success,
    )

    return response


@router.get("/query/history", response_model=QueryHistoryResponse)
async def get_query_history(
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page"),
    session_id: UUID | None = Query(default=None, description="Filter by session ID"),
    success_only: bool = Query(default=False, description="Only return successful queries"),
) -> QueryHistoryResponse:
    """
    Get the current user's query history.

    Returns paginated list of past queries, most recent first.

    Args:
        page: Page number (1-indexed)
        page_size: Number of items per page (max 100)
        session_id: Optional filter by session ID
        success_only: Only return successful queries

    Returns:
        QueryHistoryResponse with paginated query history
    """
    history_service = get_query_history_service()

    return await history_service.get_user_history(
        db=db,
        user_id=current_user.id,
        page=page,
        page_size=page_size,
        session_id=str(session_id) if session_id else None,
        success_only=success_only,
    )


@router.delete("/query/history/{query_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_query_history(
    query_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> None:
    """
    Delete a specific query from history.

    Args:
        query_id: The query history ID to delete

    Returns:
        204 No Content on success, 404 if not found
    """
    history_service = get_query_history_service()

    deleted = await history_service.delete_query(
        db=db,
        query_id=query_id,
        user_id=current_user.id,
    )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Query not found or not owned by user",
        )


@router.delete("/query/history", status_code=status.HTTP_204_NO_CONTENT)
async def clear_query_history(
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> None:
    """
    Clear all query history for the current user.

    Returns:
        204 No Content on success
    """
    history_service = get_query_history_service()

    await history_service.clear_user_history(
        db=db,
        user_id=current_user.id,
    )
