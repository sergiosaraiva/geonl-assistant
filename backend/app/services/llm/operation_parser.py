"""
Operation Parser - Parses natural language into geometric operation intents.

Handles:
- Single operations (buffer, union, intersection, etc.)
- Chained operations (multi-step workflows)
- Fallback to query intent when appropriate
"""
import json
import logging
from functools import lru_cache
from typing import Union

from openai import AsyncOpenAI, OpenAIError

from app.core.config import settings
from app.schemas.operation import (
    ChainedOperationIntent,
    OperationIntent,
)
from app.schemas.query import QueryIntent
from app.services.llm.classifier import IntentClassifier, IntentType
from app.services.llm.operation_prompts import (
    OPERATION_PARSING_SYSTEM_PROMPT,
    get_operation_explanation_prompt,
    get_operation_suggestions_prompt,
)

logger = logging.getLogger(__name__)

# Type alias for parse results
ParseResult = Union[OperationIntent, ChainedOperationIntent, QueryIntent]


class OperationParser:
    """
    Parses natural language into operation or query intents.

    Uses LLM to convert natural language requests into structured
    OperationIntent, ChainedOperationIntent, or QueryIntent objects.
    """

    def __init__(self, client: AsyncOpenAI | None = None):
        """
        Initialize parser with optional OpenAI client.

        Args:
            client: Optional AsyncOpenAI client (creates one if not provided)
        """
        self.client = client or AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model
        self.classifier = IntentClassifier()

    async def parse(
        self,
        query: str,
        session_context: str | None = None,
    ) -> ParseResult:
        """
        Parse natural language into structured intent.

        Args:
            query: The user's natural language request
            session_context: Optional context about previous operations/results

        Returns:
            One of:
            - OperationIntent for single geometric operations
            - ChainedOperationIntent for multi-step operations
            - QueryIntent for read-only queries

        Raises:
            ValueError: If the query cannot be parsed
            OpenAIError: If the LLM API call fails
        """
        # Pre-classify to provide better context to LLM
        intent_type = self.classifier.classify(query)
        likely_op = self.classifier.get_likely_operation(query)

        logger.info(
            f"Pre-classified as {intent_type.value}"
            + (f" (likely: {likely_op})" if likely_op else "")
        )

        # Build the prompt
        messages = self._build_messages(query, session_context, intent_type, likely_op)

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                response_format={"type": "json_object"},
                temperature=0,  # Deterministic for parsing
                max_tokens=2048,
            )

            content = response.choices[0].message.content
            if not content:
                raise ValueError("Empty response from LLM")

            result = json.loads(content)

            # Check for error response
            if result.get("type") == "error":
                raise ValueError(f"LLM could not parse: {result.get('message', 'Unknown error')}")

            # Route to appropriate schema based on type
            return self._parse_result(result)

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM JSON response: {e}")
            raise ValueError(f"Invalid JSON from LLM: {e}") from e
        except OpenAIError as e:
            logger.error(f"OpenAI API error: {e}")
            raise OpenAIError(f"LLM API call failed: {e}") from e

    def _build_messages(
        self,
        query: str,
        session_context: str | None,
        intent_type: IntentType,
        likely_op: str | None,
    ) -> list[dict]:
        """Build messages for LLM request."""
        messages = [
            {"role": "system", "content": OPERATION_PARSING_SYSTEM_PROMPT}
        ]

        # Add session context if available
        if session_context:
            messages.append({
                "role": "system",
                "content": f"Session context:\n{session_context}"
            })

        # Add classification hint
        hint = f"[Pre-classification: {intent_type.value}"
        if likely_op:
            hint += f", likely operation: {likely_op}"
        hint += "]"

        messages.append({
            "role": "user",
            "content": f"{hint}\n\n{query}"
        })

        return messages

    def _parse_result(self, result: dict) -> ParseResult:
        """
        Parse LLM result into appropriate intent type.

        Args:
            result: Parsed JSON from LLM

        Returns:
            Appropriate intent object
        """
        result_type = result.get("type", "query")

        if result_type == "operation":
            # Ensure source_layer doesn't have geo_ prefix for schema
            if "source_layer" in result:
                result["source_layer"] = result["source_layer"].replace("geo_", "")
            return OperationIntent.model_validate(result)

        elif result_type == "chain":
            chain_data = result.get("chain", [])
            # Clean up layer names in chain
            for item in chain_data:
                if "source_layer" in item:
                    item["source_layer"] = item["source_layer"].replace("geo_", "")
            return ChainedOperationIntent.model_validate({"chain": chain_data})

        else:
            # Default to query
            return QueryIntent.model_validate(result)

    async def generate_explanation(
        self,
        original_query: str,
        operation_type: str,
        result_count: int,
        source_layer: str,
    ) -> str:
        """
        Generate natural language explanation of operation results.

        Args:
            original_query: The user's original request
            operation_type: The type of operation performed
            result_count: Number of features created/calculated
            source_layer: The source layer for the operation

        Returns:
            Human-friendly explanation string
        """
        try:
            prompt = get_operation_explanation_prompt(
                original_query, operation_type, result_count, source_layer
            )

            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=200,
            )

            return response.choices[0].message.content or "Operation completed."

        except OpenAIError as e:
            logger.warning(f"Failed to generate explanation: {e}")
            return f"Completed {operation_type} operation on {source_layer}. {result_count} features generated."

    async def generate_suggestions(
        self,
        original_query: str,
        operation_type: str,
        source_layer: str,
        result_count: int,
    ) -> list[str]:
        """
        Generate follow-up suggestions for operation results.

        Args:
            original_query: The user's original request
            operation_type: The type of operation performed
            source_layer: The source layer
            result_count: Number of results

        Returns:
            List of suggested follow-up actions
        """
        try:
            prompt = get_operation_suggestions_prompt(
                original_query, operation_type, source_layer, result_count
            )

            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                temperature=0.5,
                max_tokens=200,
            )

            content = response.choices[0].message.content
            if content:
                parsed = json.loads(content)
                if isinstance(parsed, dict) and "suggestions" in parsed:
                    return parsed["suggestions"][:3]

            return self._default_suggestions(operation_type)

        except Exception as e:
            logger.warning(f"Failed to generate suggestions: {e}")
            return self._default_suggestions(operation_type)

    def _default_suggestions(self, operation_type: str) -> list[str]:
        """Return default suggestions based on operation type."""
        suggestions = {
            "buffer": [
                "Export as GeoJSON",
                "Show features within the buffer",
                "Merge overlapping buffers",
            ],
            "union": [
                "Calculate total area",
                "Export as Shapefile",
                "Find features within the merged area",
            ],
            "intersection": [
                "Calculate intersection area",
                "Export results",
                "Show only large intersections",
            ],
            "area": [
                "Sort by area",
                "Show largest 10",
                "Export with area values",
            ],
            "centroid": [
                "Find nearest features to centroids",
                "Export as points",
                "Buffer the centroids",
            ],
            "dissolve": [
                "Calculate statistics per group",
                "Show group boundaries",
                "Export grouped results",
            ],
        }
        return suggestions.get(operation_type, [
            "Export results",
            "Use in another operation",
            "View on map",
        ])


@lru_cache(maxsize=1)
def get_operation_parser() -> OperationParser:
    """Get or create the OperationParser singleton."""
    return OperationParser()
