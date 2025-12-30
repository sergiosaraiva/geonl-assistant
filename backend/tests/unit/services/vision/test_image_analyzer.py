"""
Unit tests for ImageAnalyzer service.
"""

import io
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from PIL import Image

from app.services.vision.exceptions import ImageAnalysisError
from app.services.vision.image_analyzer import ImageAnalyzer, get_image_analyzer


class TestImageAnalyzer:
    """Tests for ImageAnalyzer class."""

    @pytest.fixture
    def analyzer(self) -> ImageAnalyzer:
        """Get a fresh analyzer instance."""
        return ImageAnalyzer()

    @pytest.fixture
    def sample_image(self) -> bytes:
        """Generate a sample test image."""
        img = Image.new("RGB", (800, 600), color="blue")
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG")
        return buffer.getvalue()

    @pytest.fixture
    def mock_openai_response(self):
        """Create a mock OpenAI chat completion response."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = """{
            "description": "A satellite image showing urban development with residential areas and commercial zones.",
            "features": [
                {"feature_type": "building", "description": "Commercial building complex", "confidence": 0.9},
                {"feature_type": "road", "description": "Main highway", "confidence": 0.85}
            ],
            "locations": [
                {"text": "downtown area", "type": "landmark", "confidence": 0.7}
            ],
            "confidence": 0.8
        }"""
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 1000
        mock_response.usage.completion_tokens = 200
        return mock_response

    @pytest.mark.asyncio
    async def test_analyze_image_success(
        self,
        analyzer: ImageAnalyzer,
        sample_image: bytes,
        mock_openai_response,
    ):
        """Test successful image analysis."""
        with patch.object(
            analyzer.client.chat.completions,
            "create",
            new=AsyncMock(return_value=mock_openai_response),
        ):
            # Also mock circuit breaker
            with patch.object(analyzer._circuit, "can_execute", return_value=True):
                with patch.object(analyzer._circuit, "record_success", new=AsyncMock()):
                    result = await analyzer.analyze_image(
                        image_data=sample_image,
                        prompt="Describe this image",
                        analysis_type="general",
                    )

        assert "description" in result
        assert "features" in result
        assert "locations" in result
        assert "satellite image" in result["description"].lower()

    @pytest.mark.asyncio
    async def test_analyze_image_circuit_breaker_open(self, analyzer: ImageAnalyzer, sample_image: bytes):
        """Test that circuit breaker blocks requests when open."""
        with patch.object(analyzer._circuit, "can_execute", return_value=False):
            with pytest.raises(Exception) as exc_info:
                await analyzer.analyze_image(
                    image_data=sample_image,
                    prompt="Describe this image",
                )
            assert "temporarily unavailable" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_analyze_satellite_image(
        self,
        analyzer: ImageAnalyzer,
        sample_image: bytes,
        mock_openai_response,
    ):
        """Test satellite image analysis."""
        with patch.object(
            analyzer.client.chat.completions,
            "create",
            new=AsyncMock(return_value=mock_openai_response),
        ):
            with patch.object(analyzer._circuit, "can_execute", return_value=True):
                with patch.object(analyzer._circuit, "record_success", new=AsyncMock()):
                    result = await analyzer.analyze_satellite_image(
                        image_data=sample_image,
                        context="Urban planning study",
                    )

        assert "description" in result
        assert result["analysis_type"] == "satellite"

    @pytest.mark.asyncio
    async def test_detect_landmarks(
        self,
        analyzer: ImageAnalyzer,
        sample_image: bytes,
    ):
        """Test landmark detection."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = """{
            "description": "Image shows the Eiffel Tower in Paris",
            "landmarks": [
                {
                    "name": "Eiffel Tower",
                    "description": "Famous iron lattice tower",
                    "confidence": 0.95,
                    "possible_locations": [
                        {"name": "Paris, France", "lat": 48.8584, "lon": 2.2945, "country": "France", "match_score": 0.95}
                    ]
                }
            ]
        }"""
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 1000
        mock_response.usage.completion_tokens = 150

        with patch.object(
            analyzer.client.chat.completions,
            "create",
            new=AsyncMock(return_value=mock_response),
        ):
            with patch.object(analyzer._circuit, "can_execute", return_value=True):
                with patch.object(analyzer._circuit, "record_success", new=AsyncMock()):
                    result = await analyzer.detect_landmarks(image_data=sample_image)

        assert "landmarks" in result
        assert result["analysis_type"] == "landmark"

    @pytest.mark.asyncio
    async def test_interpret_map_image(
        self,
        analyzer: ImageAnalyzer,
        sample_image: bytes,
    ):
        """Test map image interpretation."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = """{
            "description": "A street map of downtown showing roads and buildings",
            "features": [
                {"feature_type": "road", "description": "Main Street", "confidence": 0.9}
            ],
            "geojson": {
                "type": "FeatureCollection",
                "features": []
            }
        }"""
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 1000
        mock_response.usage.completion_tokens = 200

        with patch.object(
            analyzer.client.chat.completions,
            "create",
            new=AsyncMock(return_value=mock_response),
        ):
            with patch.object(analyzer._circuit, "can_execute", return_value=True):
                with patch.object(analyzer._circuit, "record_success", new=AsyncMock()):
                    result = await analyzer.interpret_map_image(
                        image_data=sample_image,
                        reference_points=[
                            {"pixel_x": 0, "pixel_y": 0, "lat": 40.0, "lon": -74.0},
                            {"pixel_x": 100, "pixel_y": 100, "lat": 40.1, "lon": -73.9},
                        ],
                    )

        assert "description" in result
        assert result["analysis_type"] == "map"

    def test_parse_analysis_response_json(self, analyzer: ImageAnalyzer):
        """Test parsing JSON response from LLM."""
        content = '{"description": "Test", "features": [], "locations": []}'
        result = analyzer._parse_analysis_response(content, "general")
        assert result["description"] == "Test"
        assert result["features"] == []
        assert result["locations"] == []

    def test_parse_analysis_response_json_block(self, analyzer: ImageAnalyzer):
        """Test parsing JSON in markdown code block."""
        content = """Here's my analysis:
```json
{"description": "Test image", "features": [{"type": "building"}]}
```
That's my analysis."""
        result = analyzer._parse_analysis_response(content, "general")
        assert result["description"] == "Test image"

    def test_parse_analysis_response_plain_text(self, analyzer: ImageAnalyzer):
        """Test parsing plain text response."""
        content = "This is a plain text description of the image."
        result = analyzer._parse_analysis_response(content, "general")
        assert result["description"] == content
        assert result["features"] == []
        assert result["locations"] == []

    def test_get_image_analyzer_singleton(self):
        """Test that get_image_analyzer returns the same instance."""
        a1 = get_image_analyzer()
        a2 = get_image_analyzer()
        assert a1 is a2
