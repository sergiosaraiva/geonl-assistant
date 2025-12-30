"""
OpenAI Service - Handles all LLM interactions for query parsing and explanations.

Includes resilience patterns:
- Retry with exponential backoff (3 attempts)
- Circuit breaker to prevent cascading failures
- Token/cost tracking metrics
"""
import json
import logging
import time
from functools import lru_cache

from openai import AsyncOpenAI, OpenAIError, APIConnectionError, RateLimitError, APITimeoutError

from app.core.config import settings
from app.core.metrics import record_llm_usage
from app.core.resilience import (
    CircuitBreakerConfig,
    CircuitOpenError,
    get_circuit_breaker,
    with_circuit_breaker,
    with_retry,
)
from app.schemas.query import QueryIntent
from app.services.llm.prompts import (
    EXPLANATION_SYSTEM_PROMPT,
    LayerInfo,
    build_context_aware_prompt,
    get_explanation_user_prompt,
    get_suggestions_prompt,
)

logger = logging.getLogger(__name__)

# Exceptions that should trigger retry
RETRYABLE_EXCEPTIONS = (APIConnectionError, RateLimitError, APITimeoutError)

# Circuit breaker configuration for OpenAI
OPENAI_CIRCUIT_CONFIG = CircuitBreakerConfig(
    failure_threshold=5,  # Open after 5 consecutive failures
    recovery_timeout=60.0,  # Try again after 60 seconds
    half_open_max_calls=2,  # 2 successful calls to close
)


class OpenAIService:
    """Service for OpenAI API interactions with resilience patterns."""

    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model
        self._circuit = get_circuit_breaker("openai", OPENAI_CIRCUIT_CONFIG)

    async def parse_query(
        self,
        natural_query: str,
        conversation_context: str | None = None,
        user_layers: list[LayerInfo] | None = None,
        spatial_context: dict | None = None,
    ) -> QueryIntent:
        """
        Parse a natural language query into a structured QueryIntent.

        Args:
            natural_query: The user's natural language question
            conversation_context: Optional conversation history for follow-up queries
            user_layers: Optional list of user-uploaded layers to include in prompt
            spatial_context: Optional spatial context dict from visual query builder

        Returns:
            QueryIntent object representing the parsed query

        Raises:
            ValueError: If the query cannot be parsed
            OpenAIError: If the API call fails
            CircuitOpenError: If the circuit breaker is open
        """
        # Check circuit breaker first
        if not await self._circuit.can_execute():
            logger.error("OpenAI circuit breaker is open, rejecting request")
            raise CircuitOpenError(
                "OpenAI service is temporarily unavailable. Please try again later."
            )

        try:
            result = await self._parse_query_with_retry(
                natural_query, conversation_context, user_layers, spatial_context
            )
            await self._circuit.record_success()
            return result
        except RETRYABLE_EXCEPTIONS as e:
            await self._circuit.record_failure()
            logger.error(f"OpenAI API error after retries: {e}")
            raise OpenAIError(f"LLM API call failed after retries: {e}") from e
        except Exception as e:
            # Non-retryable errors don't affect circuit breaker
            raise

    @with_retry(max_attempts=3, min_wait=1.0, max_wait=10.0, retry_exceptions=RETRYABLE_EXCEPTIONS)
    async def _parse_query_with_retry(
        self,
        natural_query: str,
        conversation_context: str | None,
        user_layers: list[LayerInfo] | None,
        spatial_context: dict | None,
    ) -> QueryIntent:
        """Internal method with retry logic for parsing queries."""
        start_time = time.time()
        success = False
        try:
            # Build system prompt with optional context, user layers, and spatial context
            system_prompt = build_context_aware_prompt(
                conversation_context, user_layers, spatial_context
            )

            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": natural_query},
                ],
                response_format={"type": "json_object"},
                temperature=0,  # Deterministic for parsing
                max_tokens=1000,
            )

            content = response.choices[0].message.content
            if not content:
                raise ValueError("Empty response from LLM")

            parsed = json.loads(content)

            # Check for parsing error
            if "error" in parsed:
                raise ValueError(f"LLM could not parse query: {parsed['error']}")

            # Validate and create QueryIntent
            success = True
            return QueryIntent(**parsed)

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM JSON response: {e}")
            raise ValueError(f"Invalid JSON from LLM: {e}") from e
        finally:
            # Record LLM usage metrics
            duration = time.time() - start_time
            if 'response' in locals() and response.usage:
                try:
                    # Ensure we have valid integer values for tokens
                    prompt_tokens = int(response.usage.prompt_tokens or 0)
                    completion_tokens = int(response.usage.completion_tokens or 0)
                    usage_info = record_llm_usage(
                        model=self.model,
                        operation="parse_query",
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        duration_seconds=duration,
                        success=success,
                    )
                    logger.debug(f"LLM usage: {usage_info}")
                except (TypeError, ValueError):
                    # In case of mock objects or invalid data, skip metrics
                    pass

    async def generate_explanation(
        self,
        original_query: str,
        result_count: int,
        target_layer: str,
        spatial_description: str | None = None,
    ) -> str:
        """
        Generate a natural language explanation of query results.

        Args:
            original_query: The user's original question
            result_count: Number of results found
            target_layer: The GIS layer that was queried
            spatial_description: Optional description of spatial relationship

        Returns:
            Human-friendly explanation string
        """
        start_time = time.time()
        success = False
        response = None
        try:
            user_prompt = get_explanation_user_prompt(
                original_query, result_count, target_layer, spatial_description
            )

            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": EXPLANATION_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,  # Slight creativity for explanations
                max_tokens=200,
            )

            success = True
            return response.choices[0].message.content or "Query completed."

        except OpenAIError as e:
            logger.warning(f"Failed to generate explanation: {e}")
            # Fallback explanation
            layer_name = target_layer.replace("geo_", "")
            return f"Found {result_count} {layer_name}."
        finally:
            # Record LLM usage metrics
            duration = time.time() - start_time
            if response and response.usage:
                try:
                    prompt_tokens = int(response.usage.prompt_tokens or 0)
                    completion_tokens = int(response.usage.completion_tokens or 0)
                    record_llm_usage(
                        model=self.model,
                        operation="generate_explanation",
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        duration_seconds=duration,
                        success=success,
                    )
                except (TypeError, ValueError):
                    pass

    async def generate_suggestions(
        self,
        original_query: str,
        target_layer: str,
        result_count: int,
    ) -> list[str]:
        """
        Generate follow-up query suggestions.

        Args:
            original_query: The user's original question
            target_layer: The GIS layer that was queried
            result_count: Number of results found

        Returns:
            List of suggested follow-up questions
        """
        start_time = time.time()
        success = False
        response = None
        try:
            prompt = get_suggestions_prompt(original_query, target_layer, result_count)

            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "user", "content": prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.5,
                max_tokens=200,
            )

            content = response.choices[0].message.content
            if content:
                parsed = json.loads(content)
                # Handle both array and object with "suggestions" key
                if isinstance(parsed, list):
                    success = True
                    return parsed[:3]
                elif isinstance(parsed, dict) and "suggestions" in parsed:
                    success = True
                    return parsed["suggestions"][:3]

            return self._default_suggestions(target_layer)

        except Exception as e:
            logger.warning(f"Failed to generate suggestions: {e}")
            return self._default_suggestions(target_layer)
        finally:
            # Record LLM usage metrics
            duration = time.time() - start_time
            if response and response.usage:
                try:
                    prompt_tokens = int(response.usage.prompt_tokens or 0)
                    completion_tokens = int(response.usage.completion_tokens or 0)
                    record_llm_usage(
                        model=self.model,
                        operation="generate_suggestions",
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        duration_seconds=duration,
                        success=success,
                    )
                except (TypeError, ValueError):
                    pass

    def _default_suggestions(self, target_layer: str) -> list[str]:
        """Return default suggestions based on layer type."""
        suggestions = {
            "geo_parks": [
                "Which parks are larger than 100 acres?",
                "Show parks in Brooklyn",
                "Find parks near me",
            ],
            "geo_restaurants": [
                "Which has the highest rating?",
                "Filter by cuisine type",
                "Show only $$$ restaurants",
            ],
            "geo_hospitals": [
                "Which have emergency services?",
                "Show hospitals with more than 500 beds",
                "Find the nearest hospital",
            ],
            "geo_districts": [
                "Which district has the highest population?",
                "Show districts in Manhattan",
                "Find districts near Central Park",
            ],
            "geo_flood_zones": [
                "Show high-risk flood zones",
                "Which zones are coastal?",
                "Find flood zones near hospitals",
            ],
        }
        return suggestions.get(target_layer, ["Show all results", "Filter results", "Sort by name"])


@lru_cache(maxsize=1)
def get_openai_service() -> OpenAIService:
    """Get or create the OpenAI service singleton (thread-safe via lru_cache)."""
    return OpenAIService()
