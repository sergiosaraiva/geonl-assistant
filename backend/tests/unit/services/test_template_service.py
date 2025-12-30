"""
Unit tests for app/services/templates/template_service.py - Template service.
"""
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

# Import all models to ensure SQLAlchemy relationships are properly resolved
import app.models  # noqa: F401
from app.models.template import Template, TemplateExecution
from app.schemas.template import (
    CreateTemplateRequest,
    ExecuteTemplateRequest,
    ExecutionStatus,
    OutputConfig,
    StepType,
    StepValidation,
    TemplateCategory,
    TemplateDefinition,
    TemplateStep,
    UpdateTemplateRequest,
    WorkflowConfig,
)
from app.services.templates.template_service import (
    TemplateNotFoundError,
    TemplatePermissionError,
    TemplateService,
    TemplateSlugExistsError,
    TemplateValidationError,
    get_template_service,
)


@pytest.fixture
def template_service():
    """Create a TemplateService instance."""
    return TemplateService()


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    db = AsyncMock()
    db.execute = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.delete = AsyncMock()
    return db


@pytest.fixture
def valid_definition():
    """Create a valid template definition."""
    return TemplateDefinition(
        steps=[
            TemplateStep(
                id="step1",
                type=StepType.INPUT,
                title="Business Name",
                field="business_name",
                validation=StepValidation(required=True, min_length=1),
            ),
            TemplateStep(
                id="step2",
                type=StepType.NUMBER,
                title="Search Radius",
                field="radius",
                default_value=1000,
                validation=StepValidation(required=True, min_value=100, max_value=10000),
            ),
        ],
        workflow=WorkflowConfig(
            goal_template="Find locations for {business_name} within {radius}m",
            required_layers=["geo_restaurants"],
            operations=[],
        ),
        outputs=OutputConfig(
            primary="map",
            include_table=True,
            include_export=True,
        ),
    )


@pytest.fixture
def valid_create_request(valid_definition):
    """Create a valid template creation request."""
    return CreateTemplateRequest(
        name="Test Template",
        slug="test-template",
        description="A test template for unit testing",
        short_description="Test template",
        category=TemplateCategory.RETAIL_REAL_ESTATE,
        tags=["test", "example"],
        definition=valid_definition,
        is_public=True,
    )


@pytest.fixture
def mock_template():
    """Create a mock template."""
    template = MagicMock(spec=Template)
    template.id = uuid4()
    template.name = "Test Template"
    template.slug = "test-template"
    template.description = "A test template"
    template.short_description = "Test"
    template.category = "retail_real_estate"
    template.tags = ["test"]
    template.definition = {
        "steps": [
            {
                "id": "step1",
                "type": "input",
                "title": "Name",
                "field": "name",
                "validation": {"required": True},
            }
        ],
        "workflow": {
            "goal_template": "Test {name}",
            "required_layers": [],
            "operations": [],
        },
        "outputs": {
            "primary": "map",
            "include_table": True,
            "include_export": True,
        },
    }
    template.is_active = True
    template.is_public = True
    template.is_system = False
    template.use_count = 0
    template.featured_order = None
    template.created_by = uuid4()
    template.created_at = datetime.now(UTC)
    return template


class TestTemplateServiceEscapeLikePattern:
    """Tests for LIKE pattern escaping."""

    def test_escape_backslash(self, template_service):
        """Backslash should be escaped."""
        result = template_service._escape_like_pattern("test\\pattern")
        assert result == "test\\\\pattern"

    def test_escape_percent(self, template_service):
        """Percent should be escaped."""
        result = template_service._escape_like_pattern("100% match")
        assert result == "100\\% match"

    def test_escape_underscore(self, template_service):
        """Underscore should be escaped."""
        result = template_service._escape_like_pattern("snake_case")
        assert result == "snake\\_case"

    def test_escape_multiple_characters(self, template_service):
        """Multiple special characters should all be escaped."""
        result = template_service._escape_like_pattern("test_100%\\value")
        assert result == "test\\_100\\%\\\\value"

    def test_escape_empty_string(self, template_service):
        """Empty string should return empty string."""
        result = template_service._escape_like_pattern("")
        assert result == ""


class TestTemplateServiceListTemplates:
    """Tests for listing templates."""

    @pytest.mark.asyncio
    async def test_list_templates_basic(self, template_service, mock_db, mock_template):
        """List templates should return templates and metadata."""
        mock_templates_result = MagicMock()
        mock_templates_result.scalars.return_value.all.return_value = [mock_template]

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 1

        mock_categories_result = MagicMock()
        mock_categories_result.fetchall.return_value = [("retail_real_estate",)]

        mock_db.execute.side_effect = [
            mock_count_result,
            mock_categories_result,
            mock_templates_result,
        ]

        templates, total, categories = await template_service.list_templates(mock_db)

        assert len(templates) == 1
        assert total == 1
        assert "retail_real_estate" in categories

    @pytest.mark.asyncio
    async def test_list_templates_with_search(self, template_service, mock_db, mock_template):
        """List templates with search should filter results."""
        mock_templates_result = MagicMock()
        mock_templates_result.scalars.return_value.all.return_value = [mock_template]

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 1

        mock_categories_result = MagicMock()
        mock_categories_result.fetchall.return_value = [("retail_real_estate",)]

        mock_db.execute.side_effect = [
            mock_count_result,
            mock_categories_result,
            mock_templates_result,
        ]

        templates, total, _ = await template_service.list_templates(
            mock_db, search="test"
        )

        assert len(templates) == 1
        # Verify execute was called (with search query)
        assert mock_db.execute.call_count == 3

    @pytest.mark.asyncio
    async def test_list_templates_featured_only(self, template_service, mock_db, mock_template):
        """List templates with featured_only should filter to featured."""
        mock_template.featured_order = 1

        mock_templates_result = MagicMock()
        mock_templates_result.scalars.return_value.all.return_value = [mock_template]

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 1

        mock_categories_result = MagicMock()
        mock_categories_result.fetchall.return_value = []

        mock_db.execute.side_effect = [
            mock_count_result,
            mock_categories_result,
            mock_templates_result,
        ]

        templates, total, _ = await template_service.list_templates(
            mock_db, featured_only=True
        )

        assert len(templates) == 1


class TestTemplateServiceGetTemplate:
    """Tests for getting a single template."""

    @pytest.mark.asyncio
    async def test_get_template_by_id(self, template_service, mock_db, mock_template):
        """Get template by ID should return template."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_template
        mock_db.execute.return_value = mock_result

        template = await template_service.get_template(
            mock_db, template_id=mock_template.id
        )

        assert template == mock_template

    @pytest.mark.asyncio
    async def test_get_template_by_slug(self, template_service, mock_db, mock_template):
        """Get template by slug should return template."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_template
        mock_db.execute.return_value = mock_result

        template = await template_service.get_template(mock_db, slug="test-template")

        assert template == mock_template

    @pytest.mark.asyncio
    async def test_get_template_not_found(self, template_service, mock_db):
        """Get non-existent template should raise TemplateNotFoundError."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        with pytest.raises(TemplateNotFoundError):
            await template_service.get_template(mock_db, slug="nonexistent")

    @pytest.mark.asyncio
    async def test_get_template_no_id_or_slug_raises(self, template_service, mock_db):
        """Get template without ID or slug should raise ValueError."""
        with pytest.raises(ValueError, match="Either template_id or slug must be provided"):
            await template_service.get_template(mock_db)

    @pytest.mark.asyncio
    async def test_get_private_template_wrong_user(self, template_service, mock_db, mock_template):
        """Get private template by wrong user should raise TemplateNotFoundError."""
        mock_template.is_public = False
        mock_template.is_system = False
        mock_template.created_by = uuid4()  # Different user

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_template
        mock_db.execute.return_value = mock_result

        with pytest.raises(TemplateNotFoundError):
            await template_service.get_template(
                mock_db, slug="test-template", user_id=uuid4()
            )

    @pytest.mark.asyncio
    async def test_get_private_template_correct_user(self, template_service, mock_db, mock_template):
        """Get private template by correct user should return template."""
        user_id = uuid4()
        mock_template.is_public = False
        mock_template.is_system = False
        mock_template.created_by = user_id

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_template
        mock_db.execute.return_value = mock_result

        template = await template_service.get_template(
            mock_db, slug="test-template", user_id=user_id
        )

        assert template == mock_template


class TestTemplateServiceCreateTemplate:
    """Tests for creating templates."""

    @pytest.mark.asyncio
    async def test_create_template_success(
        self, template_service, mock_db, valid_create_request
    ):
        """Successful template creation should return template."""
        user_id = uuid4()

        # Mock slug check - no existing template
        mock_slug_result = MagicMock()
        mock_slug_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_slug_result

        template = await template_service.create_template(
            mock_db, user_id, valid_create_request
        )

        assert mock_db.add.called
        assert mock_db.flush.called
        assert template.name == valid_create_request.name
        assert template.slug == valid_create_request.slug

    @pytest.mark.asyncio
    async def test_create_template_slug_exists(
        self, template_service, mock_db, valid_create_request, mock_template
    ):
        """Creating template with existing slug should raise TemplateSlugExistsError."""
        user_id = uuid4()

        # Mock slug check - existing template found
        mock_slug_result = MagicMock()
        mock_slug_result.scalar_one_or_none.return_value = mock_template
        mock_db.execute.return_value = mock_slug_result

        with pytest.raises(TemplateSlugExistsError, match="already exists"):
            await template_service.create_template(mock_db, user_id, valid_create_request)


class TestTemplateServiceUpdateTemplate:
    """Tests for updating templates."""

    @pytest.mark.asyncio
    async def test_update_template_name(self, template_service, mock_db, mock_template):
        """Updating template name should change it."""
        user_id = mock_template.created_by

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_template
        mock_db.execute.return_value = mock_result

        request = UpdateTemplateRequest(name="New Name")
        result = await template_service.update_template(
            mock_db, mock_template.id, user_id, request
        )

        assert result.name == "New Name"
        assert mock_db.flush.called

    @pytest.mark.asyncio
    async def test_update_template_wrong_user(self, template_service, mock_db, mock_template):
        """Updating template by wrong user should raise TemplatePermissionError."""
        wrong_user_id = uuid4()

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_template
        mock_db.execute.return_value = mock_result

        request = UpdateTemplateRequest(name="New Name")

        with pytest.raises(TemplatePermissionError, match="don't have permission"):
            await template_service.update_template(
                mock_db, mock_template.id, wrong_user_id, request
            )

    @pytest.mark.asyncio
    async def test_update_system_template_non_admin(self, template_service, mock_db, mock_template):
        """Updating system template by non-admin should raise TemplatePermissionError."""
        mock_template.is_system = True
        user_id = mock_template.created_by

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_template
        mock_db.execute.return_value = mock_result

        request = UpdateTemplateRequest(name="New Name")

        with pytest.raises(TemplatePermissionError, match="administrators"):
            await template_service.update_template(
                mock_db, mock_template.id, user_id, request
            )

    @pytest.mark.asyncio
    async def test_update_system_template_admin(self, template_service, mock_db, mock_template):
        """Updating system template by admin should succeed."""
        mock_template.is_system = True

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_template
        mock_db.execute.return_value = mock_result

        request = UpdateTemplateRequest(name="New Name")
        result = await template_service.update_template(
            mock_db, mock_template.id, uuid4(), request, is_admin=True
        )

        assert result.name == "New Name"


class TestTemplateServiceDeleteTemplate:
    """Tests for deleting templates."""

    @pytest.mark.asyncio
    async def test_delete_template_success(self, template_service, mock_db, mock_template):
        """Deleting template should set is_active to False."""
        user_id = mock_template.created_by

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_template
        mock_db.execute.return_value = mock_result

        await template_service.delete_template(mock_db, mock_template.id, user_id)

        assert mock_template.is_active is False
        assert mock_db.flush.called

    @pytest.mark.asyncio
    async def test_delete_template_wrong_user(self, template_service, mock_db, mock_template):
        """Deleting template by wrong user should raise TemplatePermissionError."""
        wrong_user_id = uuid4()

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_template
        mock_db.execute.return_value = mock_result

        with pytest.raises(TemplatePermissionError, match="don't have permission"):
            await template_service.delete_template(
                mock_db, mock_template.id, wrong_user_id
            )

    @pytest.mark.asyncio
    async def test_delete_system_template_non_admin(self, template_service, mock_db, mock_template):
        """Deleting system template by non-admin should raise TemplatePermissionError."""
        mock_template.is_system = True
        user_id = mock_template.created_by

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_template
        mock_db.execute.return_value = mock_result

        with pytest.raises(TemplatePermissionError, match="cannot be deleted"):
            await template_service.delete_template(mock_db, mock_template.id, user_id)


class TestTemplateServiceDuplicateTemplate:
    """Tests for duplicating templates."""

    @pytest.mark.asyncio
    async def test_duplicate_template_success(self, template_service, mock_db, mock_template):
        """Duplicating template should create a new copy."""
        user_id = uuid4()

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_template
        mock_db.execute.return_value = mock_result

        duplicate = await template_service.duplicate_template(
            mock_db, mock_template.id, user_id
        )

        assert mock_db.add.called
        assert mock_db.flush.called
        assert duplicate.name.startswith("Copy of")
        assert duplicate.is_public is False  # Duplicates start private
        assert duplicate.is_system is False

    @pytest.mark.asyncio
    async def test_duplicate_template_custom_name(self, template_service, mock_db, mock_template):
        """Duplicating template with custom name should use it."""
        user_id = uuid4()

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_template
        mock_db.execute.return_value = mock_result

        duplicate = await template_service.duplicate_template(
            mock_db, mock_template.id, user_id,
            new_name="My Custom Template",
            new_slug="my-custom-template"
        )

        assert duplicate.name == "My Custom Template"
        assert duplicate.slug == "my-custom-template"


class TestTemplateServiceExecuteTemplate:
    """Tests for executing templates."""

    @pytest.mark.asyncio
    async def test_execute_template_success(self, template_service, mock_db, mock_template):
        """Executing template should create execution record."""
        user_id = uuid4()

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_template
        mock_db.execute.return_value = mock_result

        request = ExecuteTemplateRequest(
            template_slug="test-template",
            inputs={"name": "Test Input"},
        )

        execution = await template_service.execute_template(mock_db, user_id, request)

        assert mock_db.add.called
        assert mock_db.flush.called
        assert execution.status == ExecutionStatus.PENDING.value
        assert execution.inputs == {"name": "Test Input"}
        assert mock_template.use_count == 1  # Incremented

    @pytest.mark.asyncio
    async def test_execute_template_missing_required_field(
        self, template_service, mock_db, mock_template
    ):
        """Executing template without required field should raise TemplateValidationError."""
        user_id = uuid4()

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_template
        mock_db.execute.return_value = mock_result

        request = ExecuteTemplateRequest(
            template_slug="test-template",
            inputs={"other_field": "value"},  # Missing required "name" field
        )

        with pytest.raises(TemplateValidationError, match="is required"):
            await template_service.execute_template(mock_db, user_id, request)


class TestTemplateServiceValidateInputs:
    """Tests for input validation."""

    def test_validate_required_field_missing(self, template_service, valid_definition):
        """Missing required field should raise error."""
        inputs = {"radius": 1000}  # Missing business_name

        with pytest.raises(TemplateValidationError, match="is required"):
            template_service._validate_inputs(valid_definition, inputs)

    def test_validate_required_field_empty_string(self, template_service, valid_definition):
        """Empty string for required field should raise error."""
        inputs = {"business_name": "   ", "radius": 1000}

        with pytest.raises(TemplateValidationError, match="is required"):
            template_service._validate_inputs(valid_definition, inputs)

    def test_validate_min_length(self, template_service, valid_definition):
        """String shorter than min_length should raise error."""
        # min_length is 1, so empty after strip fails the required check
        inputs = {"business_name": "", "radius": 1000}

        with pytest.raises(TemplateValidationError, match="is required"):
            template_service._validate_inputs(valid_definition, inputs)

    def test_validate_min_value(self, template_service, valid_definition):
        """Number less than min_value should raise error."""
        inputs = {"business_name": "Test", "radius": 50}  # min is 100

        with pytest.raises(TemplateValidationError, match="must be at least"):
            template_service._validate_inputs(valid_definition, inputs)

    def test_validate_max_value(self, template_service, valid_definition):
        """Number greater than max_value should raise error."""
        inputs = {"business_name": "Test", "radius": 20000}  # max is 10000

        with pytest.raises(TemplateValidationError, match="must be at most"):
            template_service._validate_inputs(valid_definition, inputs)

    def test_validate_success(self, template_service, valid_definition):
        """Valid inputs should not raise error."""
        inputs = {"business_name": "Test Business", "radius": 1000}

        # Should not raise
        template_service._validate_inputs(valid_definition, inputs)


class TestTemplateServiceGetExecution:
    """Tests for getting template executions."""

    @pytest.mark.asyncio
    async def test_get_execution_success(self, template_service, mock_db):
        """Get execution by ID should return execution."""
        user_id = uuid4()
        execution_id = uuid4()

        mock_execution = MagicMock(spec=TemplateExecution)
        mock_execution.id = execution_id
        mock_execution.user_id = user_id

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_execution
        mock_db.execute.return_value = mock_result

        execution = await template_service.get_execution(mock_db, execution_id, user_id)

        assert execution == mock_execution

    @pytest.mark.asyncio
    async def test_get_execution_not_found(self, template_service, mock_db):
        """Get non-existent execution should raise TemplateNotFoundError."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        with pytest.raises(TemplateNotFoundError, match="not found"):
            await template_service.get_execution(mock_db, uuid4(), uuid4())


class TestTemplateServiceListExecutions:
    """Tests for listing template executions."""

    @pytest.mark.asyncio
    async def test_list_executions(self, template_service, mock_db):
        """List executions should return user's executions."""
        user_id = uuid4()

        mock_execution = MagicMock(spec=TemplateExecution)
        mock_executions_result = MagicMock()
        mock_executions_result.scalars.return_value.all.return_value = [mock_execution]

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 1

        mock_db.execute.side_effect = [mock_count_result, mock_executions_result]

        executions, total = await template_service.list_executions(mock_db, user_id)

        assert len(executions) == 1
        assert total == 1


class TestTemplateServiceUpdateExecutionStatus:
    """Tests for updating execution status."""

    @pytest.mark.asyncio
    async def test_update_status_running(self, template_service, mock_db):
        """Update to running status should work."""
        execution_id = uuid4()

        mock_execution = MagicMock(spec=TemplateExecution)
        mock_execution.id = execution_id

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_execution
        mock_db.execute.return_value = mock_result

        result = await template_service.update_execution_status(
            mock_db, execution_id, ExecutionStatus.RUNNING
        )

        assert result.status == ExecutionStatus.RUNNING.value
        assert mock_db.flush.called

    @pytest.mark.asyncio
    async def test_update_status_completed(self, template_service, mock_db):
        """Update to completed status should set completed_at."""
        execution_id = uuid4()

        mock_execution = MagicMock(spec=TemplateExecution)
        mock_execution.id = execution_id
        mock_execution.completed_at = None

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_execution
        mock_db.execute.return_value = mock_result

        result = await template_service.update_execution_status(
            mock_db, execution_id, ExecutionStatus.COMPLETED,
            result_summary={"count": 10}
        )

        assert result.status == ExecutionStatus.COMPLETED.value
        assert result.result_summary == {"count": 10}
        assert result.completed_at is not None

    @pytest.mark.asyncio
    async def test_update_status_failed(self, template_service, mock_db):
        """Update to failed status should set error message."""
        execution_id = uuid4()

        mock_execution = MagicMock(spec=TemplateExecution)
        mock_execution.id = execution_id
        mock_execution.completed_at = None

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_execution
        mock_db.execute.return_value = mock_result

        result = await template_service.update_execution_status(
            mock_db, execution_id, ExecutionStatus.FAILED,
            error_message="Something went wrong"
        )

        assert result.status == ExecutionStatus.FAILED.value
        assert result.error_message == "Something went wrong"
        assert result.completed_at is not None


class TestTemplateServiceGetCategories:
    """Tests for getting template categories."""

    @pytest.mark.asyncio
    async def test_get_categories(self, template_service):
        """Get categories should return all categories."""
        categories = await template_service.get_categories()

        assert "retail_real_estate" in categories
        assert "logistics_operations" in categories
        assert "marketing_sales" in categories


class TestTemplateServiceGetFeaturedTemplates:
    """Tests for getting featured templates."""

    @pytest.mark.asyncio
    async def test_get_featured_templates(self, template_service, mock_db, mock_template):
        """Get featured templates should return featured templates."""
        mock_template.featured_order = 1

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_template]
        mock_db.execute.return_value = mock_result

        templates = await template_service.get_featured_templates(mock_db)

        assert len(templates) == 1
        assert templates[0] == mock_template


class TestTemplateServiceSingleton:
    """Tests for template service singleton pattern."""

    def test_get_template_service_returns_same_instance(self):
        """get_template_service should return the same instance."""
        # Clear the cache first
        get_template_service.cache_clear()

        service1 = get_template_service()
        service2 = get_template_service()

        assert service1 is service2

    def test_get_template_service_returns_template_service_instance(self):
        """get_template_service should return TemplateService instance."""
        service = get_template_service()

        assert isinstance(service, TemplateService)
