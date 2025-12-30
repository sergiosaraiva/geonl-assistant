"""
Unit tests for AddressExtractor service.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.vision.address_extractor import (
    AddressComponents,
    AddressExtractor,
    ExtractedAddress,
    get_address_extractor,
)
from app.services.vision.exceptions import AddressExtractionError


class TestAddressExtractor:
    """Tests for AddressExtractor class."""

    @pytest.fixture
    def extractor(self) -> AddressExtractor:
        """Get a fresh extractor instance."""
        return AddressExtractor()

    @pytest.fixture
    def sample_text_with_addresses(self) -> str:
        """Sample text containing addresses."""
        return """
        Our main office is located at 123 Main Street, New York, NY 10001.
        Please send packages to 456 Oak Avenue, Los Angeles, CA 90001.
        The warehouse is at 789 Industrial Blvd, Chicago, IL 60601.
        """

    @pytest.fixture
    def mock_openai_response(self):
        """Create a mock OpenAI response with extracted addresses."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = """{
            "addresses": [
                {
                    "raw_text": "123 Main Street, New York, NY 10001",
                    "street": "123 Main Street",
                    "city": "New York",
                    "state": "NY",
                    "postal_code": "10001",
                    "country": "USA",
                    "confidence": "high",
                    "context": "main office location"
                },
                {
                    "raw_text": "456 Oak Avenue, Los Angeles, CA 90001",
                    "street": "456 Oak Avenue",
                    "city": "Los Angeles",
                    "state": "CA",
                    "postal_code": "90001",
                    "country": "USA",
                    "confidence": "high",
                    "context": "shipping address"
                },
                {
                    "raw_text": "789 Industrial Blvd, Chicago, IL 60601",
                    "street": "789 Industrial Blvd",
                    "city": "Chicago",
                    "state": "IL",
                    "postal_code": "60601",
                    "country": "USA",
                    "confidence": "medium",
                    "context": "warehouse location"
                }
            ]
        }"""
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 500
        mock_response.usage.completion_tokens = 300
        return mock_response

    @pytest.mark.asyncio
    async def test_extract_addresses_success(
        self,
        extractor: AddressExtractor,
        sample_text_with_addresses: str,
        mock_openai_response,
    ):
        """Test successful address extraction."""
        with patch.object(
            extractor.client.chat.completions,
            "create",
            new=AsyncMock(return_value=mock_openai_response),
        ):
            result = await extractor.extract_addresses(sample_text_with_addresses)

        assert result.total_found == 3
        assert len(result.addresses) == 3
        assert result.addresses[0].raw_text == "123 Main Street, New York, NY 10001"
        assert result.addresses[0].components.city == "New York"
        assert result.addresses[0].confidence == 0.9  # "high" -> 0.9

    @pytest.mark.asyncio
    async def test_extract_addresses_empty_text(self, extractor: AddressExtractor):
        """Test extraction from empty text returns empty result."""
        result = await extractor.extract_addresses("")
        assert result.total_found == 0
        assert result.addresses == []

    @pytest.mark.asyncio
    async def test_extract_addresses_max_limit(
        self,
        extractor: AddressExtractor,
        mock_openai_response,
    ):
        """Test max_addresses limit is respected."""
        with patch.object(
            extractor.client.chat.completions,
            "create",
            new=AsyncMock(return_value=mock_openai_response),
        ):
            result = await extractor.extract_addresses(
                "text with addresses",
                max_addresses=2,
            )

        # Even though LLM returned 3, we only keep 2
        assert len(result.addresses) <= 2

    @pytest.mark.asyncio
    async def test_extract_addresses_no_addresses_found(self, extractor: AddressExtractor):
        """Test extraction when no addresses are found."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = '{"addresses": []}'
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 20

        with patch.object(
            extractor.client.chat.completions,
            "create",
            new=AsyncMock(return_value=mock_response),
        ):
            result = await extractor.extract_addresses("No addresses here, just random text.")

        assert result.total_found == 0
        assert result.addresses == []

    def test_parse_confidence_high(self, extractor: AddressExtractor):
        """Test parsing 'high' confidence."""
        assert extractor._parse_confidence("high") == 0.9

    def test_parse_confidence_medium(self, extractor: AddressExtractor):
        """Test parsing 'medium' confidence."""
        assert extractor._parse_confidence("medium") == 0.7

    def test_parse_confidence_low(self, extractor: AddressExtractor):
        """Test parsing 'low' confidence."""
        assert extractor._parse_confidence("low") == 0.4

    def test_parse_confidence_numeric(self, extractor: AddressExtractor):
        """Test parsing numeric confidence."""
        assert extractor._parse_confidence(0.85) == 0.85
        assert extractor._parse_confidence(1.5) == 1.0  # Clamped
        assert extractor._parse_confidence(-0.5) == 0.0  # Clamped

    def test_parse_llm_response_valid(self, extractor: AddressExtractor):
        """Test parsing valid LLM response."""
        parsed = {
            "addresses": [
                {
                    "raw_text": "123 Test St, City, ST 12345",
                    "street": "123 Test St",
                    "city": "City",
                    "state": "ST",
                    "postal_code": "12345",
                    "confidence": "high",
                }
            ]
        }

        addresses = extractor._parse_llm_response(parsed, max_addresses=10)
        assert len(addresses) == 1
        assert addresses[0].raw_text == "123 Test St, City, ST 12345"
        assert addresses[0].components.city == "City"

    def test_parse_llm_response_missing_raw_text(self, extractor: AddressExtractor):
        """Test parsing response with missing raw_text skips entry."""
        parsed = {
            "addresses": [
                {"street": "123 Test St", "city": "City"},  # Missing raw_text
                {"raw_text": "Valid Address"},
            ]
        }

        addresses = extractor._parse_llm_response(parsed, max_addresses=10)
        assert len(addresses) == 1  # Only the valid one

    def test_parse_llm_response_not_a_list(self, extractor: AddressExtractor):
        """Test parsing response where addresses is not a list."""
        parsed = {"addresses": "not a list"}
        addresses = extractor._parse_llm_response(parsed, max_addresses=10)
        assert addresses == []

    @pytest.mark.asyncio
    async def test_parse_single_address(self, extractor: AddressExtractor):
        """Test parsing a single address into components."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = """{
            "addresses": [{
                "raw_text": "123 Main St, NYC, NY 10001",
                "street": "123 Main St",
                "city": "NYC",
                "state": "NY",
                "postal_code": "10001"
            }]
        }"""
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 50
        mock_response.usage.completion_tokens = 50

        with patch.object(
            extractor.client.chat.completions,
            "create",
            new=AsyncMock(return_value=mock_response),
        ):
            components = await extractor.parse_address("123 Main St, NYC, NY 10001")

        assert components.street == "123 Main St"
        assert components.city == "NYC"

    def test_get_address_extractor_singleton(self):
        """Test that get_address_extractor returns the same instance."""
        e1 = get_address_extractor()
        e2 = get_address_extractor()
        assert e1 is e2
