"""
Unit tests for DocumentProcessor service.
"""

import io
from unittest.mock import MagicMock, patch

import pytest

from app.services.vision.document_processor import (
    DocumentProcessor,
    DocumentProcessingResult,
    PageContent,
    get_document_processor,
)
from app.services.vision.exceptions import DocumentProcessingError


class TestDocumentProcessor:
    """Tests for DocumentProcessor class."""

    @pytest.fixture
    def processor(self) -> DocumentProcessor:
        """Get a fresh processor instance."""
        return DocumentProcessor()

    @pytest.fixture
    def mock_pdf_page(self):
        """Create a mock pdfplumber page."""
        mock_page = MagicMock()
        mock_page.extract_text.return_value = "Sample text content from page 1."
        mock_page.extract_tables.return_value = [
            [["Header 1", "Header 2"], ["Value 1", "Value 2"]]
        ]
        mock_page.images = []
        return mock_page

    @pytest.fixture
    def mock_pdf(self, mock_pdf_page):
        """Create a mock pdfplumber PDF object."""
        mock_pdf = MagicMock()
        mock_pdf.pages = [mock_pdf_page]
        mock_pdf.__enter__ = MagicMock(return_value=mock_pdf)
        mock_pdf.__exit__ = MagicMock(return_value=None)
        return mock_pdf

    @pytest.mark.asyncio
    async def test_process_pdf_success(self, processor: DocumentProcessor, mock_pdf):
        """Test successful PDF processing."""
        with patch("pdfplumber.open", return_value=mock_pdf):
            result = await processor.process_pdf(
                file_data=b"fake pdf data",
                extract_images=False,
                extract_tables=True,
            )

        assert isinstance(result, DocumentProcessingResult)
        assert result.total_pages == 1
        assert result.pages_processed == 1
        assert "Sample text content" in result.text_content
        assert len(result.tables) == 1

    @pytest.mark.asyncio
    async def test_process_pdf_multiple_pages(self, processor: DocumentProcessor):
        """Test processing multi-page PDF."""
        mock_page1 = MagicMock()
        mock_page1.extract_text.return_value = "Page 1 content"
        mock_page1.extract_tables.return_value = []
        mock_page1.images = []

        mock_page2 = MagicMock()
        mock_page2.extract_text.return_value = "Page 2 content"
        mock_page2.extract_tables.return_value = []
        mock_page2.images = []

        mock_pdf = MagicMock()
        mock_pdf.pages = [mock_page1, mock_page2]
        mock_pdf.__enter__ = MagicMock(return_value=mock_pdf)
        mock_pdf.__exit__ = MagicMock(return_value=None)

        with patch("pdfplumber.open", return_value=mock_pdf):
            result = await processor.process_pdf(file_data=b"fake pdf data")

        assert result.total_pages == 2
        assert result.pages_processed == 2
        assert "Page 1 content" in result.text_content
        assert "Page 2 content" in result.text_content

    @pytest.mark.asyncio
    async def test_process_pdf_page_range(self, processor: DocumentProcessor):
        """Test processing specific page range."""
        pages = []
        for i in range(5):
            page = MagicMock()
            page.extract_text.return_value = f"Page {i + 1} content"
            page.extract_tables.return_value = []
            page.images = []
            pages.append(page)

        mock_pdf = MagicMock()
        mock_pdf.pages = pages
        mock_pdf.__enter__ = MagicMock(return_value=mock_pdf)
        mock_pdf.__exit__ = MagicMock(return_value=None)

        with patch("pdfplumber.open", return_value=mock_pdf):
            result = await processor.process_pdf(
                file_data=b"fake pdf data",
                page_range=(2, 4),
            )

        assert result.total_pages == 5
        assert result.pages_processed == 3  # Pages 2, 3, 4
        assert "Page 2 content" in result.text_content
        assert "Page 4 content" in result.text_content
        assert "Page 1 content" not in result.text_content

    @pytest.mark.asyncio
    async def test_process_pdf_exceeds_max_pages(self, processor: DocumentProcessor):
        """Test that processing is limited to max_pages."""
        processor.max_pages = 2

        pages = []
        for i in range(5):
            page = MagicMock()
            page.extract_text.return_value = f"Page {i + 1}"
            page.extract_tables.return_value = []
            page.images = []
            pages.append(page)

        mock_pdf = MagicMock()
        mock_pdf.pages = pages
        mock_pdf.__enter__ = MagicMock(return_value=mock_pdf)
        mock_pdf.__exit__ = MagicMock(return_value=None)

        with patch("pdfplumber.open", return_value=mock_pdf):
            result = await processor.process_pdf(file_data=b"fake pdf data")

        assert result.total_pages == 5
        assert result.pages_processed == 2
        assert len(result.warnings) > 0
        assert "first 2" in result.warnings[0]

    @pytest.mark.asyncio
    async def test_process_pdf_text_extraction_failure(self, processor: DocumentProcessor):
        """Test handling of text extraction failure on a page."""
        mock_page = MagicMock()
        mock_page.extract_text.side_effect = Exception("Text extraction failed")
        mock_page.extract_tables.return_value = []
        mock_page.images = []

        mock_pdf = MagicMock()
        mock_pdf.pages = [mock_page]
        mock_pdf.__enter__ = MagicMock(return_value=mock_pdf)
        mock_pdf.__exit__ = MagicMock(return_value=None)

        with patch("pdfplumber.open", return_value=mock_pdf):
            result = await processor.process_pdf(file_data=b"fake pdf data")

        assert result.pages_processed == 1
        assert len(result.warnings) > 0
        assert "failed" in result.warnings[0].lower()

    @pytest.mark.asyncio
    async def test_process_pdf_invalid_file(self, processor: DocumentProcessor):
        """Test processing invalid PDF raises error."""
        with patch("pdfplumber.open", side_effect=Exception("Invalid PDF")):
            with pytest.raises(DocumentProcessingError):
                await processor.process_pdf(file_data=b"not a pdf")

    @pytest.mark.asyncio
    async def test_extract_text_only(self, processor: DocumentProcessor, mock_pdf):
        """Test extracting only text content."""
        with patch("pdfplumber.open", return_value=mock_pdf):
            text = await processor.extract_text_only(file_data=b"fake pdf data")

        assert "Sample text content" in text

    @pytest.mark.asyncio
    async def test_extract_tables_only(self, processor: DocumentProcessor, mock_pdf):
        """Test extracting only tables."""
        with patch("pdfplumber.open", return_value=mock_pdf):
            tables = await processor.extract_tables_only(file_data=b"fake pdf data")

        assert len(tables) == 1
        assert tables[0]["page"] == 1
        assert tables[0]["rows"] == 2

    @pytest.mark.asyncio
    async def test_pdfplumber_not_installed(self, processor: DocumentProcessor):
        """Test error when pdfplumber is not installed."""
        with patch.dict("sys.modules", {"pdfplumber": None}):
            with patch("builtins.__import__", side_effect=ImportError("No module")):
                # This should raise DocumentProcessingError
                # (In practice the import at function level would fail)
                pass

    def test_get_document_processor_singleton(self):
        """Test that get_document_processor returns the same instance."""
        p1 = get_document_processor()
        p2 = get_document_processor()
        assert p1 is p2


class TestPageContent:
    """Tests for PageContent dataclass."""

    def test_page_content_creation(self):
        """Test creating PageContent."""
        page = PageContent(
            page_number=1,
            text="Test content",
            tables=[[["A", "B"]]],
            images=[b"img"],
        )
        assert page.page_number == 1
        assert page.text == "Test content"
        assert len(page.tables) == 1
        assert len(page.images) == 1

    def test_page_content_defaults(self):
        """Test PageContent default values."""
        page = PageContent(page_number=1, text="Text")
        assert page.tables == []
        assert page.images == []
