---
name: designing-api-endpoints
description: Creates FastAPI endpoints for the GeoNL backend using async patterns, Pydantic validation, dependency injection, and rate limiting. Use when adding routes for queries, layers, exports, or authentication.
---

# Designing API Endpoints

## Quick Reference

- Place routes in `backend/app/api/routes/`
- Use Pydantic models from `backend/app/schemas/`
- Inject auth via `CurrentUser`, `RateLimitedUser` from `deps.py`
- Apply rate limiting with `@limiter.limit()`
- Use `BackgroundTasks` for non-blocking operations

## When to Use

- Adding new API endpoints for frontend/API consumption
- Creating CRUD operations for GIS layers or user data
- Implementing export, authentication, or operation endpoints
- Adding paginated list endpoints with filtering

## When NOT to Use

- For business logic (use service layer in `services/`)
- For database model definitions (use `models/`)
- For LLM integration (use `services/llm/`)

## Implementation Guide

```
What type of endpoint?
├─ Query execution → backend/app/api/routes/query.py
│   └─ Use QueryOrchestrator service, RateLimitedUser
├─ Layer management → backend/app/api/routes/layers.py
│   └─ CRUD operations, file uploads
├─ Operations (buffer, intersect) → backend/app/api/routes/operation.py
│   └─ Preview + confirm pattern
└─ Health/utility → backend/app/api/routes/health.py
    └─ No auth required
```

## Examples

**Example 1: Main Query Endpoint with Rate Limiting**

```python
# From: backend/app/api/routes/query.py:26-87
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, RateLimitedUser, require_scope, track_api_key_usage
from app.core.config import settings
from app.core.database import get_db
from app.schemas.query import QueryRequest, QueryResponse
from app.services.orchestrator import get_orchestrator

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)


@router.post("/query", response_model=QueryResponse)
@limiter.limit(f"{settings.rate_limit_per_minute}/minute")
async def execute_query(
    request: Request,  # Required for rate limiter
    query_request: QueryRequest,
    background_tasks: BackgroundTasks,
    current_user: RateLimitedUser,  # JWT or API key with rate limiting
    scoped_user: User = Depends(require_scope("query")),  # Scope check
    db: AsyncSession = Depends(get_db),
) -> QueryResponse:
    """
    Execute a natural language GIS query.
    """
    orchestrator = get_orchestrator()
    history_service = get_query_history_service()

    response = await orchestrator.execute(
        natural_query=query_request.query,
        db=db,
        session_id=str(query_request.session_id) if query_request.session_id else None,
        user_id=current_user.id,
    )

    # Background task for usage tracking
    background_tasks.add_task(
        track_api_key_usage,
        db=db,
        user=current_user,
        endpoint="POST /api/v1/query",
        is_error=not response.success,
    )

    return response
```

**Explanation**: Uses dependency injection for auth (`RateLimitedUser`), scope checking (`require_scope`), rate limiting via decorator, and background tasks for non-blocking operations.

**Example 2: Paginated List Endpoint with Query Parameters**

```python
# From: backend/app/api/routes/query.py:90-122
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
```

**Explanation**: Uses `Query()` for validated query parameters with defaults and constraints. `CurrentUser` is simpler auth without rate limiting.

**Example 3: DELETE Endpoint with 204 Response**

```python
# From: backend/app/api/routes/query.py:125-152
@router.delete("/query/history/{query_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_query_history(
    query_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> None:
    """
    Delete a specific query from history.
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
```

**Explanation**: Returns 204 No Content on success. Path parameter `query_id` is a UUID. Raises 404 if resource doesn't exist or isn't owned by user.

**Example 4: Auth Dependency Types**

```python
# From: backend/app/api/deps.py:87-89
# Type aliases for clean endpoint signatures
CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_current_user_optional)]
RateLimitedUser = Annotated[User, Depends(check_api_key_rate_limit)]
```

**Usage patterns**:
- `CurrentUser`: Requires valid JWT, returns 401 if missing
- `OptionalUser`: Allows anonymous access, returns `None` if no token
- `RateLimitedUser`: Like `CurrentUser` but also enforces API key rate limits

## Quality Checklist

- [ ] Endpoint uses Pydantic models for request/response (from `schemas/`)
- [ ] Auth dependency uses appropriate type (`CurrentUser`, `RateLimitedUser`)
- [ ] Rate limiting applied on public-facing endpoints
- [ ] Error handling raises `HTTPException` with proper status codes
- [ ] Route registered in `main.py` via `app.include_router()`
- [ ] Background tasks used for non-blocking operations

## Common Mistakes

- **Business logic in route handler**: Routes should be thin → Delegate to services (`backend/app/api/routes/query.py:54-62`)
- **Missing `response_model`**: Loses validation/docs → Always specify `response_model=` parameter
- **Using `Depends(service_class())` directly**: Creates new instance per request → Use singleton getters (`get_orchestrator()`)
- **Forgetting `Request` parameter**: Rate limiter fails without it → Include `request: Request` when using `@limiter.limit()`

## Validation

- [ ] Endpoint appears in `/docs` OpenAPI spec
- [ ] Request validation rejects invalid input (test with wrong types)
- [ ] Response matches Pydantic model schema
- [ ] 401 returned when auth is missing
- [ ] Rate limiting returns 429 when exceeded

## Related Skills

- [implementing-service-layer](../backend/implementing-service-layer.md) - For business logic
- [writing-pydantic-schemas](../backend/writing-pydantic-schemas.md) - For request/response schemas
- [writing-api-tests](../testing/writing-api-tests.md) - For endpoint testing
