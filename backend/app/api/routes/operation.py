"""
Operation API endpoints - execute geometric operations on spatial data.

Provides endpoints for:
- Parsing natural language operations and generating previews
- Executing confirmed operations
- Managing session temporary layers
"""
import logging
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUserOrAPIKey, RateLimitedUser, require_scope, track_api_key_usage
from app.core.config import settings
from app.core.database import get_db
from app.schemas.operation import (
    OperationConfirmRequest,
    OperationError,
    OperationPreview,
    OperationRequest,
    OperationResult,
    SessionState,
    TemporaryLayer,
)
from app.services.operations.executor import (
    OperationExecutionError,
    OperationNotFoundError,
    OperationParseError,
    get_operation_executor,
)

logger = logging.getLogger(__name__)

router = APIRouter()

# Rate limiter instance
limiter = Limiter(key_func=get_remote_address)


@router.post(
    "/operations",
    response_model=OperationPreview,
    responses={
        400: {"model": OperationError, "description": "Parse or validation error"},
        422: {"description": "Validation error"},
    },
)
@limiter.limit(f"{settings.rate_limit_per_minute}/minute")
async def parse_operation(
    request: Request,  # Required for rate limiter
    op_request: OperationRequest,
    background_tasks: BackgroundTasks,
    current_user: RateLimitedUser,
    _has_scope: None = Depends(require_scope("query")),
    db: AsyncSession = Depends(get_db),
) -> OperationPreview:
    """
    Parse a natural language operation and generate a preview.

    Takes a natural language instruction like "Create 500m buffers around hospitals"
    and returns a preview with:
    - Operation type detected
    - Estimated feature count
    - Estimated execution time
    - Warnings if applicable
    - Whether confirmation is required

    The returned operation_id must be used with /operations/confirm to execute.

    Flow:
    1. Parse natural language → OperationIntent (via LLM)
    2. Validate operation security (limits, allowed functions)
    3. Count source features
    4. Generate estimates and warnings
    5. Store pending operation for confirmation

    Args:
        op_request: Natural language operation request

    Returns:
        OperationPreview with operation details and confirmation requirements
    """
    executor = get_operation_executor()
    is_error = False

    try:
        preview = await executor.parse_and_preview(
            query=op_request.query,
            session_id=str(op_request.session_id) if op_request.session_id else None,
            db=db,
        )
        return preview

    except OperationParseError as e:
        is_error = True
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "PARSE_ERROR",
                "message": str(e),
            },
        )

    except Exception as e:
        # Catch any unexpected errors to ensure tracking and proper error response
        is_error = True
        logger.error(f"Unexpected error in parse_operation: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred while parsing the operation",
            },
        )

    finally:
        # Track API key usage in all cases (success or error)
        background_tasks.add_task(
            track_api_key_usage,
            db=db,
            user=current_user,
            endpoint="POST /api/v1/operations",
            is_error=is_error,
        )


@router.post(
    "/operations/confirm",
    response_model=OperationResult,
    responses={
        400: {"model": OperationError, "description": "Execution error"},
        404: {"model": OperationError, "description": "Operation not found"},
    },
)
@limiter.limit(f"{settings.rate_limit_per_minute}/minute")
async def confirm_operation(
    request: Request,  # Required for rate limiter
    confirm_request: OperationConfirmRequest,
    background_tasks: BackgroundTasks,
    current_user: RateLimitedUser,
    _has_scope: None = Depends(require_scope("query")),
    db: AsyncSession = Depends(get_db),
) -> OperationResult:
    """
    Execute a confirmed operation.

    Executes the operation identified by operation_id (from parse_operation response).
    Operations expire after 5 minutes if not confirmed.

    Flow:
    1. Retrieve pending operation by ID
    2. Build SQL for operation
    3. Execute against PostGIS
    4. Store result as temporary layer (if session_id provided)
    5. Generate explanation and suggestions

    Args:
        confirm_request: Operation confirmation with operation_id

    Returns:
        OperationResult with GeoJSON, explanation, and output layer reference
    """
    executor = get_operation_executor()
    is_error = False

    try:
        result = await executor.execute(
            operation_id=confirm_request.operation_id,
            output_name=confirm_request.output_name,
            db=db,
        )
        return result

    except OperationNotFoundError as e:
        is_error = True
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "OPERATION_NOT_FOUND",
                "message": str(e),
            },
        )

    except OperationExecutionError as e:
        is_error = True
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "EXECUTION_ERROR",
                "message": str(e),
            },
        )

    except Exception as e:
        # Catch any unexpected errors to ensure tracking and proper error response
        is_error = True
        logger.error(f"Unexpected error in confirm_operation: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred while executing the operation",
            },
        )

    finally:
        # Track API key usage in all cases (success or error)
        background_tasks.add_task(
            track_api_key_usage,
            db=db,
            user=current_user,
            endpoint="POST /api/v1/operations/confirm",
            is_error=is_error,
        )


@router.get("/operations/session", response_model=SessionState)
async def get_session_state(
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("query")),
    session_id: UUID = Query(..., description="Session ID"),
) -> SessionState:
    """
    Get the current session state including all temporary layers.

    Returns metadata about all temporary layers created in this session,
    including names, feature counts, geometry types, and bounding boxes.

    Args:
        session_id: The session ID

    Returns:
        SessionState with list of temporary layers
    """
    from app.services.gis.result_manager import get_result_manager

    result_manager = get_result_manager()
    return result_manager.get_session_state(str(session_id))


@router.get("/operations/layers", response_model=list[TemporaryLayer])
async def list_session_layers(
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("query")),
    session_id: UUID = Query(..., description="Session ID"),
) -> list[TemporaryLayer]:
    """
    List all temporary layers in a session.

    Returns:
        List of TemporaryLayer metadata, sorted by creation time (oldest first)
    """
    from app.services.gis.result_manager import get_result_manager

    result_manager = get_result_manager()
    return result_manager.get_session_layers(str(session_id))


@router.get("/operations/layers/{layer_id}")
async def get_layer_geojson(
    layer_id: str,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("query")),
    session_id: UUID = Query(..., description="Session ID"),
) -> dict:
    """
    Get the GeoJSON for a temporary layer.

    Args:
        layer_id: The layer ID (operation_id when it was created)
        session_id: The session ID

    Returns:
        GeoJSON FeatureCollection
    """
    from app.services.gis.result_manager import get_result_manager

    result_manager = get_result_manager()
    geojson = result_manager.get_layer_geojson(str(session_id), layer_id)

    if geojson is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "LAYER_NOT_FOUND",
                "message": f"Layer '{layer_id}' not found or expired",
            },
        )

    return geojson


@router.delete(
    "/operations/layers/{layer_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_layer(
    layer_id: str,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("query")),
    session_id: UUID = Query(..., description="Session ID"),
) -> None:
    """
    Delete a temporary layer.

    Args:
        layer_id: The layer ID to delete
        session_id: The session ID

    Returns:
        204 No Content on success, 404 if not found
    """
    from app.services.gis.result_manager import get_result_manager

    result_manager = get_result_manager()
    deleted = result_manager.remove_layer(str(session_id), layer_id)

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "LAYER_NOT_FOUND",
                "message": f"Layer '{layer_id}' not found",
            },
        )


@router.delete(
    "/operations/session",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def clear_session(
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("query")),
    session_id: UUID = Query(..., description="Session ID"),
) -> None:
    """
    Clear all temporary layers in a session.

    Args:
        session_id: The session ID

    Returns:
        204 No Content
    """
    from app.services.gis.result_manager import get_result_manager

    result_manager = get_result_manager()
    result_manager.clear_session(str(session_id))
