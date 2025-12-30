"""
Aggregation Tool - Calculate statistics on layers.
"""
import json
import logging
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import quoted_name

from app.services.agents.tools.base import BaseTool
from app.services.layers.layer_service import get_layer_service

logger = logging.getLogger(__name__)


class AggregateTool(BaseTool):
    """
    Tool for calculating aggregate statistics on layers.
    """

    @property
    def name(self) -> str:
        return "aggregate"

    @property
    def description(self) -> str:
        return "Calculate statistics (count, sum, avg, min, max) on a layer"

    def __init__(self):
        self.layer_service = get_layer_service()

    async def execute(
        self,
        db: AsyncSession,
        user_id: UUID,
        parameters: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Calculate aggregations.

        Parameters:
            source: Layer name or GeoJSON from previous step
            group_by: Optional column to group by
            aggregations: List of aggregation specs, e.g.:
                [{"function": "count", "column": "*", "alias": "total"}]
                [{"function": "avg", "column": "rating", "alias": "avg_rating"}]
        """
        source = parameters.get("source")
        group_by = parameters.get("group_by")
        aggregations = parameters.get("aggregations", [{"function": "count", "column": "*", "alias": "total"}])

        if not source:
            raise ValueError("Missing required parameter: source")

        allowed_tables = await self.layer_service.get_allowed_tables(db, user_id)

        if isinstance(source, str):
            if source not in allowed_tables:
                raise ValueError(f"Layer '{source}' not found or not accessible")

            return await self._aggregate_layer(db, source, group_by, aggregations)
        elif isinstance(source, dict):
            return await self._aggregate_geojson(db, source, group_by, aggregations)
        else:
            raise ValueError(f"Invalid source type: {type(source)}")

    async def _aggregate_layer(
        self,
        db: AsyncSession,
        layer: str,
        group_by: str | None,
        aggregations: list[dict],
    ) -> dict[str, Any]:
        """Aggregate a database layer."""
        # Use quoted_name for safe table identifier handling
        safe_table = quoted_name(layer, quote=True)

        # Build SELECT clause with safe identifiers
        select_parts = []
        for agg in aggregations:
            func = agg.get("function", "count").upper()
            col = agg.get("column", "*")
            alias = agg.get("alias", f"{func}_{col}")

            if func not in ("COUNT", "SUM", "AVG", "MIN", "MAX"):
                raise ValueError(f"Unsupported aggregation function: {func}")

            # Validate alias name
            if not alias.replace("_", "").isalnum():
                raise ValueError(f"Invalid alias name: {alias}")
            safe_alias = quoted_name(alias, quote=True)

            if col == "*":
                select_parts.append(f"{func}(*) as {safe_alias}")
            else:
                # Basic column name validation
                if not col.replace("_", "").isalnum():
                    raise ValueError(f"Invalid column name: {col}")
                safe_col = quoted_name(col, quote=True)
                select_parts.append(f"{func}({safe_col}) as {safe_alias}")

        # Build query
        if group_by:
            if not group_by.replace("_", "").isalnum():
                raise ValueError(f"Invalid group_by column: {group_by}")

            safe_group_by = quoted_name(group_by, quote=True)
            # Get first alias for ORDER BY
            first_alias = quoted_name(aggregations[0].get("alias", f"{aggregations[0].get('function', 'count').upper()}_{aggregations[0].get('column', '*')}"), quote=True)

            sql = text(f"""
                SELECT {safe_group_by}, {', '.join(select_parts)},
                       ST_AsGeoJSON(ST_Centroid(ST_Union(geom))) as geojson
                FROM {safe_table}
                GROUP BY {safe_group_by}
                ORDER BY {first_alias} DESC
                LIMIT 100
            """)
        else:
            sql = text(f"""
                SELECT {', '.join(select_parts)},
                       ST_AsGeoJSON(ST_Centroid(ST_Union(geom))) as geojson
                FROM {safe_table}
            """)

        result = await db.execute(sql)
        rows = result.fetchall()
        columns = result.keys()

        features = []
        for row in rows:
            row_dict = dict(zip(columns, row, strict=False))
            geojson_str = row_dict.pop("geojson", None)
            geometry = json.loads(geojson_str) if geojson_str else None

            features.append({
                "type": "Feature",
                "geometry": geometry,
                "properties": row_dict,
            })

        # Build summary
        summary_parts = []
        if features:
            first_props = features[0]["properties"]
            for agg in aggregations:
                alias = agg.get("alias", f"{agg.get('function', 'count')}_{agg.get('column', '*')}")
                if alias in first_props:
                    if group_by:
                        summary_parts.append(f"Calculated {alias} grouped by {group_by}")
                    else:
                        summary_parts.append(f"{alias}: {first_props[alias]}")

        return {
            "geojson": {"type": "FeatureCollection", "features": features},
            "count": len(features),
            "summary": "; ".join(summary_parts) if summary_parts else f"Aggregated {layer}",
        }

    async def _aggregate_geojson(
        self,
        db: AsyncSession,
        source: dict,
        group_by: str | None,
        aggregations: list[dict],
    ) -> dict[str, Any]:
        """Aggregate GeoJSON features in memory."""
        features = source.get("features", [])
        if not features:
            return {
                "geojson": {"type": "FeatureCollection", "features": []},
                "count": 0,
                "summary": "No features to aggregate",
            }

        if group_by:
            # Group features by property
            groups: dict[Any, list[dict]] = {}
            for f in features:
                key = f.get("properties", {}).get(group_by)
                if key not in groups:
                    groups[key] = []
                groups[key].append(f)

            result_features = []
            for key, group_features in groups.items():
                props = {group_by: key}
                props.update(self._calculate_aggregations(group_features, aggregations))

                # Use centroid of first feature as representative geometry
                result_features.append({
                    "type": "Feature",
                    "geometry": group_features[0].get("geometry") if group_features else None,
                    "properties": props,
                })

            return {
                "geojson": {"type": "FeatureCollection", "features": result_features},
                "count": len(result_features),
                "summary": f"Aggregated {len(features)} features into {len(result_features)} groups",
            }
        else:
            # Single aggregation across all features
            props = self._calculate_aggregations(features, aggregations)

            return {
                "geojson": {"type": "FeatureCollection", "features": [{
                    "type": "Feature",
                    "geometry": features[0].get("geometry") if features else None,
                    "properties": props,
                }]},
                "count": 1,
                "summary": f"Aggregated {len(features)} features: {props}",
            }

    def _calculate_aggregations(
        self,
        features: list[dict],
        aggregations: list[dict],
    ) -> dict:
        """Calculate aggregations on a list of features."""
        result = {}

        for agg in aggregations:
            func = agg.get("function", "count").lower()
            col = agg.get("column", "*")
            alias = agg.get("alias", f"{func}_{col}")

            if func == "count":
                result[alias] = len(features)
            elif col != "*":
                values = []
                for f in features:
                    val = f.get("properties", {}).get(col)
                    if val is not None and isinstance(val, (int, float)):
                        values.append(val)

                if values:
                    if func == "sum":
                        result[alias] = sum(values)
                    elif func == "avg":
                        result[alias] = sum(values) / len(values)
                    elif func == "min":
                        result[alias] = min(values)
                    elif func == "max":
                        result[alias] = max(values)
                else:
                    result[alias] = None

        return result
