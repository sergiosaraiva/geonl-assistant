"""
API routes for developer API key management.
"""
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser
from app.core.database import get_db
from app.schemas.api_key import (
    AVAILABLE_SCOPES,
    APIKeyCreatedResponse,
    APIKeyListResponse,
    APIKeyResponse,
    APIKeyUsageResponse,
    CreateAPIKeyRequest,
    UpdateAPIKeyRequest,
)
from app.services.api_key_service import (
    APIKeyInvalidScopesError,
    APIKeyLimitError,
    APIKeyNotFoundError,
    get_api_key_service,
)

router = APIRouter()


@router.get("/scopes", response_model=dict[str, str])
async def list_available_scopes() -> dict[str, str]:
    """List all available API scopes and their descriptions."""
    return AVAILABLE_SCOPES


@router.post(
    "/keys",
    response_model=APIKeyCreatedResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_api_key(
    request: CreateAPIKeyRequest,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> APIKeyCreatedResponse:
    """
    Create a new API key.

    **Important**: The full API key is only shown once in this response.
    Store it securely - it cannot be retrieved again.
    """
    service = get_api_key_service()

    try:
        # TODO: Get actual user tier from subscription
        user_tier = "pro"  # Placeholder

        api_key, full_key = await service.create_key(
            db, current_user.id, request, user_tier
        )
        await db.commit()

        return APIKeyCreatedResponse(
            id=api_key.id,
            name=api_key.name,
            key=full_key,
            key_prefix=api_key.key_prefix,
            scopes=api_key.scopes,
            rate_limit_per_minute=api_key.rate_limit_per_minute,
            expires_at=api_key.expires_at,
            created_at=api_key.created_at,
        )

    except APIKeyInvalidScopesError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from None

    except APIKeyLimitError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        ) from None


@router.get("/keys", response_model=APIKeyListResponse)
async def list_api_keys(
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> APIKeyListResponse:
    """List all API keys for the current user."""
    service = get_api_key_service()
    keys = await service.list_keys(db, current_user.id)

    return APIKeyListResponse(
        keys=[APIKeyResponse.model_validate(k) for k in keys],
        total=len(keys),
    )


@router.get("/keys/{key_id}", response_model=APIKeyResponse)
async def get_api_key(
    key_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> APIKeyResponse:
    """Get details of a specific API key."""
    service = get_api_key_service()

    try:
        key = await service.get_key(db, key_id, current_user.id)
        return APIKeyResponse.model_validate(key)
    except APIKeyNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API key not found",
        ) from None


@router.patch("/keys/{key_id}", response_model=APIKeyResponse)
async def update_api_key(
    key_id: UUID,
    request: UpdateAPIKeyRequest,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> APIKeyResponse:
    """Update an API key (name or active status)."""
    service = get_api_key_service()

    try:
        key = await service.update_key(db, key_id, current_user.id, request)
        await db.commit()
        return APIKeyResponse.model_validate(key)
    except APIKeyNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API key not found",
        ) from None


@router.delete("/keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_api_key(
    key_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> None:
    """
    Delete (revoke) an API key.

    This action is permanent and cannot be undone.
    """
    service = get_api_key_service()

    try:
        await service.delete_key(db, key_id, current_user.id)
        await db.commit()
    except APIKeyNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API key not found",
        ) from None


@router.get("/keys/{key_id}/usage", response_model=APIKeyUsageResponse)
async def get_api_key_usage(
    key_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    days: int = Query(default=30, ge=1, le=90),
) -> APIKeyUsageResponse:
    """Get usage statistics for a specific API key."""
    service = get_api_key_service()

    try:
        key = await service.get_key(db, key_id, current_user.id)
        summary = await service.get_usage(db, key_id, current_user.id, days)

        now = datetime.now(UTC)
        return APIKeyUsageResponse(
            api_key_id=key.id,
            api_key_name=key.name,
            period_start=now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days),
            period_end=now,
            summary=summary,
        )
    except APIKeyNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API key not found",
        ) from None


@router.get("/usage", response_model=APIKeyUsageResponse)
async def get_total_usage(
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    days: int = Query(default=30, ge=1, le=90),
) -> APIKeyUsageResponse:
    """Get aggregated usage across all API keys."""
    service = get_api_key_service()
    summary = await service.get_all_usage(db, current_user.id, days)

    now = datetime.now(UTC)
    return APIKeyUsageResponse(
        api_key_id=current_user.id,  # Use user ID as placeholder
        api_key_name="All Keys",
        period_start=now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days),
        period_end=now,
        summary=summary,
    )
