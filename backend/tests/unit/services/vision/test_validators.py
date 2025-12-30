"""
Unit tests for vision file validators.
"""

import io

import pytest
from PIL import Image

from app.services.vision.validators import (
    ALLOWED_DOCUMENT_TYPES,
    ALLOWED_IMAGE_TYPES,
    MAX_DOCUMENT_SIZE,
    MAX_IMAGE_SIZE,
    FileValidator,
    get_file_validator,
)


class TestFileValidator:
    """Tests for FileValidator class."""

    @pytest.fixture
    def validator(self) -> FileValidator:
        """Get a fresh validator instance."""
        return FileValidator()

    @pytest.fixture
    def valid_jpeg(self) -> bytes:
        """Generate a valid JPEG image."""
        img = Image.new("RGB", (800, 600), color="blue")
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG")
        return buffer.getvalue()

    @pytest.fixture
    def valid_png(self) -> bytes:
        """Generate a valid PNG image."""
        img = Image.new("RGB", (800, 600), color="red")
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        return buffer.getvalue()

    @pytest.fixture
    def valid_pdf(self) -> bytes:
        """Generate a minimal valid PDF."""
        # Minimal valid PDF structure
        pdf_content = b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>
endobj
xref
0 4
0000000000 65535 f
0000000009 00000 n
0000000058 00000 n
0000000115 00000 n
trailer
<< /Size 4 /Root 1 0 R >>
startxref
193
%%EOF"""
        return pdf_content

    # ==========================================================================
    # Image Validation Tests
    # ==========================================================================

    def test_validate_valid_jpeg(self, validator: FileValidator, valid_jpeg: bytes):
        """Test validation of a valid JPEG image."""
        result = validator.validate_image(
            file_data=valid_jpeg,
            content_type="image/jpeg",
            filename="test.jpg",
        )
        assert result.valid is True
        assert result.error is None
        assert result.file_info is not None
        assert result.file_info["width"] == 800
        assert result.file_info["height"] == 600

    def test_validate_valid_png(self, validator: FileValidator, valid_png: bytes):
        """Test validation of a valid PNG image."""
        result = validator.validate_image(
            file_data=valid_png,
            content_type="image/png",
            filename="test.png",
        )
        assert result.valid is True
        assert result.error is None

    def test_reject_unsupported_image_type(self, validator: FileValidator):
        """Test rejection of unsupported image types."""
        result = validator.validate_image(
            file_data=b"fake image data",
            content_type="image/bmp",
            filename="test.bmp",
        )
        assert result.valid is False
        assert "Unsupported image type" in result.error

    def test_reject_oversized_image(self, validator: FileValidator):
        """Test rejection of images that exceed size limit."""
        # Create data larger than MAX_IMAGE_SIZE
        large_data = b"x" * (MAX_IMAGE_SIZE + 1)
        result = validator.validate_image(
            file_data=large_data,
            content_type="image/jpeg",
            filename="large.jpg",
        )
        assert result.valid is False
        assert "too large" in result.error.lower()

    def test_reject_too_small_file(self, validator: FileValidator):
        """Test rejection of files that are too small."""
        result = validator.validate_image(
            file_data=b"tiny",
            content_type="image/jpeg",
            filename="tiny.jpg",
        )
        assert result.valid is False
        assert "too small" in result.error.lower()

    def test_reject_magic_byte_mismatch(self, validator: FileValidator, valid_png: bytes):
        """Test rejection when magic bytes don't match content type."""
        # PNG data claimed to be JPEG
        result = validator.validate_image(
            file_data=valid_png,
            content_type="image/jpeg",
            filename="fake.jpg",
        )
        assert result.valid is False
        assert "does not match" in result.error.lower()

    def test_reject_oversized_dimensions(self, validator: FileValidator):
        """Test rejection of images with dimensions too large."""
        # Create an image larger than MAX_IMAGE_DIMENSION
        img = Image.new("RGB", (5000, 5000), color="green")
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG")

        result = validator.validate_image(
            file_data=buffer.getvalue(),
            content_type="image/jpeg",
            filename="huge.jpg",
        )
        assert result.valid is False
        assert "dimensions too large" in result.error.lower()

    def test_reject_undersized_dimensions(self, validator: FileValidator):
        """Test rejection of images with dimensions too small."""
        img = Image.new("RGB", (20, 20), color="white")
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG")

        result = validator.validate_image(
            file_data=buffer.getvalue(),
            content_type="image/jpeg",
            filename="tiny.jpg",
        )
        assert result.valid is False
        assert "too small" in result.error.lower()

    def test_reject_corrupted_image(self, validator: FileValidator):
        """Test rejection of corrupted image data."""
        # Valid JPEG header but corrupted content - make it large enough to pass size check
        corrupted = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01" + b"garbage" * 100

        result = validator.validate_image(
            file_data=corrupted,
            content_type="image/jpeg",
            filename="corrupted.jpg",
        )
        assert result.valid is False
        # Could fail for various reasons - too small, invalid, or corrupted
        assert result.error is not None

    # ==========================================================================
    # Document Validation Tests
    # ==========================================================================

    def test_validate_valid_pdf(self, validator: FileValidator, valid_pdf: bytes):
        """Test validation of a valid PDF document."""
        result = validator.validate_document(
            file_data=valid_pdf,
            content_type="application/pdf",
            filename="test.pdf",
        )
        assert result.valid is True
        assert result.error is None

    def test_reject_unsupported_document_type(self, validator: FileValidator):
        """Test rejection of unsupported document types."""
        result = validator.validate_document(
            file_data=b"fake document",
            content_type="application/msword",
            filename="test.doc",
        )
        assert result.valid is False
        assert "Unsupported document type" in result.error

    def test_reject_oversized_document(self, validator: FileValidator):
        """Test rejection of documents that exceed size limit."""
        large_data = b"x" * (MAX_DOCUMENT_SIZE + 1)
        result = validator.validate_document(
            file_data=large_data,
            content_type="application/pdf",
            filename="large.pdf",
        )
        assert result.valid is False
        assert "too large" in result.error.lower()

    def test_reject_pdf_without_header(self, validator: FileValidator):
        """Test rejection of PDF without proper header."""
        result = validator.validate_document(
            file_data=b"not a pdf file",
            content_type="application/pdf",
            filename="fake.pdf",
        )
        assert result.valid is False

    def test_reject_pdf_without_eof(self, validator: FileValidator):
        """Test rejection of PDF without EOF marker."""
        # PDF header but no EOF - make it large enough to pass size check
        result = validator.validate_document(
            file_data=b"%PDF-1.4\n" + b"some content without eof marker" * 10,
            content_type="application/pdf",
            filename="incomplete.pdf",
        )
        assert result.valid is False
        assert "EOF" in result.error

    # ==========================================================================
    # Generic File Validation Tests
    # ==========================================================================

    def test_validate_file_routes_to_image(self, validator: FileValidator, valid_jpeg: bytes):
        """Test validate_file routes image types to validate_image."""
        result = validator.validate_file(
            file_data=valid_jpeg,
            content_type="image/jpeg",
            filename="test.jpg",
        )
        assert result.valid is True

    def test_validate_file_routes_to_document(self, validator: FileValidator, valid_pdf: bytes):
        """Test validate_file routes document types to validate_document."""
        result = validator.validate_file(
            file_data=valid_pdf,
            content_type="application/pdf",
            filename="test.pdf",
        )
        assert result.valid is True

    def test_validate_file_rejects_unknown_type(self, validator: FileValidator):
        """Test validate_file rejects unknown content types."""
        result = validator.validate_file(
            file_data=b"some data",
            content_type="application/octet-stream",
            filename="unknown.bin",
        )
        assert result.valid is False
        assert "Unsupported file type" in result.error

    # ==========================================================================
    # Singleton Tests
    # ==========================================================================

    def test_get_file_validator_singleton(self):
        """Test that get_file_validator returns the same instance."""
        v1 = get_file_validator()
        v2 = get_file_validator()
        assert v1 is v2


class TestAllowedTypes:
    """Tests for allowed type constants."""

    def test_common_image_types_allowed(self):
        """Test that common image types are in the allowlist."""
        assert "image/jpeg" in ALLOWED_IMAGE_TYPES
        assert "image/png" in ALLOWED_IMAGE_TYPES
        assert "image/webp" in ALLOWED_IMAGE_TYPES

    def test_pdf_allowed(self):
        """Test that PDF is in the document allowlist."""
        assert "application/pdf" in ALLOWED_DOCUMENT_TYPES

    def test_executable_not_allowed(self):
        """Test that executable types are not allowed."""
        all_allowed = ALLOWED_IMAGE_TYPES | ALLOWED_DOCUMENT_TYPES
        assert "application/x-executable" not in all_allowed
        assert "application/x-msdownload" not in all_allowed
