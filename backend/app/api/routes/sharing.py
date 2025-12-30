"""
Sharing API endpoints - Create and access share links.

Provides endpoints for:
- Creating share links with various visibility options
- Password-protected shares
- Expiring share links
- Accessing shared content
"""
import logging
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUserOrAPIKey, OptionalUser, require_scope
from app.core.config import settings
from app.core.database import get_db
from app.models.collaboration import ContentType, ShareVisibility
from app.schemas.collaboration import (
    CreateShareLinkRequest,
    CreateShareLinkResponse,
    RevokeShareLinkResponse,
    SharedContentResponse,
    ShareLinkInfo,
    ShareVisibility as ShareVisibilitySchema,
    VerifySharePasswordRequest,
)
from app.services.collaboration import (
    ShareExpiredError,
    ShareNotFoundError,
    SharePasswordInvalidError,
    SharePasswordRequiredError,
    get_sharing_service,
)

logger = logging.getLogger(__name__)

# Rate limiter for sharing endpoints
limiter = Limiter(key_func=get_remote_address)

router = APIRouter()


def _get_base_url() -> str:
    """Get the base URL for share links."""
    # In production, this should be configured via settings
    return getattr(settings, 'public_url', 'http://localhost:3000')


# =============================================================================
# Share Link Management
# =============================================================================


@router.post("/share", response_model=CreateShareLinkResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("20/minute")
async def create_share_link(
    request: Request,
    share_data: CreateShareLinkRequest,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("share:write")),
    db: AsyncSession = Depends(get_db),
) -> CreateShareLinkResponse:
    """
    Create a share link for content.

    Supports various visibility levels:
    - private: Only the creator
    - workspace: All workspace members
    - link: Anyone with the link
    - public: Publicly discoverable

    Optional features:
    - Password protection
    - Link expiration (1-365 days)
    """
    sharing_service = get_sharing_service()

    share = await sharing_service.create_share_link(
        db=db,
        creator_id=current_user.id,
        content_type=share_data.content_type,
        content_id=share_data.content_id,
        workspace_id=share_data.workspace_id,
        visibility=share_data.visibility,
        password=share_data.password,
        expires_in_days=share_data.expires_in_days,
    )
    await db.commit()

    base_url = _get_base_url()
    full_url = f"{base_url}/shared/{share.share_token}"

    return CreateShareLinkResponse(
        success=True,
        share_link=ShareLinkInfo(
            id=share.id,
            share_token=share.share_token,
            content_type=share_data.content_type,
            content_id=share.content_id,
            visibility=ShareVisibilitySchema(share.visibility),
            has_password=share.password_hash is not None,
            expires_at=share.expires_at,
            view_count=share.view_count,
            created_at=share.created_at,
            created_by_username=current_user.username,
        ),
        full_url=full_url,
    )


@router.get("/share/{token}")
@limiter.limit("60/minute")
async def get_shared_content(
    request: Request,
    token: str,
    current_user: OptionalUser = None,
    db: AsyncSession = Depends(get_db),
    password: Annotated[str | None, Query(description="Password for protected shares")] = None,
) -> SharedContentResponse:
    """
    Access shared content via share token.

    This is a public endpoint - authentication is optional.
    Password-protected shares require the password parameter.

    Returns the content data which can be:
    - Query results (GeoJSON + metadata)
    - Workflow results
    - Layer data
    - Map configuration
    """
    sharing_service = get_sharing_service()

    try:
        user_id = current_user.id if current_user else None

        share = await sharing_service.validate_share_access(
            db=db,
            token=token,
            password=password,
            user_id=user_id,
        )

        # Increment view count
        await sharing_service.increment_view_count(db, share)
        await db.commit()

        # Get creator username
        creator_username = await sharing_service.get_creator_username(db, share)

        # Fetch the actual content based on type
        content_data = await _fetch_shared_content(
            db=db,
            content_type=ContentType(share.content_type),
            content_id=share.content_id,
        )

        return SharedContentResponse(
            content_type=ContentType(share.content_type),
            content_id=share.content_id,
            content_data=content_data,
            visibility=ShareVisibilitySchema(share.visibility),
            created_by=creator_username,
            created_at=share.created_at,
        )

    except ShareNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Share link not found",
        ) from None
    except ShareExpiredError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This share link has expired",
        ) from None
    except SharePasswordRequiredError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": "SHARE_PASSWORD_REQUIRED",
                "message": "Password required to access this share",
            },
        ) from None
    except SharePasswordInvalidError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": "SHARE_PASSWORD_INVALID",
                "message": "Incorrect password",
            },
        ) from None


@router.post("/share/{token}/verify")
@limiter.limit("10/minute")
async def verify_share_password(
    request: Request,
    token: str,
    password_data: VerifySharePasswordRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """
    Verify a password for a protected share.

    This endpoint allows checking if a password is correct
    without fetching the content.
    """
    sharing_service = get_sharing_service()

    try:
        share = await sharing_service.validate_share_access(
            db=db,
            token=token,
            password=password_data.password,
        )

        return {
            "valid": True,
            "content_type": share.content_type,
        }

    except ShareNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Share link not found",
        ) from None
    except ShareExpiredError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This share link has expired",
        ) from None
    except SharePasswordRequiredError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Password required",
        ) from None
    except SharePasswordInvalidError:
        return {
            "valid": False,
            "message": "Incorrect password",
        }


@router.delete("/share/{token}", response_model=RevokeShareLinkResponse)
@limiter.limit("20/minute")
async def revoke_share_link(
    request: Request,
    token: str,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("share:write")),
    db: AsyncSession = Depends(get_db),
) -> RevokeShareLinkResponse:
    """
    Revoke a share link.

    Only the creator can revoke their share links.
    """
    sharing_service = get_sharing_service()

    try:
        await sharing_service.revoke_share(db, token, current_user.id)
        await db.commit()

        return RevokeShareLinkResponse(
            success=True,
            message="Share link revoked successfully",
        )

    except ShareNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Share link not found",
        ) from None


@router.get("/share/user/list")
@limiter.limit("30/minute")
async def list_user_shares(
    request: Request,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("share:read")),
    db: AsyncSession = Depends(get_db),
    content_type: Annotated[ContentType | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    """
    List share links created by the current user.

    Optionally filter by content type.
    """
    sharing_service = get_sharing_service()

    shares, total = await sharing_service.list_user_shares(
        db=db,
        user_id=current_user.id,
        content_type=content_type,
        limit=limit,
        offset=offset,
    )

    share_links = []
    for share in shares:
        share_links.append(
            ShareLinkInfo(
                id=share.id,
                share_token=share.share_token,
                content_type=ContentType(share.content_type),
                content_id=share.content_id,
                visibility=ShareVisibilitySchema(share.visibility),
                has_password=share.password_hash is not None,
                expires_at=share.expires_at,
                view_count=share.view_count,
                created_at=share.created_at,
                created_by_username=current_user.username,
            )
        )

    return {
        "shares": share_links,
        "total": total,
    }


# =============================================================================
# Helper Functions
# =============================================================================


async def _fetch_shared_content(
    db: AsyncSession,
    content_type: ContentType,
    content_id: UUID,
) -> dict[str, Any]:
    """
    Fetch the actual content data based on type.

    This is a placeholder that should be extended to fetch
    actual content from the appropriate tables.
    """
    # For now, return a placeholder structure
    # In a real implementation, this would query:
    # - QueryHistory for queries
    # - Workflow for workflows
    # - UserLayer for layers
    # - PublishedMap config for maps

    if content_type == ContentType.QUERY:
        # Fetch from query_history
        from app.models.query_history import QueryHistory
        query_record = await db.get(QueryHistory, content_id)
        if query_record:
            return {
                "query": query_record.query,
                "result": query_record.result,
                "explanation": query_record.explanation,
                "created_at": query_record.created_at.isoformat() if query_record.created_at else None,
            }

    elif content_type == ContentType.WORKFLOW:
        # Fetch from workflows
        from app.models.workflow import Workflow
        workflow = await db.get(Workflow, content_id)
        if workflow:
            return {
                "goal": workflow.goal,
                "status": workflow.status,
                "plan": workflow.plan,
                "results": workflow.results,
                "created_at": workflow.created_at.isoformat() if workflow.created_at else None,
            }

    elif content_type == ContentType.LAYER:
        # Fetch from user_layers
        from app.models.layers import UserLayer
        layer = await db.get(UserLayer, content_id)
        if layer:
            return {
                "name": layer.name,
                "description": layer.description,
                "geometry_type": layer.geometry_type,
                "feature_count": layer.feature_count,
                "table_name": layer.table_name,
                "created_at": layer.created_at.isoformat() if layer.created_at else None,
            }

    elif content_type == ContentType.MAP:
        # Fetch from published_maps
        from app.models.collaboration import PublishedMap
        published_map = await db.get(PublishedMap, content_id)
        if published_map:
            return {
                "title": published_map.title,
                "description": published_map.description,
                "config": published_map.config,
                "slug": published_map.slug,
                "created_at": published_map.created_at.isoformat() if published_map.created_at else None,
            }

    # Content not found or unsupported type
    return {
        "error": "Content not found",
        "content_type": content_type.value,
        "content_id": str(content_id),
    }
