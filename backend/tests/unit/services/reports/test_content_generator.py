"""
Unit tests for app/services/reports/content_generator.py - LLM content generation.
"""
import json
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.services.reports.content_generator import (
    ContentGenerationError,
    ContentGenerator,
    get_content_generator,
)


@pytest.fixture
def content_generator():
    """Create a ContentGenerator instance with mocked OpenAI client."""
    with patch("app.services.reports.content_generator.AsyncOpenAI"):
        generator = ContentGenerator()
        generator.client = AsyncMock()
        return generator


@pytest.fixture
def sample_geojson():
    """Sample GeoJSON for testing."""
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"name": "Park A", "area": 100, "rating": 4.5},
                "geometry": {"type": "Point", "coordinates": [0, 0]},
            },
            {
                "type": "Feature",
                "properties": {"name": "Park B", "area": 200, "rating": 3.8},
                "geometry": {"type": "Point", "coordinates": [1, 1]},
            },
            {
                "type": "Feature",
                "properties": {"name": "Park C", "area": 150, "rating": 4.2, "_internal": "hidden"},
                "geometry": {"type": "Point", "coordinates": [2, 2]},
            },
        ],
    }


@pytest.fixture
def mock_llm_response():
    """Create a mock LLM response."""
    response = MagicMock()
    response.choices = [MagicMock()]
    response.choices[0].message.content = json.dumps({
        "summary": "Test summary",
        "key_findings": ["Finding 1", "Finding 2"],
        "recommendations": ["Recommendation 1"],
        "metrics": {"total": 3},
    })
    response.usage = MagicMock()
    response.usage.prompt_tokens = 100
    response.usage.completion_tokens = 50
    return response


class TestContentGeneratorExtractSampleData:
    """Tests for sample data extraction."""

    def test_extract_sample_data_basic(self, content_generator, sample_geojson):
        """Extract sample data should return properties from features."""
        samples = content_generator._extract_sample_data(sample_geojson, max_samples=5)

        assert len(samples) == 3
        assert samples[0]["name"] == "Park A"
        assert samples[0]["area"] == 100
        assert samples[0]["rating"] == 4.5

    def test_extract_sample_data_max_samples(self, content_generator, sample_geojson):
        """Extract sample data should respect max_samples."""
        samples = content_generator._extract_sample_data(sample_geojson, max_samples=2)

        assert len(samples) == 2

    def test_extract_sample_data_excludes_internal_fields(self, content_generator, sample_geojson):
        """Extract sample data should exclude internal fields starting with underscore."""
        samples = content_generator._extract_sample_data(sample_geojson)

        # Park C has _internal field that should be excluded
        assert "_internal" not in samples[2]

    def test_extract_sample_data_excludes_none_values(self, content_generator):
        """Extract sample data should exclude None values."""
        geojson = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"name": "Test", "value": None},
                    "geometry": {"type": "Point", "coordinates": [0, 0]},
                }
            ],
        }
        samples = content_generator._extract_sample_data(geojson)

        assert "value" not in samples[0]

    def test_extract_sample_data_empty_geojson(self, content_generator):
        """Extract sample data from empty GeoJSON should return empty list."""
        result = content_generator._extract_sample_data(None)
        assert result == []

        result = content_generator._extract_sample_data({})
        assert result == []

        result = content_generator._extract_sample_data({"features": []})
        assert result == []


class TestContentGeneratorCalculateStatistics:
    """Tests for statistics calculation."""

    def test_calculate_statistics_basic(self, content_generator, sample_geojson):
        """Calculate statistics should return basic counts and numeric stats."""
        stats = content_generator._calculate_statistics(sample_geojson)

        assert stats["total_count"] == 3
        assert "area_min" in stats
        assert "area_max" in stats
        assert "area_avg" in stats
        assert stats["area_min"] == 100
        assert stats["area_max"] == 200
        assert stats["area_avg"] == 150.0

    def test_calculate_statistics_multiple_numeric_columns(self, content_generator, sample_geojson):
        """Calculate statistics should handle multiple numeric columns."""
        stats = content_generator._calculate_statistics(sample_geojson)

        assert "rating_min" in stats
        assert "rating_max" in stats
        assert "rating_avg" in stats
        assert stats["rating_min"] == 3.8
        assert stats["rating_max"] == 4.5

    def test_calculate_statistics_empty_geojson(self, content_generator):
        """Calculate statistics from empty GeoJSON should return zero count."""
        result = content_generator._calculate_statistics(None)
        assert result == {"total_count": 0}

        result = content_generator._calculate_statistics({})
        assert result == {"total_count": 0}

        result = content_generator._calculate_statistics({"features": []})
        assert result == {"total_count": 0}

    def test_calculate_statistics_excludes_internal_fields(self, content_generator, sample_geojson):
        """Calculate statistics should exclude fields starting with underscore."""
        stats = content_generator._calculate_statistics(sample_geojson)

        # Should not have stats for _internal
        assert "_internal_min" not in stats


class TestContentGeneratorParseJsonResponse:
    """Tests for JSON response parsing."""

    def test_parse_json_response_basic(self, content_generator):
        """Parse valid JSON response should return parsed object."""
        response = '{"key": "value", "count": 42}'
        result = content_generator._parse_json_response(response, {})

        assert result["key"] == "value"
        assert result["count"] == 42

    def test_parse_json_response_markdown_code_block(self, content_generator):
        """Parse JSON in markdown code block should extract and parse."""
        response = """Here's the result:
```json
{"key": "value"}
```
"""
        result = content_generator._parse_json_response(response, {})

        assert result["key"] == "value"

    def test_parse_json_response_plain_code_block(self, content_generator):
        """Parse JSON in plain code block should extract and parse."""
        response = """Here's the result:
```
{"key": "value"}
```
"""
        result = content_generator._parse_json_response(response, {})

        assert result["key"] == "value"

    def test_parse_json_response_invalid_returns_fallback(self, content_generator):
        """Parse invalid JSON should return fallback."""
        response = "This is not valid JSON at all"
        fallback = {"default": "value"}
        result = content_generator._parse_json_response(response, fallback)

        assert result == fallback

    def test_parse_json_response_empty_returns_fallback(self, content_generator):
        """Parse empty response should return fallback."""
        fallback = {"default": "value"}
        result = content_generator._parse_json_response("", fallback)

        assert result == fallback


class TestContentGeneratorCallLLM:
    """Tests for LLM API calls."""

    @pytest.mark.asyncio
    async def test_call_llm_success(self, content_generator, mock_llm_response):
        """Call LLM should return response content."""
        content_generator.client.chat.completions.create = AsyncMock(
            return_value=mock_llm_response
        )

        with patch("app.services.reports.content_generator.record_llm_usage"):
            result = await content_generator._call_llm(
                "System prompt", "User prompt", "test_operation"
            )

        assert "summary" in result

    @pytest.mark.asyncio
    async def test_call_llm_api_error(self, content_generator):
        """Call LLM with API error should raise ContentGenerationError."""
        from openai import APIError

        content_generator.client.chat.completions.create = AsyncMock(
            side_effect=APIError(
                message="API Error",
                request=MagicMock(),
                body=None,
            )
        )

        with pytest.raises(ContentGenerationError, match="Failed to generate"):
            with patch("app.services.reports.content_generator.record_llm_usage"):
                await content_generator._call_llm(
                    "System prompt", "User prompt", "test_operation"
                )

    @pytest.mark.asyncio
    async def test_call_llm_records_metrics(self, content_generator, mock_llm_response):
        """Call LLM should record usage metrics."""
        content_generator.client.chat.completions.create = AsyncMock(
            return_value=mock_llm_response
        )

        with patch("app.services.reports.content_generator.record_llm_usage") as mock_record:
            await content_generator._call_llm(
                "System prompt", "User prompt", "test_operation"
            )

            mock_record.assert_called_once()


class TestContentGeneratorGenerateExecutiveSummary:
    """Tests for executive summary generation."""

    @pytest.mark.asyncio
    async def test_generate_executive_summary_success(
        self, content_generator, sample_geojson, mock_llm_response
    ):
        """Generate executive summary should return structured content."""
        content_generator.client.chat.completions.create = AsyncMock(
            return_value=mock_llm_response
        )

        with patch("app.services.reports.content_generator.record_llm_usage"):
            result = await content_generator.generate_executive_summary(
                title="Test Report",
                query_context={"query": "Find all parks"},
                geojson=sample_geojson,
            )

        assert "summary" in result
        assert "key_findings" in result

    @pytest.mark.asyncio
    async def test_generate_executive_summary_with_prompt(
        self, content_generator, sample_geojson, mock_llm_response
    ):
        """Generate executive summary with user prompt should include it."""
        content_generator.client.chat.completions.create = AsyncMock(
            return_value=mock_llm_response
        )

        with patch("app.services.reports.content_generator.record_llm_usage"):
            result = await content_generator.generate_executive_summary(
                title="Test Report",
                query_context={},
                geojson=sample_geojson,
                natural_language_prompt="Focus on park sizes",
            )

        assert result is not None

    @pytest.mark.asyncio
    async def test_generate_executive_summary_fallback(self, content_generator, sample_geojson):
        """Generate executive summary with invalid response should return fallback."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Invalid JSON response"
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        content_generator.client.chat.completions.create = AsyncMock(
            return_value=mock_response
        )

        with patch("app.services.reports.content_generator.record_llm_usage"):
            result = await content_generator.generate_executive_summary(
                title="Test Report",
                query_context={},
                geojson=sample_geojson,
            )

        # Should return fallback
        assert "summary" in result
        assert "3" in result["summary"]  # Feature count


class TestContentGeneratorGenerateDetailedAnalysis:
    """Tests for detailed analysis generation."""

    @pytest.mark.asyncio
    async def test_generate_detailed_analysis_success(
        self, content_generator, sample_geojson
    ):
        """Generate detailed analysis should return structured content."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps({
            "methodology": "Spatial analysis",
            "findings": {"primary": "Found parks", "spatial_patterns": "Clustered"},
            "analysis": "Detailed analysis here",
            "conclusions": "In conclusion",
            "recommendations": [],
        })
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        content_generator.client.chat.completions.create = AsyncMock(
            return_value=mock_response
        )

        with patch("app.services.reports.content_generator.record_llm_usage"):
            result = await content_generator.generate_detailed_analysis(
                title="Test Report",
                query_context={"query": "Find parks"},
                geojson=sample_geojson,
            )

        assert "methodology" in result
        assert "findings" in result
        assert "analysis" in result

    @pytest.mark.asyncio
    async def test_generate_detailed_analysis_with_workflow(
        self, content_generator, sample_geojson
    ):
        """Generate detailed analysis with workflow steps should include them."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps({
            "methodology": "Spatial analysis",
            "findings": {},
            "analysis": "Analysis",
            "conclusions": "Conclusions",
            "recommendations": [],
        })
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        content_generator.client.chat.completions.create = AsyncMock(
            return_value=mock_response
        )

        workflow_steps = [
            {"step": 1, "action": "Buffer parks"},
            {"step": 2, "action": "Find intersections"},
        ]

        with patch("app.services.reports.content_generator.record_llm_usage"):
            result = await content_generator.generate_detailed_analysis(
                title="Test Report",
                query_context={},
                geojson=sample_geojson,
                workflow_steps=workflow_steps,
            )

        assert result is not None


class TestContentGeneratorGeneratePresentationContent:
    """Tests for presentation content generation."""

    @pytest.mark.asyncio
    async def test_generate_presentation_content_success(
        self, content_generator, sample_geojson
    ):
        """Generate presentation content should return list of slides."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps([
            {"slide_number": 1, "title": "Title Slide", "layout": "title", "bullets": []},
            {"slide_number": 2, "title": "Overview", "layout": "content", "bullets": ["Point 1"]},
        ])
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        content_generator.client.chat.completions.create = AsyncMock(
            return_value=mock_response
        )

        with patch("app.services.reports.content_generator.record_llm_usage"):
            result = await content_generator.generate_presentation_content(
                title="Test Presentation",
                query_context={},
                geojson=sample_geojson,
            )

        assert isinstance(result, list)
        assert len(result) == 2
        assert result[0]["title"] == "Title Slide"

    @pytest.mark.asyncio
    async def test_generate_presentation_content_fallback(
        self, content_generator, sample_geojson
    ):
        """Generate presentation with invalid response should return fallback."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Not a list"
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        content_generator.client.chat.completions.create = AsyncMock(
            return_value=mock_response
        )

        with patch("app.services.reports.content_generator.record_llm_usage"):
            result = await content_generator.generate_presentation_content(
                title="Test Presentation",
                query_context={},
                geojson=sample_geojson,
            )

        # Should return fallback (list with 2 default slides)
        assert isinstance(result, list)
        assert len(result) >= 2


class TestContentGeneratorGenerateWebReportContent:
    """Tests for web report content generation."""

    @pytest.mark.asyncio
    async def test_generate_web_report_content_success(
        self, content_generator, sample_geojson
    ):
        """Generate web report content should return structured content."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps({
            "hero": {"title": "Test", "subtitle": "Subtitle"},
            "summary": {"content": "Summary text"},
            "findings": [{"title": "Finding", "content": "Content"}],
        })
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        content_generator.client.chat.completions.create = AsyncMock(
            return_value=mock_response
        )

        with patch("app.services.reports.content_generator.record_llm_usage"):
            result = await content_generator.generate_web_report_content(
                title="Test Web Report",
                query_context={},
                geojson=sample_geojson,
            )

        assert "hero" in result
        assert "summary" in result
        assert "findings" in result


class TestContentGeneratorGenerateRecommendations:
    """Tests for recommendations generation."""

    @pytest.mark.asyncio
    async def test_generate_recommendations_success(self, content_generator):
        """Generate recommendations should return list of recommendations."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps([
            {
                "title": "Recommendation 1",
                "description": "Description",
                "priority": "high",
                "category": "operational",
            }
        ])
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        content_generator.client.chat.completions.create = AsyncMock(
            return_value=mock_response
        )

        with patch("app.services.reports.content_generator.record_llm_usage"):
            result = await content_generator.generate_recommendations(
                context={"query": "Find parks"},
                findings={"primary": "Found parks"},
                statistics={"total_count": 3},
            )

        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]["priority"] == "high"


class TestContentGeneratorSingleton:
    """Tests for singleton pattern."""

    def test_get_content_generator_returns_same_instance(self):
        """get_content_generator should return the same instance."""
        # Clear the cache first
        get_content_generator.cache_clear()

        with patch("app.services.reports.content_generator.AsyncOpenAI"):
            generator1 = get_content_generator()
            generator2 = get_content_generator()

        assert generator1 is generator2

    def test_get_content_generator_returns_content_generator_instance(self):
        """get_content_generator should return ContentGenerator instance."""
        get_content_generator.cache_clear()

        with patch("app.services.reports.content_generator.AsyncOpenAI"):
            generator = get_content_generator()

        assert isinstance(generator, ContentGenerator)
