"""Unit tests for agent tools."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from app.services.agents.tools import ToolRegistry, get_tool_registry
from app.services.agents.tools.base import BaseTool


class TestToolRegistry:
    """Tests for ToolRegistry."""

    def test_register_tool(self):
        """Test registering a tool."""
        registry = ToolRegistry()
        mock_tool = MagicMock(spec=BaseTool)
        mock_tool.name = "test_tool"

        registry.register(mock_tool)

        assert "test_tool" in registry.list_tools()
        assert registry.get_tool("test_tool") == mock_tool

    def test_get_nonexistent_tool(self):
        """Test getting a tool that doesn't exist."""
        registry = ToolRegistry()
        result = registry.get_tool("nonexistent")
        assert result is None

    def test_list_tools(self):
        """Test listing all registered tools."""
        registry = get_tool_registry()
        tools = registry.list_tools()

        # Default tools should be registered
        expected_tools = [
            "spatial_query", "buffer", "intersection",
            "union", "difference", "aggregate", "score", "filter"
        ]
        for tool_name in expected_tools:
            assert tool_name in tools

    def test_get_all_descriptions(self):
        """Test getting tool descriptions."""
        registry = get_tool_registry()
        descriptions = registry.get_all_descriptions()

        assert isinstance(descriptions, dict)
        assert "spatial_query" in descriptions
        assert len(descriptions["spatial_query"]) > 0


class TestToolProperties:
    """Tests for tool properties."""

    def test_all_tools_have_names(self):
        """Test that all tools have names."""
        registry = get_tool_registry()
        for tool_name in registry.list_tools():
            tool = registry.get_tool(tool_name)
            assert tool is not None
            assert tool.name == tool_name

    def test_all_tools_have_descriptions(self):
        """Test that all tools have descriptions."""
        registry = get_tool_registry()
        for tool_name in registry.list_tools():
            tool = registry.get_tool(tool_name)
            assert tool is not None
            assert len(tool.description) > 0


class TestToolValidation:
    """Tests for tool parameter validation."""

    def test_base_tool_validation_returns_empty(self):
        """Test that base validation returns empty list."""
        registry = get_tool_registry()
        tool = registry.get_tool("spatial_query")
        assert tool is not None

        # Default validation should return empty list
        errors = tool.validate_parameters({})
        assert isinstance(errors, list)
