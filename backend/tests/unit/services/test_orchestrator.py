"""
Query Orchestrator Tests - Verify user layer integration in query flow.

These tests verify that the orchestrator correctly:
1. Fetches user layers and allowed tables
2. Passes layer info to LLM for prompt building
3. Passes allowed tables to SQL validator
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from app.services.orchestrator import QueryOrchestrator
from app.services.llm.prompts import LayerInfo
from app.schemas.query import QueryIntent


class TestOrchestratorUserLayers:
    """Test orchestrator's handling of user layers."""

    @pytest.fixture
    def mock_db(self):
        """Create a mock database session."""
        return AsyncMock()

    @pytest.fixture
    def mock_user_layer_record(self):
        """Create a mock UserLayer record."""
        layer = MagicMock()
        layer.display_name = "My Coffee Shops"
        layer.description = "Favorite coffee shops"
        layer.geometry_type = "Point"
        layer.columns = [
            {"name": "name", "type": "string", "nullable": False},
            {"name": "rating", "type": "float", "nullable": True},
        ]
        layer.get_table_name.return_value = "geo_user_abc12345_coffee"
        return layer

    @pytest.fixture
    def sample_query_intent(self):
        """Create a sample QueryIntent."""
        return QueryIntent(
            action="select",
            target_layer="geo_parks",
            columns=["*"],
            limit=100,
        )

    @pytest.mark.asyncio
    async def test_orchestrator_fetches_user_layers(self, mock_db, mock_user_layer_record):
        """Orchestrator should fetch user's layers when user_id is provided."""
        orchestrator = QueryOrchestrator()
        user_id = uuid4()

        with patch.object(orchestrator.layer_service, "get_user_layers", new_callable=AsyncMock) as mock_get_layers, \
             patch.object(orchestrator.layer_service, "get_allowed_tables", new_callable=AsyncMock) as mock_get_allowed, \
             patch.object(orchestrator.openai_service, "parse_query", new_callable=AsyncMock) as mock_parse, \
             patch.object(orchestrator.query_builder, "build") as mock_build, \
             patch.object(orchestrator.sql_validator, "validate") as mock_validate, \
             patch.object(orchestrator, "_execute_query", new_callable=AsyncMock) as mock_exec, \
             patch.object(orchestrator.openai_service, "generate_explanation", new_callable=AsyncMock) as mock_explain, \
             patch.object(orchestrator.openai_service, "generate_suggestions", new_callable=AsyncMock) as mock_suggest:

            # Setup mocks
            mock_get_layers.return_value = [mock_user_layer_record]
            mock_get_allowed.return_value = frozenset(["geo_parks", "geo_user_abc12345_coffee"])
            mock_parse.return_value = QueryIntent(
                action="select",
                target_layer="geo_parks",
                columns=["*"],
                limit=100,
            )
            mock_build.return_value = ("SELECT * FROM geo_parks LIMIT 100", {})
            mock_validate.return_value = MagicMock(is_valid=True)
            mock_exec.return_value = ({"type": "FeatureCollection", "features": []}, 0)
            mock_explain.return_value = "No results found."
            mock_suggest.return_value = ["Try another query"]

            # Execute
            await orchestrator.execute(
                natural_query="Show all parks",
                db=mock_db,
                user_id=user_id,
            )

            # Verify layer service was called
            mock_get_layers.assert_called_once_with(mock_db, user_id)
            mock_get_allowed.assert_called_once_with(mock_db, user_id)

    @pytest.mark.asyncio
    async def test_orchestrator_passes_layers_to_llm(self, mock_db, mock_user_layer_record):
        """Orchestrator should pass user layers to LLM parse_query."""
        orchestrator = QueryOrchestrator()
        user_id = uuid4()

        with patch.object(orchestrator.layer_service, "get_user_layers", new_callable=AsyncMock) as mock_get_layers, \
             patch.object(orchestrator.layer_service, "get_allowed_tables", new_callable=AsyncMock) as mock_get_allowed, \
             patch.object(orchestrator.openai_service, "parse_query", new_callable=AsyncMock) as mock_parse, \
             patch.object(orchestrator.query_builder, "build") as mock_build, \
             patch.object(orchestrator.sql_validator, "validate") as mock_validate, \
             patch.object(orchestrator, "_execute_query", new_callable=AsyncMock) as mock_exec, \
             patch.object(orchestrator.openai_service, "generate_explanation", new_callable=AsyncMock) as mock_explain, \
             patch.object(orchestrator.openai_service, "generate_suggestions", new_callable=AsyncMock) as mock_suggest:

            # Setup mocks
            mock_get_layers.return_value = [mock_user_layer_record]
            mock_get_allowed.return_value = frozenset(["geo_parks", "geo_user_abc12345_coffee"])
            mock_parse.return_value = QueryIntent(
                action="select",
                target_layer="geo_parks",
                columns=["*"],
                limit=100,
            )
            mock_build.return_value = ("SELECT * FROM geo_parks LIMIT 100", {})
            mock_validate.return_value = MagicMock(is_valid=True)
            mock_exec.return_value = ({"type": "FeatureCollection", "features": []}, 0)
            mock_explain.return_value = "No results found."
            mock_suggest.return_value = ["Try another query"]

            # Execute
            await orchestrator.execute(
                natural_query="Show all parks",
                db=mock_db,
                user_id=user_id,
            )

            # Verify parse_query was called with user_layers
            call_args = mock_parse.call_args
            assert call_args is not None
            # The third argument should be the user_layers list
            user_layers_arg = call_args[0][2] if len(call_args[0]) > 2 else call_args[1].get("user_layers")
            assert user_layers_arg is not None
            assert len(user_layers_arg) == 1
            assert isinstance(user_layers_arg[0], LayerInfo)
            assert user_layers_arg[0].table_name == "geo_user_abc12345_coffee"

    @pytest.mark.asyncio
    async def test_orchestrator_passes_allowed_tables_to_validator(self, mock_db, mock_user_layer_record):
        """Orchestrator should pass allowed tables to SQL validator."""
        orchestrator = QueryOrchestrator()
        user_id = uuid4()
        expected_allowed = frozenset(["geo_parks", "geo_user_abc12345_coffee"])

        with patch.object(orchestrator.layer_service, "get_user_layers", new_callable=AsyncMock) as mock_get_layers, \
             patch.object(orchestrator.layer_service, "get_allowed_tables", new_callable=AsyncMock) as mock_get_allowed, \
             patch.object(orchestrator.openai_service, "parse_query", new_callable=AsyncMock) as mock_parse, \
             patch.object(orchestrator.query_builder, "build") as mock_build, \
             patch.object(orchestrator.sql_validator, "validate") as mock_validate, \
             patch.object(orchestrator, "_execute_query", new_callable=AsyncMock) as mock_exec, \
             patch.object(orchestrator.openai_service, "generate_explanation", new_callable=AsyncMock) as mock_explain, \
             patch.object(orchestrator.openai_service, "generate_suggestions", new_callable=AsyncMock) as mock_suggest:

            # Setup mocks
            mock_get_layers.return_value = [mock_user_layer_record]
            mock_get_allowed.return_value = expected_allowed
            mock_parse.return_value = QueryIntent(
                action="select",
                target_layer="geo_parks",
                columns=["*"],
                limit=100,
            )
            mock_build.return_value = ("SELECT * FROM geo_parks LIMIT 100", {})
            mock_validate.return_value = MagicMock(is_valid=True)
            mock_exec.return_value = ({"type": "FeatureCollection", "features": []}, 0)
            mock_explain.return_value = "No results found."
            mock_suggest.return_value = ["Try another query"]

            # Execute
            await orchestrator.execute(
                natural_query="Show all parks",
                db=mock_db,
                user_id=user_id,
            )

            # Verify validator was called with allowed_tables
            mock_validate.assert_called_once()
            call_args = mock_validate.call_args
            assert call_args[0][1] == expected_allowed or call_args[1].get("allowed_tables") == expected_allowed

    @pytest.mark.asyncio
    async def test_orchestrator_works_without_user_id(self, mock_db):
        """Orchestrator should work without user_id (uses defaults)."""
        orchestrator = QueryOrchestrator()

        with patch.object(orchestrator.layer_service, "get_user_layers", new_callable=AsyncMock) as mock_get_layers, \
             patch.object(orchestrator.layer_service, "get_allowed_tables", new_callable=AsyncMock) as mock_get_allowed, \
             patch.object(orchestrator.openai_service, "parse_query", new_callable=AsyncMock) as mock_parse, \
             patch.object(orchestrator.query_builder, "build") as mock_build, \
             patch.object(orchestrator.sql_validator, "validate") as mock_validate, \
             patch.object(orchestrator, "_execute_query", new_callable=AsyncMock) as mock_exec, \
             patch.object(orchestrator.openai_service, "generate_explanation", new_callable=AsyncMock) as mock_explain, \
             patch.object(orchestrator.openai_service, "generate_suggestions", new_callable=AsyncMock) as mock_suggest:

            # Setup mocks
            mock_parse.return_value = QueryIntent(
                action="select",
                target_layer="geo_parks",
                columns=["*"],
                limit=100,
            )
            mock_build.return_value = ("SELECT * FROM geo_parks LIMIT 100", {})
            mock_validate.return_value = MagicMock(is_valid=True)
            mock_exec.return_value = ({"type": "FeatureCollection", "features": []}, 0)
            mock_explain.return_value = "No results found."
            mock_suggest.return_value = ["Try another query"]

            # Execute without user_id
            result = await orchestrator.execute(
                natural_query="Show all parks",
                db=mock_db,
                user_id=None,
            )

            # Should not call layer service
            mock_get_layers.assert_not_called()
            mock_get_allowed.assert_not_called()

            # Should pass None to validator
            mock_validate.assert_called_once()
            call_args = mock_validate.call_args
            allowed_tables_arg = call_args[0][1] if len(call_args[0]) > 1 else call_args[1].get("allowed_tables")
            assert allowed_tables_arg is None

    @pytest.mark.asyncio
    async def test_orchestrator_handles_empty_user_layers(self, mock_db):
        """Orchestrator should handle users with no uploaded layers."""
        orchestrator = QueryOrchestrator()
        user_id = uuid4()

        with patch.object(orchestrator.layer_service, "get_user_layers", new_callable=AsyncMock) as mock_get_layers, \
             patch.object(orchestrator.layer_service, "get_allowed_tables", new_callable=AsyncMock) as mock_get_allowed, \
             patch.object(orchestrator.openai_service, "parse_query", new_callable=AsyncMock) as mock_parse, \
             patch.object(orchestrator.query_builder, "build") as mock_build, \
             patch.object(orchestrator.sql_validator, "validate") as mock_validate, \
             patch.object(orchestrator, "_execute_query", new_callable=AsyncMock) as mock_exec, \
             patch.object(orchestrator.openai_service, "generate_explanation", new_callable=AsyncMock) as mock_explain, \
             patch.object(orchestrator.openai_service, "generate_suggestions", new_callable=AsyncMock) as mock_suggest:

            # Setup mocks - user has no layers
            mock_get_layers.return_value = []
            mock_get_allowed.return_value = frozenset(["geo_parks", "geo_restaurants"])
            mock_parse.return_value = QueryIntent(
                action="select",
                target_layer="geo_parks",
                columns=["*"],
                limit=100,
            )
            mock_build.return_value = ("SELECT * FROM geo_parks LIMIT 100", {})
            mock_validate.return_value = MagicMock(is_valid=True)
            mock_exec.return_value = ({"type": "FeatureCollection", "features": []}, 0)
            mock_explain.return_value = "No results found."
            mock_suggest.return_value = ["Try another query"]

            # Execute
            result = await orchestrator.execute(
                natural_query="Show all parks",
                db=mock_db,
                user_id=user_id,
            )

            # Should work fine
            assert result.success

            # parse_query should be called with None for user_layers
            call_args = mock_parse.call_args
            user_layers_arg = call_args[0][2] if len(call_args[0]) > 2 else call_args[1].get("user_layers")
            assert user_layers_arg is None

    @pytest.mark.asyncio
    async def test_orchestrator_returns_error_on_validation_failure(self, mock_db, mock_user_layer_record):
        """Orchestrator should return error response when validation fails."""
        orchestrator = QueryOrchestrator()
        user_id = uuid4()

        with patch.object(orchestrator.layer_service, "get_user_layers", new_callable=AsyncMock) as mock_get_layers, \
             patch.object(orchestrator.layer_service, "get_allowed_tables", new_callable=AsyncMock) as mock_get_allowed, \
             patch.object(orchestrator.openai_service, "parse_query", new_callable=AsyncMock) as mock_parse, \
             patch.object(orchestrator.query_builder, "build") as mock_build, \
             patch.object(orchestrator.sql_validator, "validate") as mock_validate:

            # Setup mocks
            mock_get_layers.return_value = []
            mock_get_allowed.return_value = frozenset(["geo_parks"])
            mock_parse.return_value = QueryIntent(
                action="select",
                target_layer="geo_unauthorized_table",
                columns=["*"],
                limit=100,
            )
            mock_build.return_value = ("SELECT * FROM geo_unauthorized_table LIMIT 100", {})

            # Validation fails
            validation_result = MagicMock()
            validation_result.is_valid = False
            validation_result.error = "Table not allowed: geo_unauthorized_table"
            mock_validate.return_value = validation_result

            # Execute
            result = await orchestrator.execute(
                natural_query="Show unauthorized data",
                db=mock_db,
                user_id=user_id,
            )

            # Should return error
            assert not result.success
            assert "security" in result.explanation.lower() or "blocked" in result.explanation.lower()


class TestOrchestratorLayerInfoConversion:
    """Test conversion of UserLayer records to LayerInfo."""

    def test_converts_user_layer_to_layer_info(self):
        """Should correctly convert UserLayer record to LayerInfo."""
        # Create a mock UserLayer
        user_layer = MagicMock()
        user_layer.display_name = "Test Layer"
        user_layer.description = "A test layer"
        user_layer.geometry_type = "Point"
        user_layer.columns = [
            {"name": "name", "type": "string", "nullable": False},
            {"name": "value", "type": "float", "nullable": True},
        ]
        user_layer.get_table_name.return_value = "geo_user_test123_test"

        # Convert (simulating what orchestrator does)
        layer_info = LayerInfo(
            table_name=user_layer.get_table_name(),
            display_name=user_layer.display_name,
            description=user_layer.description,
            geometry_type=user_layer.geometry_type,
            columns=user_layer.columns or [],
        )

        assert layer_info.table_name == "geo_user_test123_test"
        assert layer_info.display_name == "Test Layer"
        assert layer_info.description == "A test layer"
        assert layer_info.geometry_type == "Point"
        assert len(layer_info.columns) == 2

    def test_handles_none_columns(self):
        """Should handle layers with None columns."""
        user_layer = MagicMock()
        user_layer.display_name = "Empty Layer"
        user_layer.description = None
        user_layer.geometry_type = "Polygon"
        user_layer.columns = None
        user_layer.get_table_name.return_value = "geo_user_test_empty"

        layer_info = LayerInfo(
            table_name=user_layer.get_table_name(),
            display_name=user_layer.display_name,
            description=user_layer.description,
            geometry_type=user_layer.geometry_type,
            columns=user_layer.columns or [],
        )

        assert layer_info.columns == []
        assert layer_info.description is None
