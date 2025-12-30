"""
PowerPoint report generator using python-pptx.

Generates professional presentation decks with:
- Title slides
- Content slides with bullet points
- Data visualization placeholders
- Speaker notes
"""
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import UUID

logger = logging.getLogger(__name__)


class PPTXGenerationError(Exception):
    """Raised when PPTX generation fails."""

    pass


class PPTXGenerator:
    """
    Generate PowerPoint presentations from slide content.

    Uses python-pptx for creating .pptx files with
    professional layouts and styling.
    """

    def __init__(self):
        # Import pptx here to handle optional dependency gracefully
        try:
            from pptx import Presentation
            from pptx.util import Inches, Pt
            from pptx.dml.color import RGBColor
            from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

            self._pptx_available = True
            self._Presentation = Presentation
            self._Inches = Inches
            self._Pt = Pt
            self._RGBColor = RGBColor
            self._PP_ALIGN = PP_ALIGN
            self._MSO_ANCHOR = MSO_ANCHOR
        except ImportError:
            logger.warning("python-pptx not installed")
            self._pptx_available = False

    async def generate(
        self,
        report_id: UUID,
        title: str,
        slides: list[dict[str, Any]],
        output_dir: str,
    ) -> tuple[str, int]:
        """
        Generate a PowerPoint presentation.

        Args:
            report_id: Report UUID for filename
            title: Presentation title
            slides: List of slide content dicts
            output_dir: Directory to save the PPTX

        Returns:
            Tuple of (file_path, file_size_bytes)

        Raises:
            PPTXGenerationError: If generation fails
        """
        if not self._pptx_available:
            raise PPTXGenerationError("python-pptx is not installed")

        try:
            # Ensure output directory exists
            Path(output_dir).mkdir(parents=True, exist_ok=True)

            # Create presentation
            prs = self._Presentation()

            # Set slide dimensions (16:9 aspect ratio)
            prs.slide_width = self._Inches(13.333)
            prs.slide_height = self._Inches(7.5)

            # Add slides
            for slide_data in slides:
                self._add_slide(prs, slide_data)

            # Save presentation
            output_path = Path(output_dir) / f"{report_id}.pptx"
            prs.save(str(output_path))

            file_size = output_path.stat().st_size
            logger.info(f"Generated PPTX report: {output_path} ({file_size} bytes)")

            return str(output_path), file_size

        except Exception as e:
            logger.exception(f"PPTX generation failed: {e}")
            raise PPTXGenerationError(f"Failed to generate PPTX: {e}") from e

    def _add_slide(self, prs, slide_data: dict[str, Any]) -> None:
        """Add a slide to the presentation."""
        layout_type = slide_data.get("layout", "content")
        title_text = slide_data.get("title", "")
        bullets = slide_data.get("bullets", [])
        notes = slide_data.get("notes", "")

        # Get appropriate layout
        layout_index = self._get_layout_index(layout_type)
        slide_layout = prs.slide_layouts[layout_index]
        slide = prs.slides.add_slide(slide_layout)

        # Add title
        if slide.shapes.title:
            slide.shapes.title.text = title_text
            # Style the title
            for paragraph in slide.shapes.title.text_frame.paragraphs:
                paragraph.font.size = self._Pt(36)
                paragraph.font.bold = True

        # Add content based on layout
        if layout_type == "title":
            self._add_title_slide_content(slide, slide_data)
        elif layout_type in ("content", "two_column"):
            self._add_bullet_content(slide, bullets)
        elif layout_type == "image":
            self._add_image_placeholder(slide, slide_data)
        elif layout_type == "chart":
            self._add_chart_placeholder(slide, slide_data)

        # Add speaker notes
        if notes and slide.notes_slide:
            slide.notes_slide.notes_text_frame.text = notes

    def _get_layout_index(self, layout_type: str) -> int:
        """Get PowerPoint layout index for a layout type."""
        # Default PowerPoint template layout indices:
        # 0: Title Slide
        # 1: Title and Content
        # 2: Section Header
        # 3: Two Content
        # 4: Comparison
        # 5: Title Only
        # 6: Blank
        layouts = {
            "title": 0,
            "content": 1,
            "section": 2,
            "two_column": 3,
            "comparison": 4,
            "title_only": 5,
            "blank": 6,
            "image": 5,  # Title only, we'll add image manually
            "chart": 5,  # Title only, we'll add chart placeholder manually
        }
        return layouts.get(layout_type, 1)

    def _add_title_slide_content(self, slide, slide_data: dict[str, Any]) -> None:
        """Add content to a title slide."""
        # Find subtitle placeholder
        for shape in slide.shapes:
            if shape.has_text_frame and shape != slide.shapes.title:
                subtitle = slide_data.get("subtitle", "")
                if not subtitle and slide_data.get("bullets"):
                    subtitle = slide_data["bullets"][0] if slide_data["bullets"] else ""
                shape.text = subtitle
                for paragraph in shape.text_frame.paragraphs:
                    paragraph.font.size = self._Pt(24)
                break

    def _add_bullet_content(self, slide, bullets: list[str]) -> None:
        """Add bullet points to a slide."""
        # Find content placeholder
        content_placeholder = None
        for shape in slide.shapes:
            if shape.has_text_frame and shape != slide.shapes.title:
                content_placeholder = shape
                break

        if content_placeholder and bullets:
            tf = content_placeholder.text_frame
            tf.clear()

            for i, bullet in enumerate(bullets[:7]):  # Max 7 bullets
                if i == 0:
                    p = tf.paragraphs[0]
                else:
                    p = tf.add_paragraph()

                p.text = bullet
                p.font.size = self._Pt(24)
                p.level = 0

    def _add_image_placeholder(self, slide, slide_data: dict[str, Any]) -> None:
        """Add an image placeholder to the slide."""
        # Add a text box indicating where an image should go
        left = self._Inches(1)
        top = self._Inches(2)
        width = self._Inches(11.333)
        height = self._Inches(4.5)

        textbox = slide.shapes.add_textbox(left, top, width, height)
        tf = textbox.text_frame
        p = tf.paragraphs[0]
        p.text = "[Map or Image Visualization]"
        p.font.size = self._Pt(18)
        p.font.italic = True
        p.alignment = self._PP_ALIGN.CENTER

    def _add_chart_placeholder(self, slide, slide_data: dict[str, Any]) -> None:
        """Add a chart placeholder to the slide."""
        left = self._Inches(1)
        top = self._Inches(2)
        width = self._Inches(11.333)
        height = self._Inches(4.5)

        textbox = slide.shapes.add_textbox(left, top, width, height)
        tf = textbox.text_frame
        p = tf.paragraphs[0]
        p.text = "[Chart Visualization]"
        p.font.size = self._Pt(18)
        p.font.italic = True
        p.alignment = self._PP_ALIGN.CENTER


@lru_cache(maxsize=1)
def get_pptx_generator() -> PPTXGenerator:
    """Get or create the PPTXGenerator singleton."""
    return PPTXGenerator()
