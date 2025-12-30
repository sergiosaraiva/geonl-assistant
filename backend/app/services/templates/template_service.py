"""
TemplateService - Manage analysis templates and wizard executions.

Handles:
- CRUD operations for templates
- Template discovery and search
- Template execution via workflows
- Execution history tracking
"""
import logging
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.template import Template, TemplateExecution
from app.schemas.template import (
    CATEGORY_DESCRIPTIONS,
    CreateTemplateRequest,
    ExecuteTemplateRequest,
    ExecutionStatus,
    TemplateDefinition,
    UpdateTemplateRequest,
)

logger = logging.getLogger(__name__)


class TemplateServiceError(Exception):
    """Base exception for TemplateService errors."""
    pass


class TemplateNotFoundError(TemplateServiceError):
    """Raised when a template is not found."""
    pass


class TemplateSlugExistsError(TemplateServiceError):
    """Raised when a template slug already exists."""
    pass


class TemplatePermissionError(TemplateServiceError):
    """Raised when user doesn't have permission to modify template."""
    pass


class TemplateValidationError(TemplateServiceError):
    """Raised when template definition is invalid."""
    pass


class TemplateService:
    """
    Service for managing analysis templates.

    Provides methods for:
    - Creating, reading, updating, deleting templates
    - Searching and filtering templates
    - Executing templates via workflows
    - Tracking execution history
    """

    @staticmethod
    def _escape_like_pattern(pattern: str) -> str:
        """Escape special characters in LIKE patterns."""
        return pattern.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    async def list_templates(
        self,
        db: AsyncSession,
        user_id: UUID | None = None,
        category: str | None = None,
        tags: list[str] | None = None,
        search: str | None = None,
        include_private: bool = False,
        featured_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Template], int, list[str]]:
        """
        List templates with optional filtering.

        Args:
            db: Database session
            user_id: Optional user ID to include their private templates
            category: Filter by category
            tags: Filter by any matching tags
            search: Search term for name, description
            include_private: Include user's private templates
            featured_only: Only return featured templates
            limit: Maximum results to return
            offset: Number of results to skip

        Returns:
            Tuple of (templates list, total count, categories list)
        """
        # Build base query - public + system templates
        query = select(Template).where(
            Template.is_active == True  # noqa: E712
        )

        # Add visibility filter
        visibility_conditions = [
            Template.is_public == True,  # noqa: E712
            Template.is_system == True,  # noqa: E712
        ]
        if user_id and include_private:
            visibility_conditions.append(Template.created_by == user_id)

        query = query.where(or_(*visibility_conditions))

        # Apply filters
        if category:
            query = query.where(Template.category == category)

        if tags:
            query = query.where(Template.tags.overlap(tags))

        if search:
            escaped_search = self._escape_like_pattern(search.lower())
            search_pattern = f"%{escaped_search}%"
            query = query.where(
                or_(
                    func.lower(Template.name).like(search_pattern, escape="\\"),
                    func.lower(Template.description).like(search_pattern, escape="\\"),
                    func.lower(Template.short_description).like(search_pattern, escape="\\"),
                )
            )

        if featured_only:
            query = query.where(Template.featured_order.isnot(None))

        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar() or 0

        # Get categories
        categories_query = (
            select(Template.category)
            .where(Template.is_active == True)  # noqa: E712
            .where(or_(*visibility_conditions))
            .distinct()
            .order_by(Template.category)
        )
        categories_result = await db.execute(categories_query)
        categories = [row[0] for row in categories_result.fetchall() if row[0]]

        # Apply ordering and pagination
        query = query.order_by(
            Template.featured_order.asc().nulls_last(),  # Featured first
            Template.use_count.desc(),  # Popular next
            Template.created_at.desc(),  # Newest last
        ).offset(offset).limit(limit)

        result = await db.execute(query)
        templates = list(result.scalars().all())

        return templates, total, categories

    async def get_template(
        self,
        db: AsyncSession,
        template_id: UUID | None = None,
        slug: str | None = None,
        user_id: UUID | None = None,
    ) -> Template:
        """
        Get a single template by ID or slug.

        Args:
            db: Database session
            template_id: Template UUID
            slug: Template slug
            user_id: Optional user ID for permission check

        Returns:
            Template

        Raises:
            TemplateNotFoundError: If template not found or not accessible
            ValueError: If neither template_id nor slug provided
        """
        if not template_id and not slug:
            raise ValueError("Either template_id or slug must be provided")

        query = select(Template).where(
            Template.is_active == True  # noqa: E712
        )

        if template_id:
            query = query.where(Template.id == template_id)
        else:
            query = query.where(Template.slug == slug)

        result = await db.execute(query)
        template = result.scalar_one_or_none()

        if not template:
            raise TemplateNotFoundError(
                f"Template {'with ID ' + str(template_id) if template_id else slug} not found"
            )

        # Check access permission
        if not template.is_public and not template.is_system:
            if not user_id or template.created_by != user_id:
                raise TemplateNotFoundError("Template not found")

        return template

    async def create_template(
        self,
        db: AsyncSession,
        user_id: UUID,
        request: CreateTemplateRequest,
    ) -> Template:
        """
        Create a new template.

        Args:
            db: Database session
            user_id: Creator's user ID
            request: Template creation request

        Returns:
            Created Template

        Raises:
            TemplateSlugExistsError: If slug already exists
            TemplateValidationError: If definition is invalid
        """
        # Check slug uniqueness
        existing = await db.execute(
            select(Template).where(Template.slug == request.slug)
        )
        if existing.scalar_one_or_none():
            raise TemplateSlugExistsError(f"Template with slug '{request.slug}' already exists")

        # Validate definition
        try:
            TemplateDefinition.model_validate(request.definition.model_dump())
        except Exception as e:
            raise TemplateValidationError(f"Invalid template definition: {e}") from e

        template = Template(
            name=request.name,
            slug=request.slug,
            description=request.description,
            short_description=request.short_description,
            category=request.category.value,
            tags=request.tags,
            definition=request.definition.model_dump(),
            icon=request.icon,
            thumbnail_url=request.thumbnail_url,
            color=request.color,
            is_public=request.is_public,
            is_system=False,
            created_by=user_id,
        )

        db.add(template)
        await db.flush()

        logger.info(f"User {user_id} created template {template.id} ({template.name})")
        return template

    async def update_template(
        self,
        db: AsyncSession,
        template_id: UUID,
        user_id: UUID,
        request: UpdateTemplateRequest,
        is_admin: bool = False,
    ) -> Template:
        """
        Update a template.

        Args:
            db: Database session
            template_id: Template to update
            user_id: User making the update
            request: Update request
            is_admin: Whether user has admin privileges

        Returns:
            Updated Template

        Raises:
            TemplateNotFoundError: If template not found
            TemplatePermissionError: If user can't modify template
        """
        template = await self.get_template(db, template_id=template_id)

        # Check permission
        if not is_admin and template.created_by != user_id:
            raise TemplatePermissionError("You don't have permission to modify this template")

        # System templates can only be modified by admins
        if template.is_system and not is_admin:
            raise TemplatePermissionError("System templates can only be modified by administrators")

        # Update fields
        if request.name is not None:
            template.name = request.name
        if request.description is not None:
            template.description = request.description
        if request.short_description is not None:
            template.short_description = request.short_description
        if request.category is not None:
            template.category = request.category.value
        if request.tags is not None:
            template.tags = request.tags
        if request.definition is not None:
            try:
                TemplateDefinition.model_validate(request.definition.model_dump())
                template.definition = request.definition.model_dump()
            except Exception as e:
                raise TemplateValidationError(f"Invalid template definition: {e}") from e
        if request.icon is not None:
            template.icon = request.icon
        if request.thumbnail_url is not None:
            template.thumbnail_url = request.thumbnail_url
        if request.color is not None:
            template.color = request.color
        if request.is_public is not None:
            template.is_public = request.is_public
        if request.is_active is not None:
            template.is_active = request.is_active

        await db.flush()

        logger.info(f"User {user_id} updated template {template.id}")
        return template

    async def delete_template(
        self,
        db: AsyncSession,
        template_id: UUID,
        user_id: UUID,
        is_admin: bool = False,
    ) -> None:
        """
        Delete a template (soft delete by setting is_active=False).

        Args:
            db: Database session
            template_id: Template to delete
            user_id: User making the deletion
            is_admin: Whether user has admin privileges

        Raises:
            TemplateNotFoundError: If template not found
            TemplatePermissionError: If user can't delete template
        """
        template = await self.get_template(db, template_id=template_id)

        # Check permission
        if not is_admin and template.created_by != user_id:
            raise TemplatePermissionError("You don't have permission to delete this template")

        if template.is_system and not is_admin:
            raise TemplatePermissionError("System templates cannot be deleted")

        template.is_active = False
        await db.flush()

        logger.info(f"User {user_id} deleted template {template.id}")

    async def duplicate_template(
        self,
        db: AsyncSession,
        template_id: UUID,
        user_id: UUID,
        new_name: str | None = None,
        new_slug: str | None = None,
    ) -> Template:
        """
        Duplicate a template for customization.

        Args:
            db: Database session
            template_id: Template to duplicate
            user_id: User creating the duplicate
            new_name: Optional new name (defaults to "Copy of {original}")
            new_slug: Optional new slug (defaults to "{original}-copy-{timestamp}")

        Returns:
            New Template

        Raises:
            TemplateNotFoundError: If template not found
        """
        original = await self.get_template(db, template_id=template_id, user_id=user_id)

        # Generate new name and slug
        if not new_name:
            new_name = f"Copy of {original.name}"

        if not new_slug:
            timestamp = int(datetime.now(UTC).timestamp())
            new_slug = f"{original.slug}-copy-{timestamp}"

        # Create duplicate
        duplicate = Template(
            name=new_name,
            slug=new_slug,
            description=original.description,
            short_description=original.short_description,
            category=original.category,
            tags=original.tags.copy() if original.tags else [],
            definition=original.definition.copy(),
            icon=original.icon,
            thumbnail_url=original.thumbnail_url,
            color=original.color,
            is_public=False,  # Duplicates start as private
            is_system=False,
            created_by=user_id,
        )

        db.add(duplicate)
        await db.flush()

        logger.info(f"User {user_id} duplicated template {template_id} -> {duplicate.id}")
        return duplicate

    async def execute_template(
        self,
        db: AsyncSession,
        user_id: UUID,
        request: ExecuteTemplateRequest,
    ) -> TemplateExecution:
        """
        Start executing a template with user inputs.

        This creates an execution record and triggers the workflow.

        Args:
            db: Database session
            user_id: User executing the template
            request: Execution request with inputs

        Returns:
            TemplateExecution record

        Raises:
            TemplateNotFoundError: If template not found
            TemplateValidationError: If inputs don't match template requirements
        """
        # Get template
        template = await self.get_template(
            db,
            template_id=request.template_id,
            slug=request.template_slug,
            user_id=user_id,
        )

        # Validate inputs against template definition
        definition = TemplateDefinition.model_validate(template.definition)
        self._validate_inputs(definition, request.inputs)

        # Create execution record
        execution = TemplateExecution(
            template_id=template.id,
            user_id=user_id,
            inputs=request.inputs,
            status=ExecutionStatus.PENDING.value,
        )

        db.add(execution)

        # Increment use count
        template.use_count += 1

        await db.flush()

        logger.info(f"User {user_id} started execution {execution.id} of template {template.id}")
        return execution

    def _validate_inputs(
        self,
        definition: TemplateDefinition,
        inputs: dict[str, Any],
    ) -> None:
        """
        Validate user inputs against template definition.

        Raises:
            TemplateValidationError: If inputs are invalid
        """
        errors = []

        for step in definition.steps:
            field = step.field
            value = inputs.get(field)
            validation = step.validation

            # Check required
            if validation and validation.required:
                if value is None or (isinstance(value, str) and not value.strip()):
                    errors.append(f"Field '{field}' is required")
                    continue

            # Skip further validation if value is None
            if value is None:
                continue

            # String validations
            if isinstance(value, str):
                if validation:
                    if validation.min_length and len(value) < validation.min_length:
                        errors.append(f"Field '{field}' must be at least {validation.min_length} characters")
                    if validation.max_length and len(value) > validation.max_length:
                        errors.append(f"Field '{field}' must be at most {validation.max_length} characters")

            # Number validations
            if isinstance(value, (int, float)):
                if validation:
                    if validation.min_value is not None and value < validation.min_value:
                        errors.append(f"Field '{field}' must be at least {validation.min_value}")
                    if validation.max_value is not None and value > validation.max_value:
                        errors.append(f"Field '{field}' must be at most {validation.max_value}")

        if errors:
            raise TemplateValidationError("; ".join(errors))

    async def get_execution(
        self,
        db: AsyncSession,
        execution_id: UUID,
        user_id: UUID,
    ) -> TemplateExecution:
        """
        Get a template execution by ID.

        Args:
            db: Database session
            execution_id: Execution UUID
            user_id: User requesting the execution

        Returns:
            TemplateExecution

        Raises:
            TemplateNotFoundError: If execution not found or not accessible
        """
        result = await db.execute(
            select(TemplateExecution).where(
                TemplateExecution.id == execution_id,
                TemplateExecution.user_id == user_id,
            )
        )
        execution = result.scalar_one_or_none()

        if not execution:
            raise TemplateNotFoundError(f"Execution {execution_id} not found")

        return execution

    async def list_executions(
        self,
        db: AsyncSession,
        user_id: UUID,
        template_id: UUID | None = None,
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[TemplateExecution], int]:
        """
        List user's template executions.

        Args:
            db: Database session
            user_id: User ID
            template_id: Optional filter by template
            status: Optional filter by status
            limit: Maximum results
            offset: Number to skip

        Returns:
            Tuple of (executions list, total count)
        """
        query = select(TemplateExecution).where(
            TemplateExecution.user_id == user_id
        )

        if template_id:
            query = query.where(TemplateExecution.template_id == template_id)

        if status:
            query = query.where(TemplateExecution.status == status)

        # Get total
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar() or 0

        # Apply pagination
        query = query.order_by(TemplateExecution.started_at.desc()).offset(offset).limit(limit)

        result = await db.execute(query)
        executions = list(result.scalars().all())

        return executions, total

    async def update_execution_status(
        self,
        db: AsyncSession,
        execution_id: UUID,
        status: ExecutionStatus,
        workflow_id: UUID | None = None,
        result_summary: dict | None = None,
        error_message: str | None = None,
    ) -> TemplateExecution:
        """
        Update execution status (called by workflow executor).

        Args:
            db: Database session
            execution_id: Execution to update
            status: New status
            workflow_id: Associated workflow ID
            result_summary: Summary of results
            error_message: Error message if failed

        Returns:
            Updated TemplateExecution
        """
        result = await db.execute(
            select(TemplateExecution).where(TemplateExecution.id == execution_id)
        )
        execution = result.scalar_one_or_none()

        if not execution:
            raise TemplateNotFoundError(f"Execution {execution_id} not found")

        execution.status = status.value
        if workflow_id:
            execution.workflow_id = workflow_id
        if result_summary:
            execution.result_summary = result_summary
        if error_message:
            execution.error_message = error_message

        if status in (ExecutionStatus.COMPLETED, ExecutionStatus.FAILED):
            execution.completed_at = datetime.now(UTC)

        await db.flush()

        logger.info(f"Execution {execution_id} status updated to {status.value}")
        return execution

    async def get_categories(self) -> dict[str, dict[str, str]]:
        """Get all template categories with descriptions."""
        return CATEGORY_DESCRIPTIONS.copy()

    async def get_featured_templates(
        self,
        db: AsyncSession,
        limit: int = 6,
    ) -> list[Template]:
        """
        Get featured templates for homepage/gallery.

        Args:
            db: Database session
            limit: Maximum templates to return

        Returns:
            List of featured templates
        """
        query = (
            select(Template)
            .where(
                Template.is_active == True,  # noqa: E712
                Template.featured_order.isnot(None),
                or_(Template.is_public == True, Template.is_system == True),  # noqa: E712
            )
            .order_by(Template.featured_order.asc())
            .limit(limit)
        )

        result = await db.execute(query)
        return list(result.scalars().all())


@lru_cache(maxsize=1)
def get_template_service() -> TemplateService:
    """Get or create the TemplateService singleton."""
    return TemplateService()
