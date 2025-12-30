"""
ImageAnalyzer - GPT-4 Vision integration for image analysis.

Handles:
- Image encoding and analysis via OpenAI Vision API
- Satellite/aerial image analysis
- Photo landmark detection
- Map image interpretation
"""

import base64
import json
import logging
import time
from functools import lru_cache
from typing import Any

from openai import APIConnectionError, APITimeoutError, AsyncOpenAI, RateLimitError

from app.core.config import settings
from app.core.metrics import record_llm_usage
from app.core.resilience import (
    CircuitBreakerConfig,
    CircuitOpenError,
    get_circuit_breaker,
    with_retry,
)
from app.services.vision.exceptions import ImageAnalysisError
from app.services.vision.prompts import (
    get_image_analysis_prompt,
)

logger = logging.getLogger(__name__)

# Exceptions that should trigger retry
RETRYABLE_EXCEPTIONS = (APIConnectionError, RateLimitError, APITimeoutError)

# Circuit breaker configuration for Vision API
VISION_CIRCUIT_CONFIG = CircuitBreakerConfig(
    failure_threshold=5,
    recovery_timeout=60.0,
    half_open_max_calls=2,
)


class ImageAnalyzer:
    """
    Service for GPT-4 Vision image analysis with resilience patterns.

    Provides:
    - General image analysis
    - Satellite/aerial image analysis
    - Landmark detection
    - Map interpretation
    """

    # Use GPT-4o for vision tasks (supports images natively)
    VISION_MODEL = "gpt-4o"

    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self._circuit = get_circuit_breaker("openai_vision", VISION_CIRCUIT_CONFIG)

    async def analyze_image(
        self,
        image_data: bytes,
        prompt: str,
        analysis_type: str = "general",
        max_tokens: int = 1000,
    ) -> dict[str, Any]:
        """
        Analyze an image using GPT-4 Vision.

        Args:
            image_data: Raw image bytes
            prompt: User's analysis prompt
            analysis_type: Type of analysis (general, satellite, landmark, map)
            max_tokens: Maximum tokens for response

        Returns:
            Analysis result dictionary with description, features, and locations

        Raises:
            ImageAnalysisError: If analysis fails
            CircuitOpenError: If circuit breaker is open
        """
        # Check circuit breaker
        if not await self._circuit.can_execute():
            logger.error("Vision circuit breaker is open, rejecting request")
            raise CircuitOpenError(
                "Vision service is temporarily unavailable. Please try again later."
            )

        try:
            result = await self._analyze_with_retry(
                image_data, prompt, analysis_type, max_tokens
            )
            await self._circuit.record_success()
            return result
        except RETRYABLE_EXCEPTIONS as e:
            await self._circuit.record_failure()
            logger.error(f"Vision API error after retries: {e}")
            raise ImageAnalysisError(f"Vision API call failed: {e}") from e
        except Exception as e:
            logger.error(f"Unexpected error in image analysis: {e}")
            raise ImageAnalysisError(f"Image analysis failed: {e}") from e

    @with_retry(max_attempts=3, min_wait=1.0, max_wait=10.0, retry_exceptions=RETRYABLE_EXCEPTIONS)
    async def _analyze_with_retry(
        self,
        image_data: bytes,
        prompt: str,
        analysis_type: str,
        max_tokens: int,
    ) -> dict[str, Any]:
        """Internal method with retry logic for image analysis."""
        start_time = time.time()
        success = False
        response = None

        try:
            # Encode image to base64
            base64_image = base64.b64encode(image_data).decode("utf-8")

            # Get system prompt based on analysis type
            system_prompt = get_image_analysis_prompt(analysis_type)

            # Build messages with image
            messages = [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}",
                                "detail": "high",  # Use high detail for better analysis
                            },
                        },
                    ],
                },
            ]

            response = await self.client.chat.completions.create(
                model=self.VISION_MODEL,
                messages=messages,
                max_tokens=max_tokens,
                temperature=0.3,  # Slight creativity for descriptions
            )

            content = response.choices[0].message.content
            if not content:
                raise ImageAnalysisError("Empty response from Vision API")

            # Parse structured response if possible
            result = self._parse_analysis_response(content, analysis_type)
            success = True
            return result

        finally:
            # Record metrics
            duration = time.time() - start_time
            if response and response.usage:
                try:
                    prompt_tokens = int(response.usage.prompt_tokens or 0)
                    completion_tokens = int(response.usage.completion_tokens or 0)
                    record_llm_usage(
                        model=self.VISION_MODEL,
                        operation=f"vision_{analysis_type}",
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        duration_seconds=duration,
                        success=success,
                    )
                except (TypeError, ValueError):
                    pass

    def _parse_analysis_response(
        self,
        content: str,
        analysis_type: str,
    ) -> dict[str, Any]:
        """
        Parse the LLM response into a structured format.

        Attempts to extract structured data from the response,
        falling back to plain description if parsing fails.
        """
        result = {
            "description": content,
            "features": [],
            "locations": [],
            "analysis_type": analysis_type,
            "raw_response": content,
        }

        # Try to extract JSON from response if present
        try:
            # Look for JSON block in response
            if "```json" in content:
                json_start = content.index("```json") + 7
                json_end = content.index("```", json_start)
                json_str = content[json_start:json_end].strip()
                parsed = json.loads(json_str)

                if isinstance(parsed, dict):
                    result.update(parsed)

            elif content.strip().startswith("{"):
                # Try parsing entire response as JSON
                parsed = json.loads(content)
                if isinstance(parsed, dict):
                    result.update(parsed)

        except (json.JSONDecodeError, ValueError):
            # Response is plain text, keep as description
            pass

        return result

    async def analyze_satellite_image(
        self,
        image_data: bytes,
        context: str | None = None,
    ) -> dict[str, Any]:
        """
        Analyze satellite or aerial imagery.

        Args:
            image_data: Raw image bytes
            context: Additional context about the image

        Returns:
            Analysis with land use, infrastructure, and features
        """
        prompt = "Analyze this satellite/aerial image."
        if context:
            prompt += f" Additional context: {context}"

        return await self.analyze_image(
            image_data=image_data,
            prompt=prompt,
            analysis_type="satellite",
            max_tokens=1500,
        )

    async def detect_landmarks(
        self,
        image_data: bytes,
    ) -> dict[str, Any]:
        """
        Detect landmarks in a photo and identify possible location.

        Args:
            image_data: Raw image bytes

        Returns:
            Detected landmarks with possible locations
        """
        prompt = (
            "Identify all recognizable landmarks, buildings, or features in this image. "
            "For each landmark, provide its name (if known), description, and your "
            "confidence level in the identification."
        )

        return await self.analyze_image(
            image_data=image_data,
            prompt=prompt,
            analysis_type="landmark",
            max_tokens=1500,
        )

    async def interpret_map_image(
        self,
        image_data: bytes,
        reference_points: list[dict] | None = None,
    ) -> dict[str, Any]:
        """
        Interpret a map image and extract features.

        Args:
            image_data: Raw image bytes
            reference_points: Optional georeferencing points

        Returns:
            Map interpretation with features and GeoJSON if possible
        """
        prompt = "Analyze this map image and describe its features."

        if reference_points:
            prompt += "\n\nReference points for georeferencing:\n"
            for i, point in enumerate(reference_points, 1):
                prompt += (
                    f"{i}. Pixel ({point['pixel_x']}, {point['pixel_y']}) = "
                    f"Coordinates ({point['lat']}, {point['lon']})\n"
                )

        return await self.analyze_image(
            image_data=image_data,
            prompt=prompt,
            analysis_type="map",
            max_tokens=2000,
        )


@lru_cache(maxsize=1)
def get_image_analyzer() -> ImageAnalyzer:
    """Get or create the ImageAnalyzer singleton."""
    return ImageAnalyzer()
