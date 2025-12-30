"""
Base Tool - Abstract base class for workflow tools.
"""
import logging
from abc import ABC, abstractmethod
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class BaseTool(ABC):
    """
    Abstract base class for workflow execution tools.

    Each tool implements a specific GIS operation that can be
    executed as part of a workflow.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Tool name matching OperationType enum value."""
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        """Human-readable description of what this tool does."""
        ...

    @abstractmethod
    async def execute(
        self,
        db: AsyncSession,
        user_id: UUID,
        parameters: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Execute the tool operation.

        Args:
            db: Database session
            user_id: User ID for layer access validation
            parameters: Tool-specific parameters

        Returns:
            Dict with keys:
            - geojson: GeoJSON FeatureCollection result
            - count: Number of features
            - summary: Optional human-readable summary
        """
        ...

    def validate_parameters(self, parameters: dict[str, Any]) -> list[str]:
        """
        Validate parameters. Override in subclasses for specific validation.

        Returns:
            List of validation error messages (empty if valid)
        """
        return []


class ToolRegistry:
    """
    Registry for workflow tools.

    Maintains a mapping of operation types to tool implementations.
    """

    def __init__(self):
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """Register a tool."""
        self._tools[tool.name] = tool
        logger.debug(f"Registered tool: {tool.name}")

    def get_tool(self, operation_type: str) -> BaseTool | None:
        """Get a tool by operation type."""
        return self._tools.get(operation_type)

    def list_tools(self) -> list[str]:
        """List all registered tool names."""
        return list(self._tools.keys())

    def get_all_descriptions(self) -> dict[str, str]:
        """Get descriptions for all tools."""
        return {name: tool.description for name, tool in self._tools.items()}
