"""
Observatory API endpoints - Browse and access curated geospatial datasets.

Provides endpoints for:
- Browsing the dataset catalog
- Searching and filtering datasets
- Enabling/disabling datasets for queries
- Previewing dataset data
"""
import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUserOrAPIKey, OptionalUser, require_scope
from app.core.database import get_db
from app.models.user import User
from app.schemas.observatory import (
    BoundsSchema,
    ColumnDefinition,
    DatasetCatalogResponse,
    DatasetDetail,
    DatasetPreviewResponse,
    DatasetSummary,
    DatasetTier,
    DisableDatasetResponse,
    EnableDatasetResponse,
    EnabledDatasetInfo,
    EnabledDatasetsResponse,
)
from app.services.observatory import (
    CatalogServiceError,
    DatasetNotFoundError,
    MaxDatasetsExceededError,
    TierAccessDeniedError,
    get_catalog_service,
    get_data_service,
)
from app.services.observatory.data_service import (
    DatasetAccessDeniedError,
    InvalidBBoxError,
    QueryExecutionError,
)

logger = logging.getLogger(__name__)

# Rate limiter for observatory endpoints
limiter = Limiter(key_func=get_remote_address)

router = APIRouter()


# =============================================================================
# Catalog Endpoints (public browsing)
# =============================================================================


@router.get("/observatory/datasets", response_model=DatasetCatalogResponse)
@limiter.limit("100/minute")
async def list_datasets(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: OptionalUser = None,
    category: Annotated[str | None, Query(description="Filter by category")] = None,
    tier: Annotated[str | None, Query(description="Filter by tier (free, pro, enterprise)")] = None,
    geometry_type: Annotated[str | None, Query(description="Filter by geometry type")] = None,
    tags: Annotated[list[str] | None, Query(description="Filter by tags (any match)")] = None,
    search: Annotated[str | None, Query(description="Search in name, description, tags")] = None,
    limit: Annotated[int, Query(ge=1, le=100, description="Maximum results")] = 50,
    offset: Annotated[int, Query(ge=0, description="Offset for pagination")] = 0,
) -> DatasetCatalogResponse:
    """
    List available observatory datasets.

    Browse the catalog of curated geospatial datasets. Results can be filtered
    by category, tier, geometry type, tags, and search terms.

    Free tier users will see all datasets but can only enable free datasets.
    """
    catalog_service = get_catalog_service()

    user_id = current_user.id if current_user else None

    datasets, total = await catalog_service.list_datasets(
        db=db,
        user_id=user_id,
        category=category,
        tier=tier,
        geometry_type=geometry_type,
        tags=tags,
        search=search,
        limit=limit,
        offset=offset,
        include_premium=True,  # Show all datasets
    )

    # Convert to summaries
    summaries = [
        DatasetSummary(
            id=ds.id,
            name=ds.name,
            slug=ds.slug,
            description=ds.description,
            category=ds.category,
            tier=ds.tier,
            geometry_type=ds.geometry_type,
            row_count=ds.row_count,
            source=ds.source,
            tags=ds.tags,
            last_updated=ds.last_updated,
        )
        for ds in datasets
    ]

    # Get categories and tiers for filters
    categories = await catalog_service.get_categories(db)
    tiers = await catalog_service.get_tiers(db)

    return DatasetCatalogResponse(
        datasets=summaries,
        total=total,
        categories=categories,
        tiers=tiers,
    )


@router.get("/observatory/datasets/{slug}", response_model=DatasetDetail)
@limiter.limit("100/minute")
async def get_dataset_detail(
    request: Request,
    slug: str,
    db: AsyncSession = Depends(get_db),
    current_user: OptionalUser = None,
) -> DatasetDetail:
    """
    Get detailed information about a specific dataset.

    Returns full metadata including schema, sample data, and whether
    the dataset is enabled for the current user.
    """
    catalog_service = get_catalog_service()

    try:
        dataset = await catalog_service.get_dataset(db, slug=slug)
    except DatasetNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{slug}' not found",
        ) from None

    # Check if enabled for current user
    is_enabled = False
    if current_user:
        is_enabled = await catalog_service.is_dataset_enabled(
            db, current_user.id, dataset.id
        )

    # Convert schema to ColumnDefinition
    columns = [
        ColumnDefinition(**col) if isinstance(col, dict) else col
        for col in (dataset.schema or [])
    ]

    # Convert bounds from bbox geometry if available
    bounds = None
    # Note: bbox is stored as geometry, would need ST_XMin/etc to extract
    # For now, we'll leave bounds as None unless sample_data contains it

    return DatasetDetail(
        id=dataset.id,
        name=dataset.name,
        slug=dataset.slug,
        description=dataset.description,
        category=dataset.category,
        tier=dataset.tier,
        geometry_type=dataset.geometry_type,
        row_count=dataset.row_count,
        source=dataset.source,
        source_url=dataset.source_url,
        license=dataset.license,
        update_frequency=dataset.update_frequency,
        last_updated=dataset.last_updated,
        column_schema=columns,
        tags=dataset.tags,
        bounds=bounds,
        sample_data=dataset.sample_data,
        table_name=dataset.get_table_name(),
        is_enabled=is_enabled,
        created_at=dataset.created_at,
    )


# =============================================================================
# User Access Management Endpoints
# =============================================================================


@router.post("/observatory/datasets/{slug}/enable", response_model=EnableDatasetResponse)
@limiter.limit("10/minute")
async def enable_dataset(
    request: Request,
    slug: str,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("observatory:write")),
    db: AsyncSession = Depends(get_db),
) -> EnableDatasetResponse:
    """
    Enable a dataset for the current user.

    Once enabled, the dataset will be available for natural language queries
    and will be included in the SQL validator's table allowlist.

    Free tier users can only enable free datasets.
    """
    catalog_service = get_catalog_service()

    try:
        dataset = await catalog_service.enable_dataset(db, current_user.id, slug=slug)
        await db.commit()

        return EnableDatasetResponse(
            success=True,
            dataset=EnabledDatasetInfo(
                id=dataset.id,
                name=dataset.name,
                slug=dataset.slug,
                category=dataset.category,
                tier=dataset.tier,
                geometry_type=dataset.geometry_type,
                row_count=dataset.row_count,
                table_name=dataset.get_table_name(),
                enabled_at=dataset.created_at,  # Will be updated with actual enabled_at
            ),
            message=f"Dataset '{dataset.name}' enabled successfully",
        )

    except DatasetNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{slug}' not found",
        ) from None
    except TierAccessDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "message": str(e),
                "required_tier": e.required_tier,
                "upgrade_required": True,
            },
        ) from None
    except MaxDatasetsExceededError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "message": str(e),
                "max_allowed": e.max_allowed,
                "upgrade_required": True,
            },
        ) from None


@router.delete("/observatory/datasets/{slug}/disable", response_model=DisableDatasetResponse)
@limiter.limit("10/minute")
async def disable_dataset(
    request: Request,
    slug: str,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("observatory:write")),
    db: AsyncSession = Depends(get_db),
) -> DisableDatasetResponse:
    """
    Disable a dataset for the current user.

    The dataset will no longer be available for queries.
    """
    catalog_service = get_catalog_service()

    try:
        await catalog_service.disable_dataset(db, current_user.id, slug=slug)
        await db.commit()

        return DisableDatasetResponse(
            success=True,
            message="Dataset disabled successfully",
        )

    except DatasetNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{slug}' not found",
        ) from None


@router.get("/observatory/enabled", response_model=EnabledDatasetsResponse)
@limiter.limit("60/minute")
async def list_enabled_datasets(
    request: Request,
    current_user: CurrentUserOrAPIKey,
    scoped_user: User = Depends(require_scope("observatory:read")),
    db: AsyncSession = Depends(get_db),
) -> EnabledDatasetsResponse:
    """
    List all datasets enabled by the current user.

    Returns datasets that are currently available for querying.
    """
    catalog_service = get_catalog_service()

    enabled = await catalog_service.get_enabled_datasets(db, current_user.id)

    datasets = [
        EnabledDatasetInfo(
            id=dataset.id,
            name=dataset.name,
            slug=dataset.slug,
            category=dataset.category,
            tier=dataset.tier,
            geometry_type=dataset.geometry_type,
            row_count=dataset.row_count,
            table_name=dataset.get_table_name(),
            enabled_at=access.enabled_at,
        )
        for dataset, access in enabled
    ]

    return EnabledDatasetsResponse(
        datasets=datasets,
        total=len(datasets),
    )


# =============================================================================
# Data Preview Endpoints
# =============================================================================


@router.get("/observatory/datasets/{slug}/preview", response_model=DatasetPreviewResponse)
@limiter.limit("30/minute")
async def preview_dataset(
    request: Request,
    slug: str,
    current_user: CurrentUserOrAPIKey,
    scoped_user: User = Depends(require_scope("observatory:read")),
    db: AsyncSession = Depends(get_db),
    bbox: Annotated[
        str | None,
        Query(
            description="Bounding box filter (minx,miny,maxx,maxy)",
            pattern=r"^-?\d+\.?\d*,-?\d+\.?\d*,-?\d+\.?\d*,-?\d+\.?\d*$",
        ),
    ] = None,
    limit: Annotated[int, Query(ge=1, le=1000, description="Maximum features")] = 100,
) -> DatasetPreviewResponse:
    """
    Preview data from an enabled dataset.

    Returns GeoJSON features from the dataset. Optionally filter by
    bounding box to preview data in a specific area.

    User must have the dataset enabled to preview.
    """
    catalog_service = get_catalog_service()
    data_service = get_data_service()

    # Get dataset ID from slug
    try:
        dataset = await catalog_service.get_dataset(db, slug=slug)
    except DatasetNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{slug}' not found",
        ) from None

    # Query data
    try:
        result = await data_service.get_preview(
            db=db,
            user_id=current_user.id,
            dataset_id=dataset.id,
            bbox=bbox,
            limit=limit,
        )

        return DatasetPreviewResponse(
            dataset_id=dataset.id,
            dataset_name=dataset.name,
            features=result["features"],
            total_in_bbox=result["total_in_bbox"],
            returned=result["returned"],
        )

    except DatasetAccessDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        ) from None
    except InvalidBBoxError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from None
    except QueryExecutionError as e:
        logger.error(f"Query execution error for dataset {slug}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to query dataset",
        ) from None


@router.get("/observatory/datasets/{slug}/sample")
@limiter.limit("60/minute")
async def get_sample_data(
    request: Request,
    slug: str,
    db: AsyncSession = Depends(get_db),
    limit: Annotated[int, Query(ge=1, le=10, description="Maximum features")] = 5,
) -> dict:
    """
    Get sample data from a dataset for catalog preview.

    This endpoint does not require authentication and returns a small
    sample of data for preview in the catalog UI.
    """
    catalog_service = get_catalog_service()
    data_service = get_data_service()

    # Get dataset
    try:
        dataset = await catalog_service.get_dataset(db, slug=slug)
    except DatasetNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{slug}' not found",
        ) from None

    # Get sample (no auth required)
    sample = await data_service.get_sample_data(db, dataset.id, limit=limit)

    return {
        "dataset_id": str(dataset.id),
        "dataset_name": dataset.name,
        "features": sample,
    }


# =============================================================================
# Categories and Metadata
# =============================================================================


@router.get("/observatory/categories")
@limiter.limit("100/minute")
async def list_categories(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Get all available dataset categories.
    """
    catalog_service = get_catalog_service()
    categories = await catalog_service.get_categories(db)
    return {"categories": categories}


@router.get("/observatory/tiers")
@limiter.limit("100/minute")
async def list_tiers(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Get all available dataset tiers.
    """
    catalog_service = get_catalog_service()
    tiers = await catalog_service.get_tiers(db)
    return {"tiers": tiers}
