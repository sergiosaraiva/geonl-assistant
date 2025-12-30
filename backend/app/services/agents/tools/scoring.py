"""
Scoring Tool - Score and rank features based on criteria.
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


class ScoringTool(BaseTool):
    """
    Tool for scoring and ranking features based on multiple criteria.
    """

    @property
    def name(self) -> str:
        return "score"

    @property
    def description(self) -> str:
        return "Score and rank features based on weighted criteria"

    def __init__(self):
        self.layer_service = get_layer_service()

    async def execute(
        self,
        db: AsyncSession,
        user_id: UUID,
        parameters: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Score features based on criteria.

        Parameters:
            source: Layer name or GeoJSON from previous step
            criteria: List of scoring criteria, e.g.:
                [
                    {"column": "rating", "weight": 0.4, "higher_is_better": true},
                    {"column": "competition_count", "weight": 0.3, "higher_is_better": false},
                    {"column": "foot_traffic", "weight": 0.3, "higher_is_better": true}
                ]
            top_n: Number of top results to return (default: 10)
        """
        source = parameters.get("source")
        criteria = parameters.get("criteria", [])
        top_n = parameters.get("top_n", 10)

        if not source:
            raise ValueError("Missing required parameter: source")

        if not criteria:
            raise ValueError("Missing required parameter: criteria")

        # Get features
        features = await self._get_features(db, user_id, source)

        if not features:
            return {
                "geojson": {"type": "FeatureCollection", "features": []},
                "count": 0,
                "summary": "No features to score",
            }

        # Calculate scores
        scored_features = self._score_features(features, criteria)

        # Sort by score descending
        scored_features.sort(
            key=lambda f: f.get("properties", {}).get("_score", 0),
            reverse=True
        )

        # Take top N
        top_features = scored_features[:top_n]

        # Add rank to each feature
        for i, f in enumerate(top_features, 1):
            f["properties"]["_rank"] = i

        return {
            "geojson": {"type": "FeatureCollection", "features": top_features},
            "count": len(top_features),
            "summary": f"Scored {len(features)} features, returning top {len(top_features)}",
        }

    async def _get_features(
        self,
        db: AsyncSession,
        user_id: UUID,
        source: Any,
    ) -> list[dict]:
        """Get features from source (layer name or GeoJSON)."""
        if isinstance(source, str):
            allowed_tables = await self.layer_service.get_allowed_tables(db, user_id)
            if source not in allowed_tables:
                raise ValueError(f"Layer '{source}' not found or not accessible")

            # Use quoted_name for safe identifier handling after validation
            safe_table = quoted_name(source, quote=True)

            sql = text(f"""
                SELECT *, ST_AsGeoJSON(geom) as geojson
                FROM {safe_table}
                LIMIT 1000
            """)
            result = await db.execute(sql)
            rows = result.fetchall()
            columns = result.keys()

            features = []
            for row in rows:
                row_dict = dict(zip(columns, row, strict=False))
                geojson_str = row_dict.pop("geojson", None)
                row_dict.pop("geom", None)

                features.append({
                    "type": "Feature",
                    "geometry": json.loads(geojson_str) if geojson_str else None,
                    "properties": self._serialize_properties(row_dict),
                })

            return features

        elif isinstance(source, dict):
            return source.get("features", [])

        return []

    def _score_features(
        self,
        features: list[dict],
        criteria: list[dict],
    ) -> list[dict]:
        """Calculate scores for each feature."""
        # Normalize weights
        total_weight = sum(c.get("weight", 1) for c in criteria)
        normalized_criteria = []
        for c in criteria:
            normalized_criteria.append({
                **c,
                "weight": c.get("weight", 1) / total_weight if total_weight > 0 else 0,
            })

        # Find min/max for each criterion for normalization
        ranges = {}
        for c in criteria:
            col = c.get("column")
            if not col:
                continue

            values = []
            for f in features:
                val = f.get("properties", {}).get(col)
                if val is not None and isinstance(val, (int, float)):
                    values.append(val)

            if values:
                ranges[col] = {"min": min(values), "max": max(values)}
            else:
                ranges[col] = {"min": 0, "max": 1}

        # Score each feature
        for f in features:
            props = f.get("properties", {})
            total_score = 0

            score_breakdown = {}
            for c in normalized_criteria:
                col = c.get("column")
                weight = c.get("weight", 0)
                higher_is_better = c.get("higher_is_better", True)

                if col not in ranges:
                    continue

                val = props.get(col)
                if val is None or not isinstance(val, (int, float)):
                    continue

                # Normalize to 0-1
                col_range = ranges[col]
                range_size = col_range["max"] - col_range["min"]
                if range_size > 0:
                    normalized = (val - col_range["min"]) / range_size
                else:
                    normalized = 0.5

                # Invert if lower is better
                if not higher_is_better:
                    normalized = 1 - normalized

                # Apply weight
                contribution = normalized * weight
                total_score += contribution
                score_breakdown[f"{col}_score"] = round(contribution * 100, 1)

            # Scale to 0-100
            props["_score"] = round(total_score * 100, 1)
            props["_score_breakdown"] = score_breakdown

        return features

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
