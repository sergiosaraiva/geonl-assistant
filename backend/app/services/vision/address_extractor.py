"""
AddressExtractor - Extract addresses from text using LLM.

Handles:
- Named Entity Recognition for addresses
- Address parsing and normalization
- Support for multiple address formats (US, international)
"""

import json
import logging
import time
from dataclasses import dataclass
from functools import lru_cache

from openai import AsyncOpenAI, OpenAIError

from app.core.config import settings
from app.core.metrics import record_llm_usage
from app.services.vision.exceptions import AddressExtractionError
from app.services.vision.prompts import ADDRESS_EXTRACTION_PROMPT

logger = logging.getLogger(__name__)


@dataclass
class AddressComponents:
    """Parsed address components."""

    street: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None


@dataclass
class ExtractedAddress:
    """An extracted address with parsed components."""

    raw_text: str
    normalized: str | None = None
    components: AddressComponents | None = None
    confidence: float = 0.0
    context: str | None = None


@dataclass
class AddressExtractionResult:
    """Result of address extraction."""

    addresses: list[ExtractedAddress]
    total_found: int
    text_length: int
    processing_time_ms: int


class AddressExtractor:
    """
    Service for extracting addresses from text using GPT-4.

    Uses LLM for Named Entity Recognition to find addresses in text,
    parse them into components, and normalize them.
    """

    MODEL = "gpt-4-turbo"

    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)

    async def extract_addresses(
        self,
        text: str,
        max_addresses: int = 100,
        context: str | None = None,
    ) -> AddressExtractionResult:
        """
        Extract addresses from text using LLM.

        Args:
            text: Text to extract addresses from
            max_addresses: Maximum addresses to extract
            context: Additional context about the text source

        Returns:
            AddressExtractionResult with extracted addresses

        Raises:
            AddressExtractionError: If extraction fails
        """
        start_time = time.time()

        # Validate input
        if not text or not text.strip():
            return AddressExtractionResult(
                addresses=[],
                total_found=0,
                text_length=0,
                processing_time_ms=0,
            )

        # Truncate very long text
        max_text_length = 50000  # ~10k tokens
        if len(text) > max_text_length:
            text = text[:max_text_length]
            logger.warning(f"Text truncated to {max_text_length} characters for address extraction")

        try:
            addresses = await self._extract_with_llm(text, max_addresses, context)

            processing_time = int((time.time() - start_time) * 1000)

            return AddressExtractionResult(
                addresses=addresses,
                total_found=len(addresses),
                text_length=len(text),
                processing_time_ms=processing_time,
            )

        except Exception as e:
            logger.error(f"Address extraction failed: {e}")
            raise AddressExtractionError(f"Failed to extract addresses: {e}") from e

    async def _extract_with_llm(
        self,
        text: str,
        max_addresses: int,
        context: str | None,
    ) -> list[ExtractedAddress]:
        """Use LLM to extract addresses from text."""
        start_time = time.time()
        success = False
        response = None

        try:
            prompt = ADDRESS_EXTRACTION_PROMPT.format(text=text)

            if context:
                prompt = f"Context: {context}\n\n{prompt}"

            if max_addresses < 100:
                prompt += f"\n\nNote: Extract at most {max_addresses} addresses."

            response = await self.client.chat.completions.create(
                model=self.MODEL,
                messages=[
                    {"role": "user", "content": prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0,  # Deterministic extraction
                max_tokens=4000,
            )

            content = response.choices[0].message.content
            if not content:
                return []

            # Parse JSON response
            parsed = json.loads(content)
            addresses = self._parse_llm_response(parsed, max_addresses)

            success = True
            return addresses

        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse LLM JSON response: {e}")
            return []
        except OpenAIError as e:
            logger.error(f"OpenAI API error during address extraction: {e}")
            raise AddressExtractionError(f"LLM API error: {e}") from e
        finally:
            # Record metrics
            duration = time.time() - start_time
            if response and response.usage:
                try:
                    prompt_tokens = int(response.usage.prompt_tokens or 0)
                    completion_tokens = int(response.usage.completion_tokens or 0)
                    record_llm_usage(
                        model=self.MODEL,
                        operation="address_extraction",
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        duration_seconds=duration,
                        success=success,
                    )
                except (TypeError, ValueError):
                    pass

    def _parse_llm_response(
        self,
        parsed: dict,
        max_addresses: int,
    ) -> list[ExtractedAddress]:
        """Parse the LLM response into ExtractedAddress objects."""
        addresses: list[ExtractedAddress] = []

        raw_addresses = parsed.get("addresses", [])
        if not isinstance(raw_addresses, list):
            return []

        for addr_data in raw_addresses[:max_addresses]:
            if not isinstance(addr_data, dict):
                continue

            # Get raw text (required)
            raw_text = addr_data.get("raw_text", "")
            if not raw_text:
                continue

            # Parse components
            components = AddressComponents(
                street=addr_data.get("street"),
                city=addr_data.get("city"),
                state=addr_data.get("state"),
                postal_code=addr_data.get("postal_code"),
                country=addr_data.get("country"),
            )

            # Build normalized address
            parts = [
                components.street,
                components.city,
                components.state,
                components.postal_code,
                components.country,
            ]
            normalized = ", ".join(p for p in parts if p)

            # Get confidence
            confidence_str = addr_data.get("confidence", "medium")
            confidence = self._parse_confidence(confidence_str)

            addresses.append(ExtractedAddress(
                raw_text=raw_text,
                normalized=normalized if normalized else None,
                components=components,
                confidence=confidence,
                context=addr_data.get("context"),
            ))

        return addresses

    def _parse_confidence(self, confidence: str | float) -> float:
        """Parse confidence value from string or float."""
        if isinstance(confidence, (int, float)):
            return min(1.0, max(0.0, float(confidence)))

        confidence_map = {
            "high": 0.9,
            "medium": 0.7,
            "low": 0.4,
        }
        return confidence_map.get(str(confidence).lower(), 0.5)

    async def parse_address(
        self,
        address_text: str,
    ) -> AddressComponents:
        """
        Parse a single address into components.

        Args:
            address_text: Raw address text

        Returns:
            Parsed AddressComponents
        """
        result = await self.extract_addresses(address_text, max_addresses=1)
        if result.addresses:
            return result.addresses[0].components or AddressComponents()
        return AddressComponents()


@lru_cache(maxsize=1)
def get_address_extractor() -> AddressExtractor:
    """Get or create the AddressExtractor singleton."""
    return AddressExtractor()
