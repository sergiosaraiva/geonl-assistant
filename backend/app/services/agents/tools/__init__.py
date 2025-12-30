"""
Agent Tools - Executable operations for workflow steps.

This module provides the tool registry and all available tools
for GIS workflow execution.
"""
from functools import lru_cache
from typing import TYPE_CHECKING

from app.services.agents.tools.base import BaseTool, ToolRegistry
from app.services.agents.tools.spatial_query import SpatialQueryTool
from app.services.agents.tools.geometric_ops import (
    BufferTool,
    IntersectionTool,
    UnionTool,
    DifferenceTool,
)
from app.services.agents.tools.aggregation import AggregateTool
from app.services.agents.tools.scoring import ScoringTool
from app.services.agents.tools.filter import FilterTool

__all__ = [
    "BaseTool",
    "ToolRegistry",
    "SpatialQueryTool",
    "BufferTool",
    "IntersectionTool",
    "UnionTool",
    "DifferenceTool",
    "AggregateTool",
    "ScoringTool",
    "FilterTool",
    "get_tool_registry",
]


@lru_cache(maxsize=1)
def get_tool_registry() -> ToolRegistry:
    """Get or create the tool registry singleton with all tools registered."""
    registry = ToolRegistry()

    # Register all tools
    registry.register(SpatialQueryTool())
    registry.register(BufferTool())
    registry.register(IntersectionTool())
    registry.register(UnionTool())
    registry.register(DifferenceTool())
    registry.register(AggregateTool())
    registry.register(ScoringTool())
    registry.register(FilterTool())

    return registry
