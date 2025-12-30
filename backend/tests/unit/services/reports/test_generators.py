"""
Unit tests for PDF and PPTX generators.

Tests for:
- app/services/reports/pdf_generator.py
- app/services/reports/pptx_generator.py
"""
import json
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest

from app.services.reports.pdf_generator import (
    PDFGenerationError,
    PDFGenerator,
    get_pdf_generator,
)
from app.services.reports.pptx_generator import (
    PPTXGenerationError,
    PPTXGenerator,
    get_pptx_generator,
)


# =============================================================================
# PDF Generator Tests
# =============================================================================


@pytest.fixture
def pdf_generator():
    """Create a PDFGenerator instance."""
    return PDFGenerator()


@pytest.fixture
def sample_content():
    """Sample report content for testing."""
    return {
        "summary": "This is a test summary of the analysis.",
        "key_findings": [
            "Finding 1: Significant result",
            "Finding 2: Another result",
        ],
        "recommendations": [
            {
                "title": "Recommendation 1",
                "description": "Take this action",
                "priority": "high",
            }
        ],
        "metrics": {"total_features": 100, "coverage": "85%"},
    }


@pytest.fixture
def sample_geojson():
    """Sample GeoJSON for testing."""
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"name": "Test Feature", "value": 42},
                "geometry": {"type": "Point", "coordinates": [0, 0]},
            }
        ],
    }


class TestPDFGeneratorMarkdownFilter:
    """Tests for markdown filter."""

    def test_markdown_filter_basic(self, pdf_generator):
        """Markdown filter should convert basic markdown to HTML."""
        result = pdf_generator._markdown_filter("**bold** text")
        assert "<strong>bold</strong>" in result

    def test_markdown_filter_empty(self, pdf_generator):
        """Markdown filter should handle empty string."""
        result = pdf_generator._markdown_filter("")
        assert result == ""

    def test_markdown_filter_none(self, pdf_generator):
        """Markdown filter should handle None."""
        result = pdf_generator._markdown_filter(None)
        assert result == ""

    def test_markdown_filter_tables(self, pdf_generator):
        """Markdown filter should support tables."""
        md_table = "| Col1 | Col2 |\n|------|------|\n| A | B |"
        result = pdf_generator._markdown_filter(md_table)
        assert "<table>" in result


class TestPDFGeneratorFormatNumber:
    """Tests for number formatting filter."""

    def test_format_number_integer(self, pdf_generator):
        """Format number should add thousands separator."""
        result = pdf_generator._format_number(1234567)
        assert result == "1,234,567"

    def test_format_number_with_decimals(self, pdf_generator):
        """Format number with decimals should round correctly."""
        result = pdf_generator._format_number(1234.5678, decimals=2)
        assert result == "1,234.57"

    def test_format_number_none(self, pdf_generator):
        """Format number should handle None."""
        result = pdf_generator._format_number(None)
        assert result == "N/A"

    def test_format_number_string(self, pdf_generator):
        """Format number should handle strings gracefully."""
        result = pdf_generator._format_number("not a number")
        assert result == "not a number"


class TestPDFGeneratorGetTemplateName:
    """Tests for template name resolution."""

    def test_get_template_executive_summary(self, pdf_generator):
        """Executive summary should use correct template."""
        result = pdf_generator._get_template_name("executive_summary")
        assert result == "executive_summary.html"

    def test_get_template_detailed_analysis(self, pdf_generator):
        """Detailed analysis should use correct template."""
        result = pdf_generator._get_template_name("detailed_analysis")
        assert result == "detailed_analysis.html"

    def test_get_template_web_report(self, pdf_generator):
        """Web report should use correct template."""
        result = pdf_generator._get_template_name("web_report")
        assert result == "web_report.html"

    def test_get_template_unknown(self, pdf_generator):
        """Unknown type should fall back to base template."""
        result = pdf_generator._get_template_name("unknown_type")
        assert result == "base.html"


class TestPDFGeneratorPrepareContext:
    """Tests for context preparation."""

    def test_prepare_context_basic(self, pdf_generator, sample_content, sample_geojson):
        """Prepare context should create complete context dict."""
        context = pdf_generator._prepare_context(
            "Test Report", "executive_summary", sample_content, sample_geojson
        )

        assert context["title"] == "Test Report"
        assert context["report_type"] == "executive_summary"
        assert context["feature_count"] == 1
        assert context["has_map"] is True
        assert "generated_at" in context
        assert context["content"] == sample_content

    def test_prepare_context_no_geojson(self, pdf_generator, sample_content):
        """Prepare context without GeoJSON should handle it."""
        context = pdf_generator._prepare_context(
            "Test Report", "executive_summary", sample_content, None
        )

        assert context["feature_count"] == 0
        assert context["has_map"] is False
        assert context["geojson_str"] == "null"

    def test_prepare_context_empty_features(self, pdf_generator, sample_content):
        """Prepare context with empty features should handle it."""
        context = pdf_generator._prepare_context(
            "Test Report", "executive_summary", sample_content, {"features": []}
        )

        assert context["feature_count"] == 0
        assert context["has_map"] is False


class TestPDFGeneratorExtractDataTable:
    """Tests for data table extraction."""

    def test_extract_data_table_basic(self, pdf_generator, sample_geojson):
        """Extract data table should return feature properties."""
        rows = pdf_generator._extract_data_table(sample_geojson)

        assert len(rows) == 1
        assert rows[0]["name"] == "Test Feature"
        assert rows[0]["value"] == 42

    def test_extract_data_table_max_rows(self, pdf_generator):
        """Extract data table should respect max_rows."""
        geojson = {
            "features": [
                {"properties": {"id": i}} for i in range(100)
            ]
        }
        rows = pdf_generator._extract_data_table(geojson, max_rows=10)

        assert len(rows) == 10

    def test_extract_data_table_excludes_internal(self, pdf_generator):
        """Extract data table should exclude internal fields."""
        geojson = {
            "features": [
                {"properties": {"name": "Test", "_id": "internal", "geom": "excluded"}}
            ]
        }
        rows = pdf_generator._extract_data_table(geojson)

        assert "_id" not in rows[0]
        assert "geom" not in rows[0]
        assert "name" in rows[0]

    def test_extract_data_table_empty(self, pdf_generator):
        """Extract data table from empty GeoJSON should return empty list."""
        assert pdf_generator._extract_data_table(None) == []
        assert pdf_generator._extract_data_table({}) == []
        assert pdf_generator._extract_data_table({"features": []}) == []


class TestPDFGeneratorRenderHtml:
    """Tests for HTML rendering."""

    def test_render_html_returns_string(self, pdf_generator, sample_content, sample_geojson):
        """Render HTML should return HTML string."""
        result = pdf_generator.render_html(
            "Test Report", "executive_summary", sample_content, sample_geojson
        )

        assert isinstance(result, str)
        assert "Test Report" in result
        assert "<html" in result or "<!DOCTYPE" in result


class TestPDFGeneratorGenerate:
    """Tests for PDF generation."""

    @pytest.mark.asyncio
    async def test_generate_creates_file(self, pdf_generator, sample_content, sample_geojson):
        """Generate should create output file."""
        report_id = uuid4()

        with tempfile.TemporaryDirectory() as tmpdir:
            file_path, file_size = await pdf_generator.generate(
                report_id=report_id,
                title="Test Report",
                report_type="executive_summary",
                content=sample_content,
                geojson=sample_geojson,
                output_dir=tmpdir,
            )

            assert Path(file_path).exists()
            assert file_size > 0

    @pytest.mark.asyncio
    async def test_generate_creates_output_dir(self, pdf_generator, sample_content, sample_geojson):
        """Generate should create output directory if it doesn't exist."""
        report_id = uuid4()

        with tempfile.TemporaryDirectory() as tmpdir:
            new_dir = Path(tmpdir) / "new_subdir"
            file_path, _ = await pdf_generator.generate(
                report_id=report_id,
                title="Test Report",
                report_type="executive_summary",
                content=sample_content,
                geojson=sample_geojson,
                output_dir=str(new_dir),
            )

            assert new_dir.exists()
            assert Path(file_path).exists()


class TestPDFGeneratorSingleton:
    """Tests for singleton pattern."""

    def test_get_pdf_generator_returns_same_instance(self):
        """get_pdf_generator should return the same instance."""
        get_pdf_generator.cache_clear()

        generator1 = get_pdf_generator()
        generator2 = get_pdf_generator()

        assert generator1 is generator2

    def test_get_pdf_generator_returns_pdf_generator_instance(self):
        """get_pdf_generator should return PDFGenerator instance."""
        generator = get_pdf_generator()
        assert isinstance(generator, PDFGenerator)


# =============================================================================
# PPTX Generator Tests
# =============================================================================


@pytest.fixture
def pptx_generator():
    """Create a PPTXGenerator instance."""
    return PPTXGenerator()


@pytest.fixture
def sample_slides():
    """Sample slide content for testing."""
    return [
        {
            "slide_number": 1,
            "title": "Analysis Results",
            "layout": "title",
            "subtitle": "Key findings from spatial analysis",
            "bullets": [],
            "notes": "Introduction slide",
        },
        {
            "slide_number": 2,
            "title": "Key Findings",
            "layout": "content",
            "bullets": [
                "Finding 1: Significant result",
                "Finding 2: Another important result",
                "Finding 3: Third finding",
            ],
            "notes": "Discuss each finding in detail",
        },
        {
            "slide_number": 3,
            "title": "Geographic Distribution",
            "layout": "image",
            "bullets": [],
            "notes": "Map visualization",
        },
    ]


class TestPPTXGeneratorGetLayoutIndex:
    """Tests for layout index resolution."""

    def test_layout_title(self, pptx_generator):
        """Title layout should return index 0."""
        assert pptx_generator._get_layout_index("title") == 0

    def test_layout_content(self, pptx_generator):
        """Content layout should return index 1."""
        assert pptx_generator._get_layout_index("content") == 1

    def test_layout_section(self, pptx_generator):
        """Section layout should return index 2."""
        assert pptx_generator._get_layout_index("section") == 2

    def test_layout_two_column(self, pptx_generator):
        """Two column layout should return index 3."""
        assert pptx_generator._get_layout_index("two_column") == 3

    def test_layout_blank(self, pptx_generator):
        """Blank layout should return index 6."""
        assert pptx_generator._get_layout_index("blank") == 6

    def test_layout_unknown(self, pptx_generator):
        """Unknown layout should default to content (1)."""
        assert pptx_generator._get_layout_index("unknown") == 1


class TestPPTXGeneratorPptxAvailable:
    """Tests for python-pptx availability."""

    def test_pptx_available_attribute_exists(self, pptx_generator):
        """Generator should have _pptx_available attribute."""
        assert hasattr(pptx_generator, "_pptx_available")

    def test_pptx_not_available_raises_error(self):
        """Generate should raise error if pptx not available."""
        generator = PPTXGenerator()
        generator._pptx_available = False

        with pytest.raises(PPTXGenerationError, match="not installed"):
            import asyncio
            asyncio.get_event_loop().run_until_complete(
                generator.generate(
                    report_id=uuid4(),
                    title="Test",
                    slides=[],
                    output_dir="/tmp",
                )
            )


class TestPPTXGeneratorGenerate:
    """Tests for PPTX generation."""

    @pytest.mark.asyncio
    async def test_generate_creates_file(self, pptx_generator, sample_slides):
        """Generate should create PPTX file."""
        if not pptx_generator._pptx_available:
            pytest.skip("python-pptx not installed")

        report_id = uuid4()

        with tempfile.TemporaryDirectory() as tmpdir:
            file_path, file_size = await pptx_generator.generate(
                report_id=report_id,
                title="Test Presentation",
                slides=sample_slides,
                output_dir=tmpdir,
            )

            assert Path(file_path).exists()
            assert file_path.endswith(".pptx")
            assert file_size > 0

    @pytest.mark.asyncio
    async def test_generate_creates_output_dir(self, pptx_generator, sample_slides):
        """Generate should create output directory if needed."""
        if not pptx_generator._pptx_available:
            pytest.skip("python-pptx not installed")

        report_id = uuid4()

        with tempfile.TemporaryDirectory() as tmpdir:
            new_dir = Path(tmpdir) / "new_subdir"
            file_path, _ = await pptx_generator.generate(
                report_id=report_id,
                title="Test Presentation",
                slides=sample_slides,
                output_dir=str(new_dir),
            )

            assert new_dir.exists()
            assert Path(file_path).exists()

    @pytest.mark.asyncio
    async def test_generate_empty_slides(self, pptx_generator):
        """Generate with empty slides should create valid file."""
        if not pptx_generator._pptx_available:
            pytest.skip("python-pptx not installed")

        report_id = uuid4()

        with tempfile.TemporaryDirectory() as tmpdir:
            file_path, file_size = await pptx_generator.generate(
                report_id=report_id,
                title="Empty Presentation",
                slides=[],
                output_dir=tmpdir,
            )

            assert Path(file_path).exists()
            assert file_size > 0

    @pytest.mark.asyncio
    async def test_generate_with_all_layouts(self, pptx_generator):
        """Generate with all layout types should work."""
        if not pptx_generator._pptx_available:
            pytest.skip("python-pptx not installed")

        slides = [
            {"title": "Title", "layout": "title", "bullets": []},
            {"title": "Content", "layout": "content", "bullets": ["Point 1"]},
            {"title": "Section", "layout": "section", "bullets": []},
            {"title": "Two Column", "layout": "two_column", "bullets": ["Left", "Right"]},
            {"title": "Image", "layout": "image", "bullets": []},
            {"title": "Chart", "layout": "chart", "bullets": []},
            {"title": "Blank", "layout": "blank", "bullets": []},
        ]

        report_id = uuid4()

        with tempfile.TemporaryDirectory() as tmpdir:
            file_path, _ = await pptx_generator.generate(
                report_id=report_id,
                title="All Layouts",
                slides=slides,
                output_dir=tmpdir,
            )

            assert Path(file_path).exists()

    @pytest.mark.asyncio
    async def test_generate_with_notes(self, pptx_generator):
        """Generate with speaker notes should include them."""
        if not pptx_generator._pptx_available:
            pytest.skip("python-pptx not installed")

        slides = [
            {
                "title": "Slide with Notes",
                "layout": "content",
                "bullets": ["Point 1"],
                "notes": "These are speaker notes for the presenter.",
            }
        ]

        report_id = uuid4()

        with tempfile.TemporaryDirectory() as tmpdir:
            file_path, _ = await pptx_generator.generate(
                report_id=report_id,
                title="Presentation with Notes",
                slides=slides,
                output_dir=tmpdir,
            )

            assert Path(file_path).exists()

    @pytest.mark.asyncio
    async def test_generate_limits_bullets(self, pptx_generator):
        """Generate should limit bullets to 7 per slide."""
        if not pptx_generator._pptx_available:
            pytest.skip("python-pptx not installed")

        slides = [
            {
                "title": "Many Bullets",
                "layout": "content",
                "bullets": [f"Point {i}" for i in range(20)],  # 20 bullets
            }
        ]

        report_id = uuid4()

        with tempfile.TemporaryDirectory() as tmpdir:
            # Should not raise error
            file_path, _ = await pptx_generator.generate(
                report_id=report_id,
                title="Test",
                slides=slides,
                output_dir=tmpdir,
            )

            assert Path(file_path).exists()


class TestPPTXGeneratorSingleton:
    """Tests for singleton pattern."""

    def test_get_pptx_generator_returns_same_instance(self):
        """get_pptx_generator should return the same instance."""
        get_pptx_generator.cache_clear()

        generator1 = get_pptx_generator()
        generator2 = get_pptx_generator()

        assert generator1 is generator2

    def test_get_pptx_generator_returns_pptx_generator_instance(self):
        """get_pptx_generator should return PPTXGenerator instance."""
        generator = get_pptx_generator()
        assert isinstance(generator, PPTXGenerator)
