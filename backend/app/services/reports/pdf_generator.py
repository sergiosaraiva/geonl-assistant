"""
PDF report generator using WeasyPrint.

Generates professional PDF reports from HTML templates with:
- Embedded maps (as static images or placeholders)
- Data tables
- Charts and visualizations
- Professional styling
"""
import json
import logging
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import UUID

import markdown as md
from jinja2 import Environment, FileSystemLoader, select_autoescape

logger = logging.getLogger(__name__)

# Get templates directory
TEMPLATES_DIR = Path(__file__).parent.parent.parent / "templates" / "reports"


class PDFGenerationError(Exception):
    """Raised when PDF generation fails."""

    pass


class PDFGenerator:
    """
    Generate PDF reports from templates.

    Uses WeasyPrint for HTML-to-PDF conversion with
    Jinja2 templates for content rendering.
    """

    def __init__(self):
        self.jinja_env = Environment(
            loader=FileSystemLoader(str(TEMPLATES_DIR)),
            autoescape=select_autoescape(["html", "xml"]),
        )
        # Add custom filters
        self.jinja_env.filters["markdown"] = self._markdown_filter
        self.jinja_env.filters["format_number"] = self._format_number

    @staticmethod
    def _markdown_filter(text: str) -> str:
        """Convert markdown to HTML."""
        if not text:
            return ""
        return md.markdown(text, extensions=["tables", "fenced_code"])

    @staticmethod
    def _format_number(value: Any, decimals: int = 0) -> str:
        """Format number with thousands separator."""
        if value is None:
            return "N/A"
        try:
            if decimals == 0:
                return f"{int(value):,}"
            return f"{float(value):,.{decimals}f}"
        except (ValueError, TypeError):
            return str(value)

    async def generate(
        self,
        report_id: UUID,
        title: str,
        report_type: str,
        content: dict[str, Any],
        geojson: dict[str, Any] | None,
        output_dir: str,
    ) -> tuple[str, int]:
        """
        Generate a PDF report.

        Args:
            report_id: Report UUID for filename
            title: Report title
            report_type: Type of report (executive_summary, detailed_analysis)
            content: Generated content from ContentGenerator
            geojson: GeoJSON data for map visualization
            output_dir: Directory to save the PDF

        Returns:
            Tuple of (file_path, file_size_bytes)

        Raises:
            PDFGenerationError: If PDF generation fails
        """
        try:
            # Ensure output directory exists
            Path(output_dir).mkdir(parents=True, exist_ok=True)

            # Select template based on report type
            template_name = self._get_template_name(report_type)
            template = self.jinja_env.get_template(template_name)

            # Prepare template context
            context = self._prepare_context(title, report_type, content, geojson)

            # Render HTML
            html_content = template.render(**context)

            # Generate PDF using WeasyPrint
            output_path = Path(output_dir) / f"{report_id}.pdf"

            # Import WeasyPrint here to handle optional dependency gracefully
            try:
                from weasyprint import HTML
            except ImportError:
                logger.warning("WeasyPrint not installed, generating HTML file instead")
                # Fallback to HTML if WeasyPrint not available
                output_path = Path(output_dir) / f"{report_id}.html"
                output_path.write_text(html_content, encoding="utf-8")
                file_size = output_path.stat().st_size
                return str(output_path), file_size

            # Generate PDF
            HTML(string=html_content).write_pdf(str(output_path))

            file_size = output_path.stat().st_size
            logger.info(f"Generated PDF report: {output_path} ({file_size} bytes)")

            return str(output_path), file_size

        except Exception as e:
            logger.exception(f"PDF generation failed: {e}")
            raise PDFGenerationError(f"Failed to generate PDF: {e}") from e

    def _get_template_name(self, report_type: str) -> str:
        """Get the template filename for a report type."""
        templates = {
            "executive_summary": "executive_summary.html",
            "detailed_analysis": "detailed_analysis.html",
            "presentation": "presentation.html",
            "web_report": "web_report.html",
        }
        return templates.get(report_type, "base.html")

    def _prepare_context(
        self,
        title: str,
        report_type: str,
        content: dict[str, Any],
        geojson: dict[str, Any] | None,
    ) -> dict[str, Any]:
        """Prepare the template context."""
        feature_count = len(geojson.get("features", [])) if geojson else 0

        # Extract data table from GeoJSON
        data_table = self._extract_data_table(geojson) if geojson else []

        return {
            "title": title,
            "report_type": report_type,
            "generated_at": datetime.now(UTC).strftime("%B %d, %Y"),
            "feature_count": feature_count,
            "content": content,
            "data_table": data_table,
            "has_map": geojson is not None and feature_count > 0,
            "geojson_str": json.dumps(geojson) if geojson else "null",
        }

    def _extract_data_table(
        self,
        geojson: dict[str, Any],
        max_rows: int = 50,
    ) -> list[dict[str, Any]]:
        """Extract tabular data from GeoJSON features."""
        if not geojson or "features" not in geojson:
            return []

        rows = []
        columns = set()

        for feature in geojson.get("features", [])[:max_rows]:
            props = feature.get("properties", {})
            # Clean properties
            clean_props = {
                k: v
                for k, v in props.items()
                if not k.startswith("_") and k != "geom" and v is not None
            }
            columns.update(clean_props.keys())
            rows.append(clean_props)

        return rows

    def render_html(
        self,
        title: str,
        report_type: str,
        content: dict[str, Any],
        geojson: dict[str, Any] | None,
    ) -> str:
        """
        Render report as HTML string (for web reports).

        Args:
            title: Report title
            report_type: Type of report
            content: Generated content
            geojson: GeoJSON data

        Returns:
            HTML string
        """
        template_name = self._get_template_name(report_type)
        template = self.jinja_env.get_template(template_name)
        context = self._prepare_context(title, report_type, content, geojson)
        return template.render(**context)


@lru_cache(maxsize=1)
def get_pdf_generator() -> PDFGenerator:
    """Get or create the PDFGenerator singleton."""
    return PDFGenerator()
