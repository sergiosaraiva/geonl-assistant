"""
API routes for saved queries - save, manage, share, and run saved queries.
"""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, CurrentUserOrAPIKey, OptionalUser, RateLimitedUser, require_scope
from app.models.user import User
from app.core.config import settings
from app.core.database import get_db
from app.models.saved_query import SavedQuery
from app.schemas.query import QueryResponse
from app.schemas.saved_query import (
    PublicQueryListResponse,
    PublicQuerySummary,
    RunSavedQueryRequest,
    SavedQueryListResponse,
    SavedQueryResponse,
    SaveQueryRequest,
    ShareQueryResponse,
    UpdateSavedQueryRequest,
)
from app.services.orchestrator import get_orchestrator
from app.services.saved_query_service import (
    SavedQueryLimitError,
    SavedQueryNotFoundError,
    get_saved_query_service,
)

router = APIRouter()


# =============================================================================
# Helper Functions
# =============================================================================


def _to_response(query: SavedQuery) -> SavedQueryResponse:
    """Convert model to response schema."""
    share_url = None
    if query.share_token:
        share_url = f"{settings.frontend_url}/query/{query.share_token}"

    return SavedQueryResponse(
        id=query.id,
        name=query.name,
        description=query.description,
        natural_query=query.natural_query,
        query_intent=query.query_intent,
        is_public=query.is_public,
        share_url=share_url,
        tags=query.tags or [],
        run_count=query.run_count,
        last_run_at=query.last_run_at,
        created_at=query.created_at,
        updated_at=query.updated_at,
    )


async def _to_public_summary(
    query: SavedQuery,
    db: AsyncSession,
) -> PublicQuerySummary:
    """Convert model to public summary."""
    service = get_saved_query_service()
    view_count = await service.get_view_count(db, query.id)

    return PublicQuerySummary(
        share_token=query.share_token,
        name=query.name,
        description=query.description,
        natural_query=query.natural_query,
        tags=query.tags or [],
        run_count=query.run_count,
        view_count=view_count,
        author_username=query.user.username if query.user else "Unknown",
        created_at=query.created_at,
    )


# =============================================================================
# User's Saved Queries (Requires Auth)
# =============================================================================


@router.post(
    "/saved",
    response_model=SavedQueryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def save_query(
    request: SaveQueryRequest,
    current_user: CurrentUserOrAPIKey,
    scoped_user: User = Depends(require_scope("saved_queries:write")),
    db: AsyncSession = Depends(get_db),
) -> SavedQueryResponse:
    """Save a query for later reuse."""
    service = get_saved_query_service()

    try:
        query = await service.save_query(db, current_user.id, request)
        await db.commit()
        return _to_response(query)
    except SavedQueryLimitError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        ) from None


@router.get("/saved", response_model=SavedQueryListResponse)
async def list_saved_queries(
    current_user: CurrentUserOrAPIKey,
    scoped_user: User = Depends(require_scope("saved_queries:read")),
    db: AsyncSession = Depends(get_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None),
    tags: list[str] | None = Query(default=None),
) -> SavedQueryListResponse:
    """List user's saved queries."""
    service = get_saved_query_service()

    queries, total = await service.get_user_queries(
        db, current_user.id, page, page_size, search, tags
    )

    return SavedQueryListResponse(
        queries=[_to_response(q) for q in queries],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/saved/{query_id}", response_model=SavedQueryResponse)
async def get_saved_query(
    query_id: UUID,
    current_user: CurrentUserOrAPIKey,
    scoped_user: User = Depends(require_scope("saved_queries:read")),
    db: AsyncSession = Depends(get_db),
) -> SavedQueryResponse:
    """Get a saved query by ID."""
    service = get_saved_query_service()

    try:
        query = await service.get_query(db, query_id, current_user.id)
        return _to_response(query)
    except SavedQueryNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Query not found",
        ) from None


@router.put("/saved/{query_id}", response_model=SavedQueryResponse)
async def update_saved_query(
    query_id: UUID,
    request: UpdateSavedQueryRequest,
    current_user: CurrentUserOrAPIKey,
    scoped_user: User = Depends(require_scope("saved_queries:write")),
    db: AsyncSession = Depends(get_db),
) -> SavedQueryResponse:
    """Update a saved query."""
    service = get_saved_query_service()

    try:
        query = await service.update_query(db, query_id, current_user.id, request)
        await db.commit()
        return _to_response(query)
    except SavedQueryNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Query not found",
        ) from None


@router.delete("/saved/{query_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_saved_query(
    query_id: UUID,
    current_user: CurrentUserOrAPIKey,
    scoped_user: User = Depends(require_scope("saved_queries:write")),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a saved query."""
    service = get_saved_query_service()

    try:
        await service.delete_query(db, query_id, current_user.id)
        await db.commit()
    except SavedQueryNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Query not found",
        ) from None


@router.post("/saved/{query_id}/run", response_model=QueryResponse)
async def run_saved_query(
    query_id: UUID,
    current_user: CurrentUserOrAPIKey,
    scoped_user: User = Depends(require_scope("saved_queries:read")),
    db: AsyncSession = Depends(get_db),
    request: RunSavedQueryRequest | None = None,
) -> QueryResponse:
    """Re-run a saved query."""
    service = get_saved_query_service()
    orchestrator = get_orchestrator()

    try:
        query = await service.get_query(db, query_id, current_user.id)

        # Record the run
        await service.record_run(db, query.id)

        # Execute using the stored intent (with user's current layers)
        response = await orchestrator.execute_from_intent(
            query_intent=query.query_intent,
            natural_query=query.natural_query,
            db=db,
            user_id=current_user.id,
            parameter_overrides=request.parameter_overrides if request else None,
        )

        await db.commit()
        return response

    except SavedQueryNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Query not found",
        ) from None


@router.post("/saved/{query_id}/share", response_model=ShareQueryResponse)
async def share_query(
    query_id: UUID,
    current_user: CurrentUserOrAPIKey,
    scoped_user: User = Depends(require_scope("saved_queries:write")),
    db: AsyncSession = Depends(get_db),
) -> ShareQueryResponse:
    """Generate a share link for a query."""
    service = get_saved_query_service()

    try:
        share_url = await service.share_query(db, query_id, current_user.id)
        query = await service.get_query(db, query_id, current_user.id)
        await db.commit()

        return ShareQueryResponse(
            share_url=share_url,
            share_token=query.share_token,
        )
    except SavedQueryNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Query not found",
        ) from None


@router.delete("/saved/{query_id}/share", status_code=status.HTTP_204_NO_CONTENT)
async def unshare_query(
    query_id: UUID,
    current_user: CurrentUserOrAPIKey,
    scoped_user: User = Depends(require_scope("saved_queries:write")),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Revoke share link for a query."""
    service = get_saved_query_service()

    try:
        await service.unshare_query(db, query_id, current_user.id)
        await db.commit()
    except SavedQueryNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Query not found",
        ) from None


@router.post("/saved/{query_id}/duplicate", response_model=SavedQueryResponse)
async def duplicate_saved_query(
    query_id: UUID,
    current_user: CurrentUserOrAPIKey,
    scoped_user: User = Depends(require_scope("saved_queries:write")),
    db: AsyncSession = Depends(get_db),
    name: str | None = Query(default=None, description="Name for the duplicated query"),
) -> SavedQueryResponse:
    """Duplicate a saved query."""
    service = get_saved_query_service()

    try:
        new_query = await service.duplicate_query(
            db, query_id, current_user.id, new_name=name
        )
        await db.commit()
        return _to_response(new_query)
    except SavedQueryNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Query not found",
        ) from None
    except SavedQueryLimitError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        ) from None


# =============================================================================
# Public Queries (Optional or No Auth)
# =============================================================================


@router.get("/public", response_model=PublicQueryListResponse)
async def list_public_queries(
    db: AsyncSession = Depends(get_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None),
    sort_by: str = Query(default="popular", pattern="^(popular|recent)$"),
) -> PublicQueryListResponse:
    """Browse public query gallery."""
    service = get_saved_query_service()

    queries, total = await service.get_public_queries(db, page, page_size, search, sort_by)

    # Build summaries with view counts
    summaries = []
    for q in queries:
        summary = await _to_public_summary(q, db)
        summaries.append(summary)

    return PublicQueryListResponse(
        queries=summaries,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/public/{share_token}", response_model=PublicQuerySummary)
async def get_public_query(
    share_token: UUID,
    current_user: OptionalUser,
    db: AsyncSession = Depends(get_db),
) -> PublicQuerySummary:
    """Get a shared query by token."""
    service = get_saved_query_service()

    try:
        query = await service.get_public_query(db, share_token)

        # Record view
        await service.record_view(
            db, query.id, current_user.id if current_user else None
        )
        await db.commit()

        return await _to_public_summary(query, db)

    except SavedQueryNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shared query not found",
        ) from None


@router.post("/public/{share_token}/run", response_model=QueryResponse)
async def run_public_query(
    share_token: UUID,
    current_user: CurrentUserOrAPIKey,
    scoped_user: User = Depends(require_scope("saved_queries:read")),
    db: AsyncSession = Depends(get_db),
) -> QueryResponse:
    """Run a shared query with current user's layers."""
    service = get_saved_query_service()
    orchestrator = get_orchestrator()

    try:
        query = await service.get_public_query(db, share_token)

        # Record the run
        await service.record_run(db, query.id)

        # Execute using the stored intent (with current user's layers)
        response = await orchestrator.execute_from_intent(
            query_intent=query.query_intent,
            natural_query=query.natural_query,
            db=db,
            user_id=current_user.id,
        )

        await db.commit()
        return response

    except SavedQueryNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shared query not found",
        ) from None


@router.post(
    "/public/{share_token}/import",
    response_model=SavedQueryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def import_public_query(
    share_token: UUID,
    current_user: CurrentUserOrAPIKey,
    scoped_user: User = Depends(require_scope("saved_queries:write")),
    db: AsyncSession = Depends(get_db),
) -> SavedQueryResponse:
    """Import a shared query to user's saved queries."""
    service = get_saved_query_service()

    try:
        # Get the public query
        public_query = await service.get_public_query(db, share_token)

        # Create a copy for the user
        request = SaveQueryRequest(
            name=f"{public_query.name} (imported)",
            description=public_query.description,
            natural_query=public_query.natural_query,
            query_intent=public_query.query_intent,
            tags=public_query.tags or [],
        )

        query = await service.save_query(db, current_user.id, request)
        await db.commit()

        return _to_response(query)

    except SavedQueryNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shared query not found",
        ) from None
    except SavedQueryLimitError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        ) from None
