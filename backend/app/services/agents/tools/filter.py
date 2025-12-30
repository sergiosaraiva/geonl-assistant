"""
Filter Tool - Filter features from previous results.
"""
import logging
import operator
from typing import Any, Callable
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.agents.tools.base import BaseTool

logger = logging.getLogger(__name__)


# Operator mapping
OPERATORS: dict[str, Callable[[Any, Any], bool]] = {
    "=": operator.eq,
    "==": operator.eq,
    "!=": operator.ne,
    "<>": operator.ne,
    ">": operator.gt,
    ">=": operator.ge,
    "<": operator.lt,
    "<=": operator.le,
}


class FilterTool(BaseTool):
    """
    Tool for filtering features based on conditions.
    """

    @property
    def name(self) -> str:
        return "filter"

    @property
    def description(self) -> str:
        return "Filter features based on property conditions"

    async def execute(
        self,
        db: AsyncSession,
        user_id: UUID,
        parameters: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Filter features.

        Parameters:
            source: GeoJSON from previous step
            filters: List of filter conditions, e.g.:
                [
                    {"column": "_score", "operator": ">=", "value": 80},
                    {"column": "rating", "operator": ">", "value": 4.0}
                ]
            logic: "and" or "or" (default: "and")
            limit: Max features to return (default: 100)
        """
        source = parameters.get("source")
        filters = parameters.get("filters", [])
        logic = parameters.get("logic", "and").lower()
        limit = parameters.get("limit", 100)

        if not source:
            raise ValueError("Missing required parameter: source")

        if not isinstance(source, dict):
            raise ValueError("Filter tool requires GeoJSON input from a previous step")

        features = source.get("features", [])
        if not features:
            return {
                "geojson": {"type": "FeatureCollection", "features": []},
                "count": 0,
                "summary": "No features to filter",
            }

        if not filters:
            # No filters, return all (limited)
            return {
                "geojson": {"type": "FeatureCollection", "features": features[:limit]},
                "count": min(len(features), limit),
                "summary": f"Returned {min(len(features), limit)} features (no filters applied)",
            }

        # Apply filters
        filtered = []
        for f in features:
            props = f.get("properties", {})

            if logic == "or":
                # Any filter must match
                match = any(self._check_filter(props, flt) for flt in filters)
            else:
                # All filters must match
                match = all(self._check_filter(props, flt) for flt in filters)

            if match:
                filtered.append(f)

                if len(filtered) >= limit:
                    break

        # Build filter description
        filter_desc = " {} ".format(logic.upper()).join(
            f"{flt.get('column')} {flt.get('operator', '=')} {flt.get('value')}"
            for flt in filters
        )

        return {
            "geojson": {"type": "FeatureCollection", "features": filtered},
            "count": len(filtered),
            "summary": f"Filtered to {len(filtered)} features where {filter_desc}",
        }

    def _check_filter(self, props: dict, filter_spec: dict) -> bool:
        """Check if properties match a filter condition."""
        column = filter_spec.get("column")
        op_str = filter_spec.get("operator", "=")
        value = filter_spec.get("value")

        if not column:
            return True

        prop_value = props.get(column)

        # Handle null comparisons
        if value is None:
            return prop_value is None
        if prop_value is None:
            return False

        # Handle LIKE/ILIKE
        if op_str.upper() == "LIKE":
            pattern = str(value).replace("%", "")
            return pattern.lower() in str(prop_value).lower()
        if op_str.upper() == "ILIKE":
            pattern = str(value).replace("%", "")
            return pattern.lower() in str(prop_value).lower()

        # Handle IN
        if op_str.upper() == "IN":
            if isinstance(value, list):
                return prop_value in value
            return prop_value == value

        # Handle comparison operators
        op_func = OPERATORS.get(op_str)
        if not op_func:
            logger.warning(f"Unknown operator: {op_str}")
            return True

        try:
            # Try numeric comparison first
            if isinstance(value, (int, float)) and isinstance(prop_value, (int, float)):
                return op_func(prop_value, value)

            # String comparison
            return op_func(str(prop_value), str(value))

        except (TypeError, ValueError):
            return False
