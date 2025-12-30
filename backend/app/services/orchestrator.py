"""
Query Orchestrator - Coordinates the full NL-to-GeoJSON query flow.

Flow:
1. Get session context (if session_id provided)
2. Fetch user's available layers (default + uploaded + enabled datasets)
3. Parse natural language → QueryIntent (LLM) with context and layer info
4. Build parameterized SQL from QueryIntent
5. Validate SQL for security (with user's allowed tables)
6. Execute against PostGIS
7. Transform results to GeoJSON
8. Generate explanation and suggestions (LLM)
9. Update session context
"""
import json
import logging
import time
from functools import lru_cache
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.query import QueryIntent, QueryResponse, SpatialContext
from app.services.context import get_session_context_service
from app.services.gis.query_builder import QueryBuilder
from app.services.gis.spatial_context_validator import get_spatial_context_validator
from app.services.gis.validators import get_sql_validator
from app.services.layers.layer_service import get_layer_service
from app.services.llm.openai_service import get_openai_service
from app.services.llm.prompts import LayerInfo

logger = logging.getLogger(__name__)


class QueryOrchestrator:
    """Orchestrates the complete query execution flow."""

    def __init__(self):
        self.openai_service = get_openai_service()
        self.query_builder = QueryBuilder()
        self.sql_validator = get_sql_validator()
        self.spatial_context_validator = get_spatial_context_validator()
        self.context_service = get_session_context_service()
        self.layer_service = get_layer_service()

    def _get_user_friendly_error(self, validation_error: str) -> tuple[str, list[str]]:
        """Map technical validation errors to user-friendly messages with suggestions."""
        error_lower = validation_error.lower()

        if "vertices" in error_lower or "1000" in error_lower:
            return (
                "The shape you drew is too complex. Please draw a simpler area with fewer points.",
                ["Draw a simpler polygon", "Use a circle instead", "Zoom in and draw a smaller area"]
            )
        elif "radius" in error_lower and "100000" in error_lower:
            return (
                "The circle you drew is too large (max 100km radius). Please draw a smaller circle.",
                ["Draw a smaller circle", "Use a polygon for larger areas"]
            )
        elif "longitude" in error_lower or "latitude" in error_lower or "out of range" in error_lower:
            return (
                "Part of your selection is outside valid map boundaries. Please draw within the map area.",
                ["Redraw within the visible map", "Zoom out to see valid boundaries"]
            )
        elif "layer" in error_lower:
            return (
                "There was an issue with the selected layer. Please try selecting features again.",
                ["Clear selection and try again", "Select features from a different layer"]
            )
        elif "features" in error_lower and "100" in error_lower:
            return (
                "You've selected too many features (max 100). Please select fewer features.",
                ["Select fewer features", "Use a drawn area instead"]
            )
        elif "center" in error_lower or ("radius" in error_lower and "missing" in error_lower):
            return (
                "The circle is incomplete. Please draw a complete circle.",
                ["Click and drag to draw a circle", "Try drawing a polygon instead"]
            )
        elif "coordinates" in error_lower:
            return (
                "The drawn shape is incomplete. Please complete your drawing.",
                ["Click to add more points", "Double-click to finish the shape"]
            )
        else:
            return (
                f"There was an issue with your selection: {validation_error}",
                ["Clear and try again", "Draw a different shape"]
            )

    async def execute(
        self,
        natural_query: str,
        db: AsyncSession,
        session_id: str | None = None,
        user_id: UUID | None = None,
        spatial_context: SpatialContext | None = None,
    ) -> QueryResponse:
        """
        Execute a natural language GIS query end-to-end.

        Args:
            natural_query: The user's natural language question
            db: Database session
            session_id: Optional session ID for context
            user_id: Optional user ID for personalized layers
            spatial_context: Optional spatial context from visual query builder

        Returns:
            QueryResponse with GeoJSON results, explanation, and suggestions
        """
        start_time = time.time()

        try:
            # Step 0: Validate spatial context if provided
            spatial_context_dict: dict | None = None
            if spatial_context:
                # Validate drawn geometry if present
                if spatial_context.drawn_geometry:
                    validation = self.spatial_context_validator.validate_drawn_geometry(
                        spatial_context.drawn_geometry
                    )
                    if not validation.is_valid:
                        logger.warning(f"Invalid drawn geometry: {validation.error}")
                        error_message, suggestions = self._get_user_friendly_error(validation.error)
                        return QueryResponse(
                            success=False,
                            query=natural_query,
                            explanation=error_message,
                            suggestions=suggestions,
                            execution_time_ms=int((time.time() - start_time) * 1000),
                        )

                # Validate selected features if present
                if spatial_context.selected_features:
                    validation = self.spatial_context_validator.validate_selected_features(
                        spatial_context.selected_features
                    )
                    if not validation.is_valid:
                        logger.warning(f"Invalid selected features: {validation.error}")
                        error_message, suggestions = self._get_user_friendly_error(validation.error)
                        return QueryResponse(
                            success=False,
                            query=natural_query,
                            explanation=error_message,
                            suggestions=suggestions,
                            execution_time_ms=int((time.time() - start_time) * 1000),
                        )

                # Convert to dict for prompt building
                spatial_context_dict = spatial_context.model_dump()
                logger.info(
                    f"Using spatial context: drawn={spatial_context.drawn_geometry is not None}, "
                    f"selected={len(spatial_context.selected_features)}, "
                    f"buffer={spatial_context.buffer_meters}"
                )

            # Step 1: Get conversation context (if session_id provided)
            conversation_context = None
            if session_id:
                session_context = self.context_service.get_context(session_id)
                if session_context.history:
                    conversation_context = session_context.get_conversation_summary()
                    logger.info(
                        f"Using session context: {len(session_context.history)} previous queries"
                    )

            # Step 2: Fetch user's available layers and allowed tables
            user_layers: list[LayerInfo] | None = None
            allowed_tables: frozenset[str] | None = None

            if user_id:
                # Get user's uploaded layers as LayerInfo for LLM prompt
                user_layer_records = await self.layer_service.get_user_layers(db, user_id)
                if user_layer_records:
                    user_layers = [
                        LayerInfo(
                            table_name=layer.get_table_name(),
                            display_name=layer.display_name,
                            description=layer.description,
                            geometry_type=layer.geometry_type,
                            columns=layer.columns or [],
                        )
                        for layer in user_layer_records
                    ]
                    logger.info(f"User has {len(user_layers)} custom layers")

                # Get allowed tables for validation
                allowed_tables = await self.layer_service.get_allowed_tables(db, user_id)
                logger.info(f"User can query {len(allowed_tables)} tables")

            # Step 3: Parse natural language to QueryIntent (with context, user layers, and spatial context)
            logger.info(f"Parsing query: {natural_query}")
            query_intent = await self.openai_service.parse_query(
                natural_query, conversation_context, user_layers, spatial_context_dict
            )
            logger.info(f"Parsed intent: {query_intent.target_layer}")

            # Step 4: Build parameterized SQL (with user's allowed tables and spatial context)
            sql, params = self.query_builder.build(query_intent, allowed_tables, spatial_context)
            logger.info(f"Generated SQL: {sql[:200]}...")

            # Step 5: Validate SQL for security (with user's allowed tables)
            validation = self.sql_validator.validate(sql, allowed_tables)
            if not validation.is_valid:
                logger.warning(f"SQL validation failed: {validation.error}")
                return QueryResponse(
                    success=False,
                    query=natural_query,
                    explanation=f"Query blocked for security: {validation.error}",
                    suggestions=["Try a simpler query", "Check your query syntax"],
                )

            # Step 6: Execute query
            geojson, result_count = await self._execute_query(db, sql, params)

            # Step 7: Generate explanation
            spatial_desc = self._get_spatial_description(query_intent, spatial_context)
            explanation = await self.openai_service.generate_explanation(
                natural_query,
                result_count,
                query_intent.target_layer,
                spatial_desc,
            )

            # Step 8: Generate suggestions
            suggestions = await self.openai_service.generate_suggestions(
                natural_query,
                query_intent.target_layer,
                result_count,
            )

            # Step 9: Update session context (if session_id provided)
            if session_id:
                self.context_service.update_context(
                    session_id=session_id,
                    natural_query=natural_query,
                    query_intent=query_intent,
                    result_count=result_count,
                    geojson=geojson,
                )

            execution_time = int((time.time() - start_time) * 1000)

            return QueryResponse(
                success=True,
                query=natural_query,
                generated_sql=sql,
                result_count=result_count,
                geojson=geojson,
                explanation=explanation,
                suggestions=suggestions,
                execution_time_ms=execution_time,
                query_intent=query_intent,
            )

        except ValueError as e:
            logger.error(f"Query parsing error: {e}")
            return QueryResponse(
                success=False,
                query=natural_query,
                explanation="I couldn't understand that query. Please try rephrasing.",
                suggestions=[
                    "Try asking about parks, restaurants, or hospitals",
                    "Example: Show all parks in Manhattan",
                    "Example: Find restaurants near Central Park",
                ],
                execution_time_ms=int((time.time() - start_time) * 1000),
            )

        except Exception as e:
            logger.exception(f"Query execution error: {e}")
            return QueryResponse(
                success=False,
                query=natural_query,
                explanation="Something went wrong. Please try again.",
                suggestions=["Try a simpler query", "Check the layer names"],
                execution_time_ms=int((time.time() - start_time) * 1000),
            )

    async def execute_from_intent(
        self,
        query_intent: dict,
        natural_query: str,
        db: AsyncSession,
        user_id: UUID,
        session_id: str | None = None,
        parameter_overrides: dict | None = None,
    ) -> QueryResponse:
        """
        Execute a query from a stored QueryIntent.

        This is used for re-running saved queries. The query is executed
        against the current user's layers, not the original user's.

        Args:
            query_intent: The stored QueryIntent as a dict
            natural_query: The original natural language query
            db: Database session
            user_id: Current user ID (for layer resolution)
            session_id: Optional session ID for context
            parameter_overrides: Optional overrides for filter values

        Returns:
            QueryResponse with GeoJSON results, explanation, and suggestions
        """
        start_time = time.time()

        try:
            # Step 1: Convert dict to QueryIntent
            intent = QueryIntent(**query_intent)

            # Step 2: Apply parameter overrides if provided
            if parameter_overrides and intent.filters:
                for filter_item in intent.filters:
                    if filter_item.column in parameter_overrides:
                        filter_item.value = parameter_overrides[filter_item.column]

            # Step 3: Get user's allowed tables (current user, not original)
            allowed_tables = await self.layer_service.get_allowed_tables(db, user_id)
            logger.info(f"Re-running saved query with {len(allowed_tables)} allowed tables")

            # Step 4: Build parameterized SQL
            sql, params = self.query_builder.build(intent, allowed_tables)
            logger.info(f"Generated SQL from saved intent: {sql[:200]}...")

            # Step 5: Validate SQL for security
            validation = self.sql_validator.validate(sql, allowed_tables)
            if not validation.is_valid:
                logger.warning(f"SQL validation failed: {validation.error}")
                return QueryResponse(
                    success=False,
                    query=natural_query,
                    explanation=f"Query blocked for security: {validation.error}",
                    suggestions=["Try a simpler query", "Check your query syntax"],
                )

            # Step 6: Execute query
            geojson, result_count = await self._execute_query(db, sql, params)

            # Step 7: Generate explanation
            spatial_desc = self._get_spatial_description(intent)
            explanation = await self.openai_service.generate_explanation(
                natural_query,
                result_count,
                intent.target_layer,
                spatial_desc,
            )

            # Step 8: Generate suggestions
            suggestions = await self.openai_service.generate_suggestions(
                natural_query,
                intent.target_layer,
                result_count,
            )

            # Step 9: Update session context (if session_id provided)
            if session_id:
                self.context_service.update_context(
                    session_id=session_id,
                    natural_query=natural_query,
                    query_intent=intent,
                    result_count=result_count,
                    geojson=geojson,
                )

            execution_time = int((time.time() - start_time) * 1000)

            return QueryResponse(
                success=True,
                query=natural_query,
                generated_sql=sql,
                result_count=result_count,
                geojson=geojson,
                explanation=explanation,
                suggestions=suggestions,
                execution_time_ms=execution_time,
                query_intent=intent,
            )

        except ValueError as e:
            logger.error(f"Intent parsing error: {e}")
            return QueryResponse(
                success=False,
                query=natural_query,
                explanation="Could not parse the saved query intent.",
                suggestions=["Try running a new query instead"],
                execution_time_ms=int((time.time() - start_time) * 1000),
            )

        except Exception as e:
            logger.exception(f"Saved query execution error: {e}")
            return QueryResponse(
                success=False,
                query=natural_query,
                explanation="Something went wrong. Please try again.",
                suggestions=["Try a simpler query", "Check the layer names"],
                execution_time_ms=int((time.time() - start_time) * 1000),
            )

    async def _execute_query(
        self,
        db: AsyncSession,
        sql: str,
        params: dict[str, Any],
    ) -> tuple[dict, int]:
        """
        Execute SQL and transform results to GeoJSON.

        Returns:
            Tuple of (geojson_dict, result_count)
        """
        # Execute with parameters
        result = await db.execute(text(sql), params)
        rows = result.fetchall()
        columns = result.keys()

        # Transform to GeoJSON FeatureCollection
        features = []
        for row in rows:
            row_dict = dict(zip(columns, row, strict=False))

            # Extract geometry (geojson column from ST_AsGeoJSON)
            geojson_str = row_dict.pop("geojson", None)
            geometry = None
            if geojson_str:
                geometry = json.loads(geojson_str)

            # Remove the original geom column if present
            row_dict.pop("geom", None)

            # Build feature
            feature = {
                "type": "Feature",
                "geometry": geometry,
                "properties": self._serialize_properties(row_dict),
            }
            features.append(feature)

        geojson = {
            "type": "FeatureCollection",
            "features": features,
        }

        return geojson, len(features)

    def _serialize_properties(self, props: dict) -> dict:
        """Serialize property values for JSON output."""
        result = {}
        for key, value in props.items():
            # Handle special types
            if hasattr(value, "isoformat"):
                # datetime
                result[key] = value.isoformat()
            elif isinstance(value, (int, float, str, bool, type(None))):
                result[key] = value
            else:
                # Convert to string
                result[key] = str(value)
        return result

    def _get_spatial_description(
        self,
        intent: QueryIntent,
        spatial_context: SpatialContext | None = None,
    ) -> str | None:
        """Generate human-readable spatial description."""
        if not intent.spatial_relation:
            return None

        sr = intent.spatial_relation
        desc_parts = []

        if sr.predicate == "dwithin" and sr.distance_meters:
            desc_parts.append(f"within {sr.distance_meters}m")
        elif sr.predicate == "within":
            desc_parts.append("inside")
        elif sr.predicate == "intersects":
            desc_parts.append("intersecting with")
        elif sr.predicate == "contains":
            desc_parts.append("containing")

        # Handle spatial context references
        if sr.use_drawn_geometry:
            if spatial_context and spatial_context.drawn_geometry:
                geom_type = spatial_context.drawn_geometry.type
                if geom_type == "Circle":
                    radius = spatial_context.drawn_geometry.radius_meters or 0
                    desc_parts.append(f"the drawn circle ({radius}m radius)")
                else:
                    desc_parts.append("the drawn area")
            else:
                desc_parts.append("the drawn area")
        elif sr.use_selected_feature:
            if spatial_context and spatial_context.selected_features:
                num_features = len(spatial_context.selected_features)
                if num_features == 1:
                    feature = spatial_context.selected_features[0]
                    name = feature.properties.get("name") if feature.properties else None
                    if name:
                        desc_parts.append(f"{name}")
                    else:
                        desc_parts.append("the selected feature")
                else:
                    desc_parts.append(f"{num_features} selected features")
            else:
                desc_parts.append("the selected feature")
        elif sr.reference_filter:
            desc_parts.append(f"of {sr.reference_filter.value.replace('%', '')}")
        elif sr.reference_layer:
            desc_parts.append(f"of {sr.reference_layer.replace('geo_', '')}")

        return " ".join(desc_parts)


@lru_cache(maxsize=1)
def get_orchestrator() -> QueryOrchestrator:
    """Get or create the orchestrator singleton (thread-safe via lru_cache)."""
    return QueryOrchestrator()
