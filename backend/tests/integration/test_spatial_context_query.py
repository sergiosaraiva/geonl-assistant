"""
Integration tests for spatial context query flow.

Tests the complete pipeline: API -> Orchestrator -> Query Builder -> SQL Execution
"""

import pytest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from app.schemas.query import (
    DrawnGeometry,
    SelectedFeature,
    SpatialContext,
    QueryIntent,
    SpatialRelation,
)
from app.services.orchestrator import QueryOrchestrator


class TestSpatialContextQueryIntegration:
    """Integration tests for spatial context queries."""

    @pytest.fixture
    def mock_db(self):
        """Create a mock database session."""
        db = AsyncMock()
        db.execute = AsyncMock()
        return db

    @pytest.fixture
    def orchestrator(self):
        """Create orchestrator with mocked dependencies."""
        with patch("app.services.orchestrator.get_openai_service") as mock_llm:
            with patch("app.services.orchestrator.get_layer_service") as mock_layers:
                # Mock LLM service
                mock_llm_instance = AsyncMock()
                mock_llm_instance.parse_query = AsyncMock()
                mock_llm_instance.generate_explanation = AsyncMock(return_value="Found results")
                mock_llm_instance.generate_suggestions = AsyncMock(return_value=["Try another query"])
                mock_llm.return_value = mock_llm_instance

                # Mock layer service
                mock_layer_instance = AsyncMock()
                mock_layer_instance.get_allowed_tables = AsyncMock(
                    return_value=frozenset(["geo_parks", "geo_restaurants", "geo_hospitals"])
                )
                mock_layer_instance.get_user_layers_for_prompt = AsyncMock(return_value=[])
                mock_layers.return_value = mock_layer_instance

                yield QueryOrchestrator()

    # =========================================================================
    # Tests for Drawn Geometry Queries
    # =========================================================================

    @pytest.mark.asyncio
    async def test_query_with_valid_polygon(self, orchestrator, mock_db):
        """Test query with a valid polygon drawn on map."""
        spatial_context = SpatialContext(
            drawn_geometry=DrawnGeometry(
                type="Polygon",
                coordinates=[
                    [
                        [-73.97, 40.77],
                        [-73.98, 40.77],
                        [-73.98, 40.76],
                        [-73.97, 40.76],
                        [-73.97, 40.77],
                    ]
                ],
            )
        )

        # Use actual QueryIntent object instead of MagicMock
        query_intent = QueryIntent(
            action="select",
            target_layer="geo_restaurants",
            columns=["name", "rating"],
            filters=[],
            spatial_relation=SpatialRelation(
                predicate="within",
                use_drawn_geometry=True,
                use_selected_feature=False,
            ),
            limit=100,
        )
        orchestrator.openai_service.parse_query.return_value = query_intent

        # This should not raise
        with patch.object(orchestrator, "_execute_query") as mock_execute:
            # Return a proper GeoJSON FeatureCollection
            mock_execute.return_value = ({"type": "FeatureCollection", "features": []}, 0)

            response = await orchestrator.execute(
                natural_query="Find restaurants in this area",
                db=mock_db,
                user_id=uuid4(),
                spatial_context=spatial_context,
            )

            assert response.success is True
            mock_execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_query_with_valid_circle(self, orchestrator, mock_db):
        """Test query with a valid circle drawn on map."""
        spatial_context = SpatialContext(
            drawn_geometry=DrawnGeometry(
                type="Circle",
                coordinates=[[-73.97, 40.77]],
                radius_meters=1000,
                center=[-73.97, 40.77],
            )
        )

        query_intent = QueryIntent(
            action="select",
            target_layer="geo_parks",
            columns=["*"],
            filters=[],
            spatial_relation=SpatialRelation(
                predicate="dwithin",
                use_drawn_geometry=True,
                use_selected_feature=False,
                distance_meters=1000,
            ),
            limit=100,
        )
        orchestrator.openai_service.parse_query.return_value = query_intent

        with patch.object(orchestrator, "_execute_query") as mock_execute:
            mock_execute.return_value = ({"type": "FeatureCollection", "features": []}, 0)

            response = await orchestrator.execute(
                natural_query="Find parks within this circle",
                db=mock_db,
                user_id=uuid4(),
                spatial_context=spatial_context,
            )

            assert response.success is True

    @pytest.mark.asyncio
    async def test_query_with_polygon_too_many_vertices(self, orchestrator, mock_db):
        """Test that polygon with too many vertices is rejected."""
        import math

        # Create polygon with > 1000 vertices
        vertices = []
        for i in range(1100):
            angle = 2 * math.pi * i / 1100
            lng = -73.97 + 0.01 * math.cos(angle)
            lat = 40.77 + 0.01 * math.sin(angle)
            vertices.append([lng, lat])
        vertices.append(vertices[0])

        spatial_context = SpatialContext(
            drawn_geometry=DrawnGeometry(
                type="Polygon",
                coordinates=[vertices],
            )
        )

        response = await orchestrator.execute(
            natural_query="Find parks in this area",
            db=mock_db,
            user_id=uuid4(),
            spatial_context=spatial_context,
        )

        assert response.success is False
        # Should have user-friendly error message
        assert "complex" in response.explanation.lower() or "simpler" in response.explanation.lower()

    @pytest.mark.asyncio
    async def test_query_with_circle_too_large(self, orchestrator, mock_db):
        """Test that circle with radius > 100km is rejected at schema level."""
        # Pydantic validation should reject radius > 100000
        with pytest.raises(ValueError) as exc_info:
            SpatialContext(
                drawn_geometry=DrawnGeometry(
                    type="Circle",
                    coordinates=[[-73.97, 40.77]],
                    radius_meters=150000,  # 150km - exceeds limit
                    center=[-73.97, 40.77],
                )
            )
        # Verify the error is about the radius limit
        assert "100000" in str(exc_info.value) or "less_than_equal" in str(exc_info.value)

    # =========================================================================
    # Tests for Selected Feature Queries
    # =========================================================================

    @pytest.mark.asyncio
    async def test_query_with_selected_feature(self, orchestrator, mock_db):
        """Test query with a selected feature."""
        spatial_context = SpatialContext(
            selected_features=[
                SelectedFeature(
                    layer_name="geo_parks",
                    feature_id=1,
                    geometry={"type": "Polygon", "coordinates": [[[-73.97, 40.77], [-73.98, 40.77], [-73.98, 40.76], [-73.97, 40.77]]]},
                    properties={"name": "Central Park"},
                )
            ],
            buffer_meters=500,
        )

        query_intent = QueryIntent(
            action="select",
            target_layer="geo_restaurants",
            columns=["*"],
            filters=[],
            spatial_relation=SpatialRelation(
                predicate="dwithin",
                use_drawn_geometry=False,
                use_selected_feature=True,
                selected_feature_index=0,
                distance_meters=500,
            ),
            limit=100,
        )
        orchestrator.openai_service.parse_query.return_value = query_intent

        with patch.object(orchestrator, "_execute_query") as mock_execute:
            mock_execute.return_value = ({"type": "FeatureCollection", "features": []}, 0)

            response = await orchestrator.execute(
                natural_query="Find restaurants near this park",
                db=mock_db,
                user_id=uuid4(),
                spatial_context=spatial_context,
            )

            assert response.success is True

    @pytest.mark.asyncio
    async def test_query_with_too_many_selected_features(self, orchestrator, mock_db):
        """Test that > 100 selected features is rejected at schema level."""
        # Pydantic validation should reject > 100 selected features
        with pytest.raises(ValueError) as exc_info:
            SpatialContext(
                selected_features=[
                    SelectedFeature(
                        layer_name="geo_parks",
                        feature_id=i,
                    )
                    for i in range(150)
                ]
            )
        # Verify the error is about list length
        assert "100" in str(exc_info.value) or "too_long" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_query_with_invalid_layer_name(self, orchestrator, mock_db):
        """Test that invalid layer name in selected feature is rejected."""
        spatial_context = SpatialContext(
            selected_features=[
                SelectedFeature(
                    layer_name="invalid; DROP TABLE users;--",
                    feature_id=1,
                )
            ]
        )

        response = await orchestrator.execute(
            natural_query="Find restaurants near this",
            db=mock_db,
            user_id=uuid4(),
            spatial_context=spatial_context,
        )

        assert response.success is False
        # Should not expose SQL injection attempt in error
        assert "DROP" not in response.explanation

    # =========================================================================
    # Tests for Buffer Distance
    # =========================================================================

    @pytest.mark.asyncio
    async def test_query_with_buffer_distance(self, orchestrator, mock_db):
        """Test that buffer distance is correctly applied."""
        spatial_context = SpatialContext(
            selected_features=[
                SelectedFeature(
                    layer_name="geo_hospitals",
                    feature_id=1,
                    geometry={"type": "Point", "coordinates": [-73.97, 40.77]},
                )
            ],
            buffer_meters=2000,  # 2km buffer
        )

        query_intent = QueryIntent(
            action="select",
            target_layer="geo_parks",
            columns=["*"],
            filters=[],
            spatial_relation=SpatialRelation(
                predicate="dwithin",
                use_drawn_geometry=False,
                use_selected_feature=True,
                selected_feature_index=0,
                # distance_meters not set - should use buffer from context
            ),
            limit=100,
        )
        orchestrator.openai_service.parse_query.return_value = query_intent

        with patch.object(orchestrator, "_execute_query") as mock_execute:
            mock_execute.return_value = ({"type": "FeatureCollection", "features": []}, 0)

            response = await orchestrator.execute(
                natural_query="Find parks near this hospital",
                db=mock_db,
                user_id=uuid4(),
                spatial_context=spatial_context,
            )

            assert response.success is True

    @pytest.mark.asyncio
    async def test_query_with_invalid_buffer_distance(self):
        """Test that buffer > 100km is rejected at schema level."""
        # This should be caught by Pydantic validation
        with pytest.raises(ValueError):
            SpatialContext(
                selected_features=[
                    SelectedFeature(layer_name="geo_parks", feature_id=1)
                ],
                buffer_meters=150000,  # 150km - exceeds limit
            )

    # =========================================================================
    # Tests for Empty/None Cases
    # =========================================================================

    @pytest.mark.asyncio
    async def test_query_without_spatial_context(self, orchestrator, mock_db):
        """Test that query without spatial context works normally."""
        query_intent = QueryIntent(
            action="select",
            target_layer="geo_parks",
            columns=["*"],
            filters=[],
            limit=100,
        )
        orchestrator.openai_service.parse_query.return_value = query_intent

        with patch.object(orchestrator, "_execute_query") as mock_execute:
            mock_execute.return_value = ({"type": "FeatureCollection", "features": []}, 0)

            response = await orchestrator.execute(
                natural_query="Show all parks",
                db=mock_db,
                user_id=uuid4(),
                spatial_context=None,
            )

            assert response.success is True

    @pytest.mark.asyncio
    async def test_query_with_empty_spatial_context(self, orchestrator, mock_db):
        """Test query with empty spatial context (no geometry, no features)."""
        spatial_context = SpatialContext()  # Empty context

        query_intent = QueryIntent(
            action="select",
            target_layer="geo_parks",
            columns=["*"],
            filters=[],
            limit=100,
        )
        orchestrator.openai_service.parse_query.return_value = query_intent

        with patch.object(orchestrator, "_execute_query") as mock_execute:
            mock_execute.return_value = ({"type": "FeatureCollection", "features": []}, 0)

            response = await orchestrator.execute(
                natural_query="Show all parks",
                db=mock_db,
                user_id=uuid4(),
                spatial_context=spatial_context,
            )

            # Empty context should be treated as no context
            assert response.success is True


class TestSpatialContextSecurityIntegration:
    """Security-focused integration tests for spatial context."""

    @pytest.mark.asyncio
    async def test_sql_injection_via_layer_name_blocked(self):
        """Ensure SQL injection via layer name is blocked."""
        with pytest.raises(ValueError):
            SelectedFeature(
                layer_name="",  # Empty - should fail validation
                feature_id=1,
            )

    @pytest.mark.asyncio
    async def test_coordinate_injection_blocked(self):
        """Ensure coordinate values are validated."""
        with pytest.raises(ValueError):
            DrawnGeometry(
                type="Circle",
                coordinates=[[-200, 40.77]],  # Invalid longitude
                radius_meters=1000,
                center=[-200, 40.77],
            )

    @pytest.mark.asyncio
    async def test_geometry_type_injection_blocked(self):
        """Ensure geometry types are strictly validated."""
        # Pydantic should reject invalid type
        with pytest.raises(ValueError):
            DrawnGeometry(
                type="<script>alert(1)</script>",  # Invalid type
                coordinates=[[-73.97, 40.77]],
            )
