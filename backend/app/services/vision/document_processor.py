"""
DocumentProcessor - PDF document processing for text and image extraction.

Handles:
- Text extraction from PDFs
- Table extraction
- Embedded image extraction
- Multi-page document processing
"""

import io
import logging
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from app.services.vision.exceptions import DocumentProcessingError

logger = logging.getLogger(__name__)

# Maximum pages to process
MAX_PAGES = 50
MIN_IMAGE_SIZE = (100, 100)


@dataclass
class PageContent:
    """Content extracted from a single page."""

    page_number: int
    text: str
    tables: list[list[list[str]]] = field(default_factory=list)
    images: list[bytes] = field(default_factory=list)


@dataclass
class ExtractedImage:
    """An image extracted from a document."""

    page_number: int
    image_data: bytes
    width: int
    height: int
    format: str


@dataclass
class DocumentProcessingResult:
    """Result of document processing."""

    total_pages: int
    pages_processed: int
    text_content: str
    pages: list[PageContent]
    tables: list[dict[str, Any]]
    images: list[ExtractedImage]
    warnings: list[str] = field(default_factory=list)


class DocumentProcessor:
    """
    Service for PDF document processing and content extraction.

    Uses pdfplumber for text/table extraction with OCR fallback capability.
    """

    def __init__(
        self,
        max_pages: int = MAX_PAGES,
        min_image_size: tuple[int, int] = MIN_IMAGE_SIZE,
    ):
        self.max_pages = max_pages
        self.min_image_size = min_image_size

    async def process_pdf(
        self,
        file_data: bytes,
        extract_images: bool = True,
        extract_tables: bool = True,
        page_range: tuple[int, int] | None = None,
    ) -> DocumentProcessingResult:
        """
        Process a PDF document and extract content.

        Args:
            file_data: Raw PDF file bytes
            extract_images: Whether to extract embedded images
            extract_tables: Whether to extract tables
            page_range: Optional (start, end) page range (1-indexed)

        Returns:
            DocumentProcessingResult with extracted content

        Raises:
            DocumentProcessingError: If processing fails
        """
        try:
            import pdfplumber
        except ImportError as e:
            raise DocumentProcessingError(
                "pdfplumber not installed. Install with: pip install pdfplumber"
            ) from e

        warnings: list[str] = []
        pages: list[PageContent] = []
        all_tables: list[dict[str, Any]] = []
        all_images: list[ExtractedImage] = []
        all_text_parts: list[str] = []

        try:
            with pdfplumber.open(io.BytesIO(file_data)) as pdf:
                total_pages = len(pdf.pages)

                # Determine page range
                start_page = 1
                end_page = min(total_pages, self.max_pages)

                if page_range:
                    start_page = max(1, page_range[0])
                    end_page = min(total_pages, page_range[1], self.max_pages)

                if total_pages > self.max_pages:
                    warnings.append(
                        f"Document has {total_pages} pages, processing first {self.max_pages} only"
                    )

                # Process each page
                for page_num in range(start_page - 1, end_page):
                    page = pdf.pages[page_num]
                    page_content = PageContent(page_number=page_num + 1, text="")

                    # Extract text
                    try:
                        page_text = page.extract_text() or ""
                        page_content.text = page_text
                        all_text_parts.append(page_text)
                    except Exception as e:
                        logger.warning(f"Failed to extract text from page {page_num + 1}: {e}")
                        warnings.append(f"Text extraction failed for page {page_num + 1}")

                    # Extract tables
                    if extract_tables:
                        try:
                            tables = page.extract_tables() or []
                            for table_idx, table in enumerate(tables):
                                if table:
                                    page_content.tables.append(table)
                                    all_tables.append({
                                        "page": page_num + 1,
                                        "table_index": table_idx,
                                        "rows": len(table),
                                        "data": table,
                                    })
                        except Exception as e:
                            logger.warning(f"Failed to extract tables from page {page_num + 1}: {e}")

                    # Extract images
                    if extract_images:
                        try:
                            page_images = self._extract_page_images(page, page_num + 1)
                            for img in page_images:
                                page_content.images.append(img.image_data)
                                all_images.append(img)
                        except Exception as e:
                            logger.warning(f"Failed to extract images from page {page_num + 1}: {e}")

                    pages.append(page_content)

                return DocumentProcessingResult(
                    total_pages=total_pages,
                    pages_processed=len(pages),
                    text_content="\n\n".join(all_text_parts),
                    pages=pages,
                    tables=all_tables,
                    images=all_images,
                    warnings=warnings,
                )

        except Exception as e:
            logger.error(f"PDF processing failed: {e}")
            raise DocumentProcessingError(f"Failed to process PDF: {e}") from e

    def _extract_page_images(
        self,
        page: Any,  # pdfplumber.Page
        page_number: int,
    ) -> list[ExtractedImage]:
        """Extract images from a PDF page."""
        extracted_images: list[ExtractedImage] = []

        try:
            # Get images from page
            images = page.images or []

            for img_idx, img in enumerate(images):
                try:
                    # Check image size
                    width = img.get("width", 0)
                    height = img.get("height", 0)

                    if width < self.min_image_size[0] or height < self.min_image_size[1]:
                        continue

                    # Try to extract image data
                    # Note: pdfplumber images are complex, we extract coordinates and crop
                    x0, y0, x1, y1 = img["x0"], img["top"], img["x1"], img["bottom"]

                    # Create a cropped image from the page
                    page_image = page.to_image(resolution=150)
                    cropped = page_image.original.crop((
                        int(x0 * 150 / 72),
                        int(y0 * 150 / 72),
                        int(x1 * 150 / 72),
                        int(y1 * 150 / 72),
                    ))

                    # Convert to bytes
                    img_buffer = io.BytesIO()
                    cropped.save(img_buffer, format="PNG")
                    img_bytes = img_buffer.getvalue()

                    extracted_images.append(ExtractedImage(
                        page_number=page_number,
                        image_data=img_bytes,
                        width=cropped.width,
                        height=cropped.height,
                        format="PNG",
                    ))

                except Exception as e:
                    logger.debug(f"Failed to extract image {img_idx} from page {page_number}: {e}")

        except Exception as e:
            logger.warning(f"Image extraction failed for page {page_number}: {e}")

        return extracted_images

    async def extract_text_only(
        self,
        file_data: bytes,
        page_range: tuple[int, int] | None = None,
    ) -> str:
        """
        Extract only text content from a PDF.

        Args:
            file_data: Raw PDF file bytes
            page_range: Optional (start, end) page range

        Returns:
            Extracted text content
        """
        result = await self.process_pdf(
            file_data,
            extract_images=False,
            extract_tables=False,
            page_range=page_range,
        )
        return result.text_content

    async def extract_tables_only(
        self,
        file_data: bytes,
    ) -> list[dict[str, Any]]:
        """
        Extract only tables from a PDF.

        Args:
            file_data: Raw PDF file bytes

        Returns:
            List of extracted tables with metadata
        """
        result = await self.process_pdf(
            file_data,
            extract_images=False,
            extract_tables=True,
        )
        return result.tables


@lru_cache(maxsize=1)
def get_document_processor() -> DocumentProcessor:
    """Get or create the DocumentProcessor singleton."""
    return DocumentProcessor()
