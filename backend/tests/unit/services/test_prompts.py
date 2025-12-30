"""
LLM Prompt Tests - Verify dynamic prompt building for user layers.
"""

from app.services.llm.prompts import (
    LayerInfo,
    build_context_aware_prompt,
    build_layer_descriptions,
    build_target_layer_enum,
    format_layer_description,
)


class TestLayerInfo:
    """Test LayerInfo dataclass."""

    def test_layer_info_creation(self):
        """LayerInfo should store layer metadata correctly."""
        layer = LayerInfo(
            table_name="geo_user_abc12345_coffee",
            display_name="Coffee Shops",
            description="Local coffee shops",
            geometry_type="Point",
            columns=[
                {"name": "name", "type": "string", "nullable": False},
                {"name": "rating", "type": "float", "nullable": True},
            ],
        )

        assert layer.table_name == "geo_user_abc12345_coffee"
        assert layer.display_name == "Coffee Shops"
        assert layer.description == "Local coffee shops"
        assert layer.geometry_type == "Point"
        assert len(layer.columns) == 2


class TestFormatLayerDescription:
    """Test single layer description formatting."""

    def test_formats_basic_layer(self):
        """Should format a basic layer description."""
        layer = LayerInfo(
            table_name="geo_user_test_layer",
            display_name="Test Layer",
            description="A test layer",
            geometry_type="Point",
            columns=[
                {"name": "id", "type": "integer", "nullable": False},
                {"name": "name", "type": "string", "nullable": False},
            ],
        )

        result = format_layer_description(layer, 1)

        assert "1. **geo_user_test_layer**" in result
        assert "Test Layer" in result
        assert "A test layer" in result
        assert "id (integer) (required)" in result
        assert "name (string) (required)" in result
        assert "geom (geometry): Point" in result

    def test_handles_nullable_columns(self):
        """Should indicate nullable columns correctly."""
        layer = LayerInfo(
            table_name="geo_user_test",
            display_name="Test",
            description="Test",
            geometry_type="Polygon",
            columns=[
                {"name": "required_field", "type": "string", "nullable": False},
                {"name": "optional_field", "type": "string", "nullable": True},
            ],
        )

        result = format_layer_description(layer, 1)

        assert "(required)" in result
        # nullable columns don't have the (required) marker

    def test_handles_no_description(self):
        """Should generate default description when none provided."""
        layer = LayerInfo(
            table_name="geo_user_test",
            display_name="Test",
            description=None,
            geometry_type="LineString",
            columns=[],
        )

        result = format_layer_description(layer, 1)

        assert "User-uploaded linestring data" in result


class TestBuildLayerDescriptions:
    """Test layer descriptions section building."""

    def test_defaults_only(self):
        """Should include default layers when no user layers."""
        result = build_layer_descriptions()

        assert "geo_parks" in result
        assert "geo_restaurants" in result
        assert "geo_hospitals" in result
        assert "geo_districts" in result
        assert "geo_flood_zones" in result

    def test_with_user_layers(self):
        """Should include both default and user layers."""
        user_layers = [
            LayerInfo(
                table_name="geo_user_abc_stores",
                display_name="My Stores",
                description="Store locations",
                geometry_type="Point",
                columns=[{"name": "name", "type": "string", "nullable": False}],
            )
        ]

        result = build_layer_descriptions(user_layers)

        # Should have defaults
        assert "geo_parks" in result
        # Should have user layer
        assert "geo_user_abc_stores" in result
        assert "My Stores" in result
        assert "Your Uploaded Layers" in result

    def test_user_layers_only(self):
        """Should include only user layers when include_defaults=False."""
        user_layers = [
            LayerInfo(
                table_name="geo_user_test",
                display_name="Test",
                description="Test",
                geometry_type="Point",
                columns=[],
            )
        ]

        result = build_layer_descriptions(user_layers, include_defaults=False)

        assert "geo_parks" not in result
        assert "geo_user_test" in result

    def test_multiple_user_layers(self):
        """Should handle multiple user layers."""
        user_layers = [
            LayerInfo(
                table_name="geo_user_abc_layer1",
                display_name="Layer 1",
                description="First layer",
                geometry_type="Point",
                columns=[],
            ),
            LayerInfo(
                table_name="geo_user_abc_layer2",
                display_name="Layer 2",
                description="Second layer",
                geometry_type="Polygon",
                columns=[],
            ),
        ]

        result = build_layer_descriptions(user_layers)

        assert "geo_user_abc_layer1" in result
        assert "geo_user_abc_layer2" in result
        assert "Layer 1" in result
        assert "Layer 2" in result


class TestBuildTargetLayerEnum:
    """Test target_layer enum building."""

    def test_defaults_only(self):
        """Should return default layers as pipe-separated string."""
        result = build_target_layer_enum()

        assert "geo_parks" in result
        assert "|" in result
        assert result.count("|") == 4  # 5 layers = 4 separators

    def test_with_user_layers(self):
        """Should include user layers in enum."""
        user_layers = [
            LayerInfo(
                table_name="geo_user_abc_custom",
                display_name="Custom",
                description="Custom layer",
                geometry_type="Point",
                columns=[],
            )
        ]

        result = build_target_layer_enum(user_layers)

        assert "geo_user_abc_custom" in result
        assert "geo_parks" in result

    def test_user_layers_only(self):
        """Should return only user layers when include_defaults=False."""
        user_layers = [
            LayerInfo(
                table_name="geo_user_test",
                display_name="Test",
                description="Test",
                geometry_type="Point",
                columns=[],
            )
        ]

        result = build_target_layer_enum(user_layers, include_defaults=False)

        assert result == "geo_user_test"


class TestBuildContextAwarePrompt:
    """Test full prompt building."""

    def test_basic_prompt(self):
        """Should build a basic prompt with default layers."""
        result = build_context_aware_prompt()

        assert "GIS query parser" in result
        assert "Available Layers" in result
        assert "geo_parks" in result
        assert "QueryIntent" in result

    def test_with_user_layers(self):
        """Should include user layers in prompt."""
        user_layers = [
            LayerInfo(
                table_name="geo_user_abc_coffee",
                display_name="Coffee Shops",
                description="Local coffee shops",
                geometry_type="Point",
                columns=[
                    {"name": "name", "type": "string", "nullable": False},
                    {"name": "rating", "type": "float", "nullable": True},
                ],
            )
        ]

        result = build_context_aware_prompt(user_layers=user_layers)

        # Should have user layer in descriptions
        assert "geo_user_abc_coffee" in result
        assert "Coffee Shops" in result
        # Should have user layer in target_layer enum
        assert "geo_user_abc_coffee" in result

    def test_with_conversation_context(self):
        """Should include conversation context."""
        context = "Previous query: Show all parks\nFound: 15 parks"

        result = build_context_aware_prompt(conversation_context=context)

        assert "Follow-up Query Rules" in result
        assert "Previous query" in result
        assert "15 parks" in result

    def test_with_both_user_layers_and_context(self):
        """Should handle both user layers and conversation context."""
        user_layers = [
            LayerInfo(
                table_name="geo_user_test",
                display_name="Test",
                description="Test",
                geometry_type="Point",
                columns=[],
            )
        ]
        context = "Previous: Show parks"

        result = build_context_aware_prompt(
            conversation_context=context,
            user_layers=user_layers,
        )

        assert "geo_user_test" in result
        assert "Previous: Show parks" in result

    def test_prompt_contains_spatial_predicates(self):
        """Prompt should include spatial predicate documentation."""
        result = build_context_aware_prompt()

        assert "dwithin" in result
        assert "within" in result
        assert "intersects" in result
        assert "contains" in result

    def test_prompt_contains_examples(self):
        """Prompt should include query examples."""
        result = build_context_aware_prompt()

        assert "Show all parks" in result
        assert "Find restaurants within" in result

    def test_target_layer_enum_updated_with_user_layers(self):
        """Target layer enum in schema should include user layers."""
        user_layers = [
            LayerInfo(
                table_name="geo_user_abc_mydata",
                display_name="My Data",
                description="Custom data",
                geometry_type="Point",
                columns=[],
            )
        ]

        result = build_context_aware_prompt(user_layers=user_layers)

        # The schema section should have the updated enum
        assert "geo_user_abc_mydata" in result
        # Should be in the target_layer line
        assert "geo_parks|geo_restaurants|geo_hospitals|geo_districts|geo_flood_zones|geo_user_abc_mydata" in result


class TestSpatialQueryPrompts:
    """Test prompt building for spatial queries with user layers."""

    def test_prompt_includes_spatial_examples_when_user_has_layers(self):
        """Prompt should include spatial query examples when user has layers."""
        user_layers = [
            LayerInfo(
                table_name="geo_user_test_stores",
                display_name="My Stores",
                description="Store locations",
                geometry_type="Point",
                columns=[{"name": "name", "type": "string", "nullable": False}],
            )
        ]

        prompt = build_context_aware_prompt(user_layers=user_layers)

        # Should include spatial query guidance
        assert "Spatial Queries with Your Uploaded Layers" in prompt
        assert "reference_layer" in prompt
        assert "geo_user_" in prompt

    def test_prompt_excludes_spatial_examples_when_no_layers(self):
        """Prompt should not include user spatial examples when no user layers."""
        prompt = build_context_aware_prompt(user_layers=None)

        # Should not include user layer spatial examples
        assert "Spatial Queries with Your Uploaded Layers" not in prompt

    def test_prompt_includes_all_spatial_predicate_examples(self):
        """Prompt should include examples for all spatial predicates."""
        user_layers = [
            LayerInfo(
                table_name="geo_user_test",
                display_name="Test",
                description="Test",
                geometry_type="Point",
                columns=[],
            )
        ]

        prompt = build_context_aware_prompt(user_layers=user_layers)

        # Check for different predicate examples
        assert "dwithin" in prompt
        assert "within" in prompt
        # Examples should demonstrate different query patterns
        assert "Find default features near your uploaded points" in prompt
        assert "Find your uploaded features within default boundaries" in prompt
        assert "Use your uploaded polygons as spatial filters" in prompt
        assert "Combine two of your uploaded layers" in prompt

    def test_prompt_includes_important_note_about_my_keyword(self):
        """Prompt should include guidance about 'my' keyword mapping to user layers."""
        user_layers = [
            LayerInfo(
                table_name="geo_user_test",
                display_name="Test",
                description="Test",
                geometry_type="Point",
                columns=[],
            )
        ]

        prompt = build_context_aware_prompt(user_layers=user_layers)

        # Should include the important note about "my" keyword
        assert "Important" in prompt
        assert "my [something]" in prompt or '"my"' in prompt


class TestPromptSecurityConsiderations:
    """Test that prompts don't expose sensitive information."""

    def test_no_sql_injection_in_layer_names(self):
        """Layer names in prompt should be safe strings."""
        # Attempt to inject via layer name (should be sanitized by layer service)
        layer = LayerInfo(
            table_name="geo_user_test_layer",  # Already sanitized
            display_name="Normal Name",
            description="Normal description",
            geometry_type="Point",
            columns=[],
        )

        result = format_layer_description(layer, 1)

        # Should not contain injection attempts
        assert "DROP" not in result
        assert ";" not in result

    def test_columns_are_escaped(self):
        """Column information should be safe."""
        layer = LayerInfo(
            table_name="geo_user_test",
            display_name="Test",
            description="Test",
            geometry_type="Point",
            columns=[
                {"name": "normal_column", "type": "string", "nullable": True},
            ],
        )

        result = format_layer_description(layer, 1)

        # Should have the column properly formatted
        assert "normal_column" in result
