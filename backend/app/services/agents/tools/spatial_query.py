"""
Spatial Query Tool - Execute spatial queries on layers.
"""
import json
import logging
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.query import QueryIntent
from app.services.agents.tools.base import BaseTool
from app.services.gis.query_builder import QueryBuilder
from app.services.gis.validators import get_sql_validator
from app.services.layers.layer_service import get_layer_service

logger = logging.getLogger(__name__)


class SpatialQueryTool(BaseTool):
    """
    Tool for executing spatial queries.

    Supports querying layers with filters and spatial predicates.
    """

    @property
    def name(self) -> str:
        return "spatial_query"

    @property
    def description(self) -> str:
        return "Query a layer with filters and spatial predicates"

    def __init__(self):
        self.query_builder = QueryBuilder()
        self.sql_validator = get_sql_validator()
        self.layer_service = get_layer_service()

    async def execute(
        self,
        db: AsyncSession,
        user_id: UUID,
        parameters: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Execute a spatial query.

        Parameters:
            layer: Target layer name
            columns: List of columns to select (default: ["*"])
            filters: List of filter conditions
            spatial_relation: Optional spatial predicate
            limit: Result limit (default: 1000)
        """
        # Build QueryIntent from parameters
        layer = parameters.get("layer")
        if not layer:
            raise ValueError("Missing required parameter: layer")

        # Convert to QueryIntent structure
        intent_data = {
            "action": "select",
            "target_layer": layer,
            "columns": parameters.get("columns", ["*"]),
            "filters": parameters.get("filters", []),
            "limit": min(parameters.get("limit", 1000), 1000),
        }

        # Add spatial relation if present
        if "spatial_relation" in parameters:
            intent_data["spatial_relation"] = parameters["spatial_relation"]

        intent = QueryIntent(**intent_data)

        # Get allowed tables for user
        allowed_tables = await self.layer_service.get_allowed_tables(db, user_id)

        # Build SQL
        sql, params = self.query_builder.build(intent, allowed_tables)

        # Validate SQL
        validation = self.sql_validator.validate(sql, allowed_tables)
        if not validation.is_valid:
            raise ValueError(f"Query validation failed: {validation.error}")

        # Execute query
        result = await db.execute(text(sql), params)
        rows = result.fetchall()
        columns = result.keys()

        # Transform to GeoJSON
        features = []
        for row in rows:
            row_dict = dict(zip(columns, row, strict=False))
            geojson_str = row_dict.pop("geojson", None)
            geometry = json.loads(geojson_str) if geojson_str else None
            row_dict.pop("geom", None)

            features.append({
                "type": "Feature",
                "geometry": geometry,
                "properties": self._serialize_properties(row_dict),
            })

        geojson = {
            "type": "FeatureCollection",
            "features": features,
        }

        return {
            "geojson": geojson,
            "count": len(features),
            "summary": f"Found {len(features)} features in {layer}",
        }

    def _serialize_properties(self, props: dict) -> dict:
        """Serialize property values for JSON output."""
        result = {}
        for key, value in props.items():
            if hasattr(value, "isoformat"):
                result[key] = value.isoformat()
            elif isinstance(value, (int, float, str, bool, type(None))):
                result[key] = value
            else:
                result[key] = str(value)
        return result

    def validate_parameters(self, parameters: dict[str, Any]) -> list[str]:
        errors = []
        if "layer" not in parameters:
            errors.append("Missing required parameter: layer")
        return errors
