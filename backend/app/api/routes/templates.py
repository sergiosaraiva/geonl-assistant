"""
API routes for template management and execution.
"""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, OptionalUser
from app.core.database import get_db
from app.schemas.template import (
    CATEGORY_DESCRIPTIONS,
    CreateTemplateRequest,
    ExecuteTemplateRequest,
    ExecutionStatus,
    TemplateExecutionListResponse,
    TemplateExecutionResponse,
    TemplateListResponse,
    TemplateResponse,
    TemplateSummary,
    UpdateTemplateRequest,
)
from app.services.templates import (
    TemplateNotFoundError,
    TemplatePermissionError,
    TemplateSlugExistsError,
    TemplateValidationError,
    get_template_service,
)

router = APIRouter(prefix="/templates")


# =============================================================================
# Template List and Static Routes (must be before /{slug})
# =============================================================================

@router.get("", response_model=TemplateListResponse)
async def list_templates(
    current_user: OptionalUser,
    db: AsyncSession = Depends(get_db),
    category: str | None = Query(None, description="Filter by category"),
    tags: list[str] | None = Query(None, description="Filter by tags"),
    search: str | None = Query(None, description="Search term"),
    featured: bool = Query(False, description="Only featured templates"),
    include_private: bool = Query(False, description="Include user's private templates"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> TemplateListResponse:
    """
    List available templates.

    Returns public and system templates. If authenticated, can include
    user's private templates with include_private=true.
    """
    service = get_template_service()

    user_id = current_user.id if current_user else None

    templates, total, categories = await service.list_templates(
        db,
        user_id=user_id,
        category=category,
        tags=tags,
        search=search,
        include_private=include_private and user_id is not None,
        featured_only=featured,
        limit=limit,
        offset=offset,
    )

    return TemplateListResponse(
        templates=[TemplateSummary.model_validate(t) for t in templates],
        total=total,
        categories=categories,
    )


@router.get("/featured", response_model=list[TemplateSummary])
async def get_featured_templates(
    db: AsyncSession = Depends(get_db),
    limit: int = Query(6, ge=1, le=12),
) -> list[TemplateSummary]:
    """Get featured templates for homepage display."""
    service = get_template_service()
    templates = await service.get_featured_templates(db, limit=limit)
    return [TemplateSummary.model_validate(t) for t in templates]


@router.get("/categories")
async def get_categories() -> dict[str, dict[str, str]]:
    """Get all template categories with descriptions."""
    return CATEGORY_DESCRIPTIONS


# =============================================================================
# Template Execution Endpoints (must be before /{slug} to avoid conflicts)
# =============================================================================

@router.post("/execute", response_model=TemplateExecutionResponse)
async def execute_template(
    request: ExecuteTemplateRequest,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> TemplateExecutionResponse:
    """
    Execute a template with user inputs.

    This creates an execution record and triggers the associated workflow.
    The execution runs asynchronously - use GET /templates/executions/{id}
    to check status.
    """
    service = get_template_service()

    try:
        execution = await service.execute_template(db, current_user.id, request)
        await db.commit()

        # Get template name for response
        template = await service.get_template(
            db,
            template_id=request.template_id,
            slug=request.template_slug,
            user_id=current_user.id,
        )

        return TemplateExecutionResponse(
            id=execution.id,
            template_id=execution.template_id,
            template_name=template.name,
            status=ExecutionStatus(execution.status),
            workflow_id=execution.workflow_id,
            result_summary=execution.result_summary,
            error_message=execution.error_message,
            started_at=execution.started_at,
            completed_at=execution.completed_at,
        )

    except TemplateNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template not found",
        ) from None

    except TemplateValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from None


@router.get("/executions", response_model=TemplateExecutionListResponse)
async def list_executions(
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    template_id: UUID | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> TemplateExecutionListResponse:
    """List user's template executions."""
    service = get_template_service()

    executions, total = await service.list_executions(
        db,
        current_user.id,
        template_id=template_id,
        status=status_filter,
        limit=limit,
        offset=offset,
    )

    # Build responses with template names
    responses = []
    for execution in executions:
        try:
            template = await service.get_template(
                db, template_id=execution.template_id, user_id=current_user.id
            )
            responses.append(TemplateExecutionResponse(
                id=execution.id,
                template_id=execution.template_id,
                template_name=template.name,
                status=ExecutionStatus(execution.status),
                workflow_id=execution.workflow_id,
                result_summary=execution.result_summary,
                error_message=execution.error_message,
                started_at=execution.started_at,
                completed_at=execution.completed_at,
            ))
        except TemplateNotFoundError:
            # Template was deleted, skip
            continue

    return TemplateExecutionListResponse(executions=responses, total=total)


@router.get("/executions/{execution_id}", response_model=TemplateExecutionResponse)
async def get_execution(
    execution_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> TemplateExecutionResponse:
    """Get a specific execution."""
    service = get_template_service()

    try:
        execution = await service.get_execution(db, execution_id, current_user.id)
        template = await service.get_template(
            db, template_id=execution.template_id, user_id=current_user.id
        )

        return TemplateExecutionResponse(
            id=execution.id,
            template_id=execution.template_id,
            template_name=template.name,
            status=ExecutionStatus(execution.status),
            workflow_id=execution.workflow_id,
            result_summary=execution.result_summary,
            error_message=execution.error_message,
            started_at=execution.started_at,
            completed_at=execution.completed_at,
        )

    except TemplateNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Execution not found",
        ) from None


# =============================================================================
# Template CRUD Endpoints (/{slug} must be after specific routes)
# =============================================================================

@router.get("/{slug}", response_model=TemplateResponse)
async def get_template(
    slug: str,
    current_user: OptionalUser,
    db: AsyncSession = Depends(get_db),
) -> TemplateResponse:
    """Get a template by slug."""
    service = get_template_service()

    try:
        user_id = current_user.id if current_user else None
        template = await service.get_template(db, slug=slug, user_id=user_id)
        return TemplateResponse.model_validate(template)
    except TemplateNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template not found",
        ) from None


@router.post(
    "",
    response_model=TemplateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_template(
    request: CreateTemplateRequest,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> TemplateResponse:
    """
    Create a new template.

    Templates are private by default. Set is_public=true to make them
    visible to all users.
    """
    service = get_template_service()

    try:
        template = await service.create_template(db, current_user.id, request)
        await db.commit()
        return TemplateResponse.model_validate(template)

    except TemplateSlugExistsError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e),
        ) from None

    except TemplateValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from None


@router.patch("/{template_id}", response_model=TemplateResponse)
async def update_template(
    template_id: UUID,
    request: UpdateTemplateRequest,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> TemplateResponse:
    """Update a template."""
    service = get_template_service()

    try:
        is_admin = current_user.is_superuser if hasattr(current_user, "is_superuser") else False
        template = await service.update_template(
            db, template_id, current_user.id, request, is_admin=is_admin
        )
        await db.commit()
        return TemplateResponse.model_validate(template)

    except TemplateNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template not found",
        ) from None

    except TemplatePermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        ) from None

    except TemplateValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from None


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(
    template_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a template (soft delete)."""
    service = get_template_service()

    try:
        is_admin = current_user.is_superuser if hasattr(current_user, "is_superuser") else False
        await service.delete_template(db, template_id, current_user.id, is_admin=is_admin)
        await db.commit()

    except TemplateNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template not found",
        ) from None

    except TemplatePermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        ) from None


@router.post("/{template_id}/duplicate", response_model=TemplateResponse)
async def duplicate_template(
    template_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    new_name: str | None = Query(None, max_length=255),
    new_slug: str | None = Query(None, max_length=100, pattern=r"^[a-z0-9-]+$"),
) -> TemplateResponse:
    """
    Duplicate a template for customization.

    Creates a private copy that the user can modify.
    """
    service = get_template_service()

    try:
        template = await service.duplicate_template(
            db, template_id, current_user.id, new_name, new_slug
        )
        await db.commit()
        return TemplateResponse.model_validate(template)

    except TemplateNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template not found",
        ) from None
