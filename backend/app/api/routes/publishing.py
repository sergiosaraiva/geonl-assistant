"""
Publishing API endpoints - Publish and manage public maps.

Provides endpoints for:
- Publishing maps with custom URL slugs
- Managing published maps
- Public map access
- Embed code generation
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
from app.schemas.collaboration import (
    PublishedMapDetail,
    PublishedMapInfo,
    PublishedMapListResponse,
    PublishMapRequest,
    PublishMapResponse,
    UnpublishMapResponse,
    UpdatePublishedMapRequest,
)
from app.services.collaboration import (
    PublishedMapNotFoundError,
    SlugAlreadyExistsError,
    get_publishing_service,
)
from app.services.collaboration.publishing_service import PublishingAccessDeniedError

logger = logging.getLogger(__name__)

# Rate limiter for publishing endpoints
limiter = Limiter(key_func=get_remote_address)

router = APIRouter()


def _get_base_url() -> str:
    """Get the base URL for published maps."""
    return getattr(settings, 'public_url', 'http://localhost:3000')


# =============================================================================
# Publishing Endpoints
# =============================================================================


@router.post("/publish", response_model=PublishMapResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
async def publish_map(
    request: Request,
    publish_data: PublishMapRequest,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("publish:write")),
    db: AsyncSession = Depends(get_db),
) -> PublishMapResponse:
    """
    Publish a map with a custom URL.

    Creates a public page accessible at /map/{slug}.
    Optionally provide a custom slug (must be unique).
    """
    publishing_service = get_publishing_service()

    try:
        published_map = await publishing_service.publish_map(
            db=db,
            creator_id=current_user.id,
            title=publish_data.title,
            description=publish_data.description,
            workspace_id=publish_data.workspace_id,
            config=publish_data.config.model_dump(),
            is_public=publish_data.is_public,
            custom_slug=publish_data.custom_slug,
        )
        await db.commit()

        base_url = _get_base_url()
        public_url = publishing_service.get_public_url(published_map, base_url)
        embed_code = publishing_service.get_embed_code(published_map, base_url)

        return PublishMapResponse(
            success=True,
            map=PublishedMapDetail(
                id=published_map.id,
                workspace_id=published_map.workspace_id,
                title=published_map.title,
                description=published_map.description,
                slug=published_map.slug,
                is_public=published_map.is_public,
                view_count=published_map.view_count,
                created_by=published_map.created_by,
                created_by_username=current_user.username,
                created_at=published_map.created_at,
                updated_at=published_map.updated_at,
                config=published_map.config,
                embed_code=embed_code,
            ),
            public_url=public_url,
        )

    except SlugAlreadyExistsError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error_code": "SLUG_ALREADY_EXISTS",
                "message": f"Slug '{e.slug}' is already taken",
                "slug": e.slug,
            },
        ) from None
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from None


@router.get("/publish/{slug}", response_model=PublishedMapDetail)
@limiter.limit("100/minute")
async def get_published_map(
    request: Request,
    slug: str,
    current_user: OptionalUser = None,
    db: AsyncSession = Depends(get_db),
) -> PublishedMapDetail:
    """
    Get a published map by its slug.

    This is a public endpoint for viewing published maps.
    Non-public maps are only accessible to the creator.
    """
    publishing_service = get_publishing_service()

    try:
        published_map = await publishing_service.get_map_by_slug(db, slug)

        # Check access for non-public maps
        if not published_map.is_public:
            if not current_user or current_user.id != published_map.created_by:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Map not found",
                )

        # Increment view count (only for public views)
        if current_user is None or current_user.id != published_map.created_by:
            await publishing_service.increment_view_count(db, published_map)
            await db.commit()

        base_url = _get_base_url()
        creator_username = await publishing_service.get_creator_username(db, published_map)
        embed_code = publishing_service.get_embed_code(published_map, base_url)

        return PublishedMapDetail(
            id=published_map.id,
            workspace_id=published_map.workspace_id,
            title=published_map.title,
            description=published_map.description,
            slug=published_map.slug,
            is_public=published_map.is_public,
            view_count=published_map.view_count,
            created_by=published_map.created_by,
            created_by_username=creator_username,
            created_at=published_map.created_at,
            updated_at=published_map.updated_at,
            config=published_map.config,
            embed_code=embed_code,
        )

    except PublishedMapNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Map not found",
        ) from None


@router.put("/publish/{slug}", response_model=PublishMapResponse)
@limiter.limit("20/minute")
async def update_published_map(
    request: Request,
    slug: str,
    update_data: UpdatePublishedMapRequest,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("publish:write")),
    db: AsyncSession = Depends(get_db),
) -> PublishMapResponse:
    """
    Update a published map.

    Only the map creator can update it.
    """
    publishing_service = get_publishing_service()

    try:
        config = update_data.config.model_dump() if update_data.config else None

        published_map = await publishing_service.update_map(
            db=db,
            slug=slug,
            user_id=current_user.id,
            title=update_data.title,
            description=update_data.description,
            config=config,
            is_public=update_data.is_public,
        )
        await db.commit()

        base_url = _get_base_url()
        public_url = publishing_service.get_public_url(published_map, base_url)
        embed_code = publishing_service.get_embed_code(published_map, base_url)

        return PublishMapResponse(
            success=True,
            map=PublishedMapDetail(
                id=published_map.id,
                workspace_id=published_map.workspace_id,
                title=published_map.title,
                description=published_map.description,
                slug=published_map.slug,
                is_public=published_map.is_public,
                view_count=published_map.view_count,
                created_by=published_map.created_by,
                created_by_username=current_user.username,
                created_at=published_map.created_at,
                updated_at=published_map.updated_at,
                config=published_map.config,
                embed_code=embed_code,
            ),
            public_url=public_url,
        )

    except PublishedMapNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Map not found",
        ) from None
    except PublishingAccessDeniedError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to edit this map",
        ) from None


@router.delete("/publish/{slug}", response_model=UnpublishMapResponse)
@limiter.limit("10/minute")
async def unpublish_map(
    request: Request,
    slug: str,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("publish:write")),
    db: AsyncSession = Depends(get_db),
) -> UnpublishMapResponse:
    """
    Unpublish (delete) a map.

    Only the map creator can unpublish it.
    """
    publishing_service = get_publishing_service()

    try:
        await publishing_service.unpublish_map(db, slug, current_user.id)
        await db.commit()

        return UnpublishMapResponse(
            success=True,
            message="Map unpublished successfully",
        )

    except PublishedMapNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Map not found",
        ) from None
    except PublishingAccessDeniedError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to unpublish this map",
        ) from None


# =============================================================================
# Listing Endpoints
# =============================================================================


@router.get("/publish", response_model=PublishedMapListResponse)
@limiter.limit("60/minute")
async def list_public_maps(
    request: Request,
    db: AsyncSession = Depends(get_db),
    search: Annotated[str | None, Query(description="Search in title and description")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PublishedMapListResponse:
    """
    List publicly visible maps.

    This is a public endpoint for browsing the map gallery.
    """
    publishing_service = get_publishing_service()

    maps, total = await publishing_service.list_public_maps(
        db=db,
        search=search,
        limit=limit,
        offset=offset,
    )

    map_infos = []
    for published_map in maps:
        creator_username = await publishing_service.get_creator_username(db, published_map)
        map_infos.append(
            PublishedMapInfo(
                id=published_map.id,
                workspace_id=published_map.workspace_id,
                title=published_map.title,
                description=published_map.description,
                slug=published_map.slug,
                is_public=published_map.is_public,
                view_count=published_map.view_count,
                created_by=published_map.created_by,
                created_by_username=creator_username,
                created_at=published_map.created_at,
                updated_at=published_map.updated_at,
            )
        )

    return PublishedMapListResponse(maps=map_infos, total=total)


@router.get("/publish/user/list", response_model=PublishedMapListResponse)
@limiter.limit("30/minute")
async def list_user_maps(
    request: Request,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("publish:read")),
    db: AsyncSession = Depends(get_db),
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PublishedMapListResponse:
    """
    List maps published by the current user.
    """
    publishing_service = get_publishing_service()

    maps, total = await publishing_service.list_user_maps(
        db=db,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )

    map_infos = []
    for published_map in maps:
        map_infos.append(
            PublishedMapInfo(
                id=published_map.id,
                workspace_id=published_map.workspace_id,
                title=published_map.title,
                description=published_map.description,
                slug=published_map.slug,
                is_public=published_map.is_public,
                view_count=published_map.view_count,
                created_by=published_map.created_by,
                created_by_username=current_user.username,
                created_at=published_map.created_at,
                updated_at=published_map.updated_at,
            )
        )

    return PublishedMapListResponse(maps=map_infos, total=total)


# =============================================================================
# Embed Endpoint
# =============================================================================


@router.get("/embed/map/{slug}")
@limiter.limit("200/minute")
async def get_map_embed(
    request: Request,
    slug: str,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """
    Get map configuration for embedding.

    This is a public endpoint designed for iframe embeds.
    Returns minimal data needed for rendering the map.
    """
    publishing_service = get_publishing_service()

    try:
        published_map = await publishing_service.get_map_by_slug(db, slug)

        # Only public maps can be embedded
        if not published_map.is_public:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Map not found",
            )

        # Increment view count
        await publishing_service.increment_view_count(db, published_map)
        await db.commit()

        return {
            "title": published_map.title,
            "config": published_map.config,
            "embed": True,
        }

    except PublishedMapNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Map not found",
        ) from None
