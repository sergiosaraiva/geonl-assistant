"""
Layers API endpoint - list available geographic layers, manage uploads, and public datasets.
"""
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from slowapi.util import get_remote_address
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUserOrAPIKey, RateLimitedUser, require_scope
from app.core.database import get_db
from app.core.tracing import get_correlation_id
from app.models.audit import AuditAction, AuditResourceType
from app.models.user import User
from app.schemas.layers import (
    BoundsSchema,
    ColumnSchema,
    DeleteLayerResponse,
    DisableDatasetResponse,
    EnableDatasetResponse,
    EnabledDatasetInfo,
    LayerConfirmRequest,
    LayerCreated,
    LayerListResponse,
    LayerPreview,
    PublicDatasetCatalogResponse,
    PublicDatasetSummary,
    QuotaInfo,
    UserLayerResponse,
    UserLayerSummary,
)
from app.services.audit import get_audit_service
from app.services.layers import (
    get_layer_service,
    get_quota_service,
    get_upload_service,
)
from app.services.layers.geo_parser import GeoParserError, UnsupportedFormatError
from app.services.layers.layer_service import LayerExistsError, LayerNotFoundError
from app.services.layers.quota_service import QuotaError
from app.services.layers.upload_service import FileTooLargeError, UploadError, UploadExpiredError

logger = logging.getLogger(__name__)

router = APIRouter()

# Available geographic layers (security allowlist)
LAYER_CONFIG = {
    "geo_parks": {
        "name": "Parks",
        "description": "Parks and recreational areas",
        "geometry_type": "MultiPolygon",
        "columns": ["name", "park_type", "area_acres", "city", "state"],
    },
    "geo_restaurants": {
        "name": "Restaurants",
        "description": "Restaurants and food establishments",
        "geometry_type": "Point",
        "columns": ["name", "cuisine", "rating", "price_range", "address", "city"],
    },
    "geo_hospitals": {
        "name": "Hospitals",
        "description": "Hospitals and medical facilities",
        "geometry_type": "Point",
        "columns": ["name", "hospital_type", "beds", "emergency_services", "address", "city"],
    },
    "geo_districts": {
        "name": "Districts",
        "description": "Administrative districts and neighborhoods",
        "geometry_type": "MultiPolygon",
        "columns": ["name", "district_type", "population", "city"],
    },
    "geo_flood_zones": {
        "name": "Flood Zones",
        "description": "FEMA flood zone designations",
        "geometry_type": "MultiPolygon",
        "columns": ["zone_id", "flood_zone", "zone_subtype", "risk_level"],
    },
}

# Pre-built SQL queries for each layer (security: no dynamic SQL)
_COUNT_QUERIES = {
    table: f"SELECT COUNT(*) FROM {table}"
    for table in LAYER_CONFIG
}

_SAMPLE_QUERIES = {
    table: f"SELECT {', '.join(config['columns'])} FROM {table} LIMIT 5"
    for table, config in LAYER_CONFIG.items()
}


# =============================================================================
# Public Dataset Endpoints (must come before /layers/{layer_id})
# =============================================================================


@router.get("/layers/public", response_model=PublicDatasetCatalogResponse)
async def list_public_datasets(
    db: AsyncSession = Depends(get_db),
    category: str | None = None,
) -> PublicDatasetCatalogResponse:
    """
    List available public datasets.

    Public datasets are pre-loaded geographic data that any user can enable
    for their queries.

    Args:
        category: Optional filter by category (demographics, infrastructure, etc.)

    Returns:
        PublicDatasetCatalogResponse with available datasets
    """
    layer_service = get_layer_service()

    datasets = await layer_service.get_public_datasets(db, category)

    summaries = [
        PublicDatasetSummary(
            id=ds.id,
            layer_name=ds.layer_name,
            display_name=ds.display_name,
            description=ds.description,
            category=ds.category,
            geometry_type=ds.geometry_type,
            feature_count=ds.feature_count,
            source_attribution=ds.source_attribution,
        )
        for ds in datasets
    ]

    # Get unique categories
    categories = list({ds.category for ds in datasets if ds.category})

    return PublicDatasetCatalogResponse(
        datasets=summaries,
        categories=sorted(categories),
    )


@router.post("/layers/public/{dataset_id}/enable", response_model=EnableDatasetResponse)
async def enable_public_dataset(
    dataset_id: UUID,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("layers:write")),
    db: AsyncSession = Depends(get_db),
) -> EnableDatasetResponse:
    """
    Enable a public dataset for the current user.

    Once enabled, the dataset will be available for natural language queries.

    Args:
        dataset_id: The public dataset UUID to enable

    Returns:
        EnableDatasetResponse with enabled dataset info
    """
    layer_service = get_layer_service()

    try:
        dataset = await layer_service.enable_dataset(db, current_user.id, dataset_id)
        await db.commit()

        return EnableDatasetResponse(
            success=True,
            dataset=EnabledDatasetInfo(
                id=dataset.id,
                layer_name=dataset.layer_name,
                display_name=dataset.display_name,
                category=dataset.category,
                geometry_type=dataset.geometry_type,
                feature_count=dataset.feature_count,
                enabled_at=dataset.created_at,
            ),
            message=f"Dataset '{dataset.display_name}' enabled successfully",
        )

    except LayerNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found",
        ) from None


@router.delete("/layers/public/{dataset_id}/disable", response_model=DisableDatasetResponse)
async def disable_public_dataset(
    dataset_id: UUID,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("layers:write")),
    db: AsyncSession = Depends(get_db),
) -> DisableDatasetResponse:
    """
    Disable a public dataset for the current user.

    The dataset will no longer be available for queries.

    Args:
        dataset_id: The public dataset UUID to disable

    Returns:
        DisableDatasetResponse confirming the action
    """
    layer_service = get_layer_service()

    await layer_service.disable_dataset(db, current_user.id, dataset_id)
    await db.commit()

    return DisableDatasetResponse(
        success=True,
        message="Dataset disabled successfully",
    )


# =============================================================================
# Custom Layer Upload Endpoints (must come before /layers/{layer_id})
# =============================================================================


@router.post("/layers/upload", response_model=LayerPreview)
async def upload_layer(
    current_user: RateLimitedUser,
    _has_scope: None = Depends(require_scope("layers:write")),
    file: UploadFile = File(..., description="Geospatial file to upload"),
    db: AsyncSession = Depends(get_db),
) -> LayerPreview:
    """
    Upload a geospatial file and get a preview.

    Supported formats: GeoJSON, Shapefile (zipped), KML, KMZ, CSV (with coordinates), GeoPackage.

    Returns a preview with detected schema, sample features, and validation warnings.
    Use the returned upload_id to confirm the upload.

    Args:
        file: The geospatial file to upload

    Returns:
        LayerPreview with schema detection and sample data
    """
    upload_service = get_upload_service()

    # Get file size
    file.file.seek(0, 2)  # Seek to end
    file_size = file.file.tell()
    file.file.seek(0)  # Seek back to start

    try:
        preview = await upload_service.process_upload(
            file=file.file,
            filename=file.filename or "unknown",
            content_type=file.content_type,
            file_size=file_size,
            user_id=current_user.id,
            db=db,
        )
        return preview

    except FileTooLargeError as e:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=str(e),
        ) from None
    except UnsupportedFormatError as e:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=str(e),
        ) from None
    except QuotaError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=e.message,
        ) from None
    except GeoParserError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        ) from None
    except UploadError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from None


@router.post("/layers/confirm", response_model=LayerCreated)
async def confirm_upload(
    http_request: Request,
    confirm_request: LayerConfirmRequest,
    current_user: RateLimitedUser,
    _has_scope: None = Depends(require_scope("layers:write")),
    db: AsyncSession = Depends(get_db),
) -> LayerCreated:
    """
    Confirm an upload and create the layer.

    After previewing an upload, use this endpoint to confirm and create the
    actual PostGIS table. The layer will immediately be available for queries.

    Args:
        confirm_request: Confirmation request with upload_id and layer details

    Returns:
        LayerCreated with new layer info
    """
    upload_service = get_upload_service()

    try:
        created = await upload_service.confirm_upload(
            upload_id=confirm_request.upload_id,
            user_id=current_user.id,
            layer_name=confirm_request.layer_name,
            display_name=confirm_request.display_name,
            description=confirm_request.description,
            db=db,
        )

        # Log audit event for layer creation
        audit_service = get_audit_service()
        await audit_service.log(
            db,
            action=AuditAction.LAYER_CREATE,
            resource_type=AuditResourceType.LAYER,
            user_id=current_user.id,
            resource_id=created.layer_id,
            details={
                "layer_name": confirm_request.layer_name,
                "display_name": confirm_request.display_name,
                "feature_count": created.feature_count,
            },
            ip_address=get_remote_address(http_request),
            user_agent=http_request.headers.get("user-agent"),
            request_id=get_correlation_id(),
            data_subject_id=current_user.id,
        )

        await db.commit()
        return created

    except UploadExpiredError as e:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail=str(e),
        ) from None
    except LayerExistsError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e),
        ) from None
    except QuotaError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=e.message,
        ) from None
    except Exception as e:
        logger.error(f"Failed to confirm upload: {e}")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create layer",
        ) from e


@router.get("/layers/user", response_model=LayerListResponse)
async def list_user_layers(
    current_user: CurrentUserOrAPIKey,
    scoped_user: User = Depends(require_scope("layers:read")),
    db: AsyncSession = Depends(get_db),
) -> LayerListResponse:
    """
    List all layers available to the current user.

    Returns the user's custom layers, enabled public datasets, and quota info.
    """
    layer_service = get_layer_service()
    quota_service = get_quota_service()

    # Get user's custom layers
    user_layers = await layer_service.get_user_layers(db, current_user.id)
    user_layer_summaries = [
        UserLayerSummary(
            id=layer.id,
            layer_name=layer.layer_name,
            table_name=layer.get_table_name(),
            display_name=layer.display_name,
            geometry_type=layer.geometry_type,
            feature_count=layer.feature_count,
            created_at=layer.created_at,
        )
        for layer in user_layers
    ]

    # Get enabled public datasets
    enabled_datasets = await layer_service.get_enabled_datasets(db, current_user.id)
    enabled_dataset_info = [
        EnabledDatasetInfo(
            id=dataset.id,
            layer_name=dataset.layer_name,
            display_name=dataset.display_name,
            category=dataset.category,
            geometry_type=dataset.geometry_type,
            feature_count=dataset.feature_count,
            enabled_at=dataset.created_at,  # Using created_at as proxy
        )
        for dataset in enabled_datasets
    ]

    # Get quota info
    quota = await quota_service.get_quota_info(db, current_user.id)

    return LayerListResponse(
        user_layers=user_layer_summaries,
        enabled_public_datasets=enabled_dataset_info,
        quota=quota,
    )


@router.get("/layers/user/{layer_id}", response_model=UserLayerResponse)
async def get_user_layer(
    layer_id: UUID,
    current_user: CurrentUserOrAPIKey,
    scoped_user: User = Depends(require_scope("layers:read")),
    db: AsyncSession = Depends(get_db),
) -> UserLayerResponse:
    """
    Get detailed information about a user's custom layer.

    Args:
        layer_id: The layer UUID

    Returns:
        UserLayerResponse with full layer details
    """
    layer_service = get_layer_service()

    layer = await layer_service.get_user_layer(db, layer_id, current_user.id)
    if not layer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Layer not found",
        )

    # Convert columns from JSON to ColumnSchema
    columns = [ColumnSchema(**col) for col in layer.columns]

    # Convert bounds from JSON to BoundsSchema
    bounds = BoundsSchema(**layer.bounds) if layer.bounds else None

    return UserLayerResponse(
        id=layer.id,
        layer_name=layer.layer_name,
        table_name=layer.get_table_name(),
        display_name=layer.display_name,
        description=layer.description,
        geometry_type=layer.geometry_type,
        feature_count=layer.feature_count,
        bounds=bounds,
        columns=columns,
        file_size_bytes=layer.file_size_bytes,
        source_filename=layer.source_filename,
        is_public=layer.is_public,
        created_at=layer.created_at,
        updated_at=layer.updated_at,
    )


@router.delete("/layers/user/{layer_id}", response_model=DeleteLayerResponse)
async def delete_user_layer(
    http_request: Request,
    layer_id: UUID,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("layers:write")),
    db: AsyncSession = Depends(get_db),
) -> DeleteLayerResponse:
    """
    Delete a user's custom layer.

    This permanently removes the layer and its data. The action cannot be undone.

    Args:
        layer_id: The layer UUID to delete

    Returns:
        DeleteLayerResponse with updated quota
    """
    layer_service = get_layer_service()
    quota_service = get_quota_service()

    try:
        layer = await layer_service.delete_layer(db, layer_id, current_user.id)

        # Update quota
        quota = await quota_service.remove_layer_usage(db, current_user.id, layer.file_size_bytes)

        # Log audit event for layer deletion
        audit_service = get_audit_service()
        await audit_service.log(
            db,
            action=AuditAction.LAYER_DELETE,
            resource_type=AuditResourceType.LAYER,
            user_id=current_user.id,
            resource_id=layer_id,
            details={
                "layer_name": layer.table_name,
                "display_name": layer.display_name,
            },
            ip_address=get_remote_address(http_request),
            user_agent=http_request.headers.get("user-agent"),
            request_id=get_correlation_id(),
            data_subject_id=current_user.id,
        )

        await db.commit()

        return DeleteLayerResponse(
            success=True,
            message=f"Layer '{layer.display_name}' deleted successfully",
            quota=quota,
        )

    except LayerNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Layer not found",
        ) from None
    except Exception as e:
        logger.error(f"Failed to delete layer: {e}")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete layer",
        ) from e


@router.get("/layers/quota", response_model=QuotaInfo)
async def get_quota(
    current_user: CurrentUserOrAPIKey,
    scoped_user: User = Depends(require_scope("layers:read")),
    db: AsyncSession = Depends(get_db),
) -> QuotaInfo:
    """
    Get the current user's storage quota information.

    Returns:
        QuotaInfo with current usage and limits
    """
    quota_service = get_quota_service()
    return await quota_service.get_quota_info(db, current_user.id)


# =============================================================================
# Default Layer Endpoints (sample data layers)
# =============================================================================


@router.get("/layers")
async def list_layers(db: AsyncSession = Depends(get_db)):
    """
    List all available geographic layers with metadata.
    Returns layer name, geometry type, columns, and record count.
    """
    layers = []

    for table_name, config in LAYER_CONFIG.items():
        # Get record count using pre-built query (safe)
        try:
            result = await db.execute(text(_COUNT_QUERIES[table_name]))
            count = result.scalar() or 0
        except Exception as e:
            logger.warning(f"Failed to get count for {table_name}: {e}")
            count = 0

        layers.append({
            "id": table_name,
            "name": config["name"],
            "description": config["description"],
            "table_name": table_name,
            "geometry_type": config["geometry_type"],
            "columns": config["columns"],
            "record_count": count,
        })

    return {"layers": layers}


@router.get("/layers/{layer_id}")
async def get_layer(layer_id: str, db: AsyncSession = Depends(get_db)):
    """
    Get detailed information about a specific layer.
    Includes column types and sample values.
    """
    # SECURITY: Validate layer_id against allowlist BEFORE any SQL
    if layer_id not in LAYER_CONFIG:
        raise HTTPException(
            status_code=404,
            detail=f"Layer '{layer_id}' not found"
        )

    config = LAYER_CONFIG[layer_id]

    # Get record count using pre-built query (safe)
    try:
        result = await db.execute(text(_COUNT_QUERIES[layer_id]))
        count = result.scalar() or 0
    except Exception as e:
        logger.error(f"Failed to get count for {layer_id}: {e}")
        count = 0

    # Get sample records using pre-built query (safe)
    samples = []
    try:
        result = await db.execute(text(_SAMPLE_QUERIES[layer_id]))
        for row in result.fetchall():
            samples.append(dict(zip(config["columns"], row, strict=False)))
    except Exception as e:
        logger.error(f"Failed to get samples for {layer_id}: {e}")

    return {
        "id": layer_id,
        "name": config["name"],
        "description": config["description"],
        "table_name": layer_id,
        "geometry_type": config["geometry_type"],
        "columns": config["columns"],
        "record_count": count,
        "sample_records": samples,
    }
