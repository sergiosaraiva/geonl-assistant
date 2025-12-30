"""
File validation for vision processing with comprehensive security measures.
"""

import io
import logging
from dataclasses import dataclass
from functools import lru_cache

from PIL import Image

logger = logging.getLogger(__name__)

# =============================================================================
# Configuration Constants
# =============================================================================

# Allowed MIME types
ALLOWED_IMAGE_TYPES = frozenset([
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/tiff",
    "image/gif",
])

ALLOWED_DOCUMENT_TYPES = frozenset([
    "application/pdf",
])

ALL_ALLOWED_TYPES = ALLOWED_IMAGE_TYPES | ALLOWED_DOCUMENT_TYPES

# Size limits
MAX_IMAGE_SIZE = 10 * 1024 * 1024  # 10MB
MAX_DOCUMENT_SIZE = 20 * 1024 * 1024  # 20MB
MAX_DOCUMENT_PAGES = 50

# Image dimension limits (prevent memory issues)
MAX_IMAGE_DIMENSION = 4096
MIN_IMAGE_DIMENSION = 50
MAX_IMAGE_PIXELS = 16_000_000  # 16 megapixels

# Magic bytes for file type verification
MAGIC_BYTES = {
    "image/jpeg": [b"\xff\xd8\xff"],
    "image/png": [b"\x89PNG\r\n\x1a\n"],
    "image/gif": [b"GIF87a", b"GIF89a"],
    "image/webp": [b"RIFF"],  # WebP starts with RIFF, needs further validation
    "image/tiff": [b"II\x2a\x00", b"MM\x00\x2a"],  # Little and big endian
    "application/pdf": [b"%PDF-"],
}


@dataclass
class ValidationResult:
    """Result of file validation."""
    valid: bool
    error: str | None = None
    warnings: list[str] | None = None
    file_info: dict | None = None


class FileValidator:
    """
    Validates uploaded files for vision processing.

    Security measures:
    - MIME type verification
    - Magic byte verification
    - File size limits
    - Image dimension limits
    - Pixel count limits (prevent decompression bombs)
    """

    def __init__(
        self,
        max_image_size: int = MAX_IMAGE_SIZE,
        max_document_size: int = MAX_DOCUMENT_SIZE,
        max_dimension: int = MAX_IMAGE_DIMENSION,
        min_dimension: int = MIN_IMAGE_DIMENSION,
        max_pixels: int = MAX_IMAGE_PIXELS,
    ):
        self.max_image_size = max_image_size
        self.max_document_size = max_document_size
        self.max_dimension = max_dimension
        self.min_dimension = min_dimension
        self.max_pixels = max_pixels

    def validate_image(
        self,
        file_data: bytes,
        content_type: str,
        filename: str,
    ) -> ValidationResult:
        """
        Validate an image file for vision processing.

        Args:
            file_data: Raw file bytes
            content_type: Declared MIME type
            filename: Original filename

        Returns:
            ValidationResult with status and any errors
        """
        warnings: list[str] = []

        # 1. Check content type is allowed
        if content_type not in ALLOWED_IMAGE_TYPES:
            return ValidationResult(
                valid=False,
                error=f"Unsupported image type: {content_type}. Allowed: {', '.join(sorted(ALLOWED_IMAGE_TYPES))}"
            )

        # 2. Check file size
        file_size = len(file_data)
        if file_size > self.max_image_size:
            size_mb = file_size / (1024 * 1024)
            max_mb = self.max_image_size / (1024 * 1024)
            return ValidationResult(
                valid=False,
                error=f"Image too large: {size_mb:.1f}MB (maximum {max_mb:.0f}MB)"
            )

        if file_size < 100:
            return ValidationResult(
                valid=False,
                error="Image file too small to be valid"
            )

        # 3. Verify magic bytes match content type
        if not self._verify_magic_bytes(file_data, content_type):
            return ValidationResult(
                valid=False,
                error="File content does not match declared type (possible file spoofing)"
            )

        # 4. Check image dimensions using Pillow
        try:
            with Image.open(io.BytesIO(file_data)) as img:
                width, height = img.size

                # Check max dimensions
                if width > self.max_dimension or height > self.max_dimension:
                    return ValidationResult(
                        valid=False,
                        error=f"Image dimensions too large: {width}x{height} (maximum {self.max_dimension}x{self.max_dimension})"
                    )

                # Check min dimensions
                if width < self.min_dimension or height < self.min_dimension:
                    return ValidationResult(
                        valid=False,
                        error=f"Image too small: {width}x{height} (minimum {self.min_dimension}x{self.min_dimension})"
                    )

                # Check pixel count (prevent decompression bombs)
                pixel_count = width * height
                if pixel_count > self.max_pixels:
                    return ValidationResult(
                        valid=False,
                        error=f"Image has too many pixels: {pixel_count:,} (maximum {self.max_pixels:,})"
                    )

                # Verify actual format matches
                actual_format = img.format.lower() if img.format else None
                expected_format = content_type.split("/")[1].replace("jpeg", "jpg")
                if actual_format and actual_format.replace("jpeg", "jpg") != expected_format:
                    warnings.append(
                        f"Image format ({actual_format}) differs from content type ({content_type})"
                    )

                file_info = {
                    "width": width,
                    "height": height,
                    "pixels": pixel_count,
                    "format": img.format,
                    "mode": img.mode,
                    "size_bytes": file_size,
                }

        except Exception as e:
            logger.warning(f"Failed to validate image: {e}")
            return ValidationResult(
                valid=False,
                error=f"Invalid or corrupted image file: {str(e)}"
            )

        return ValidationResult(
            valid=True,
            warnings=warnings if warnings else None,
            file_info=file_info,
        )

    def validate_document(
        self,
        file_data: bytes,
        content_type: str,
        filename: str,
    ) -> ValidationResult:
        """
        Validate a document file (PDF) for processing.

        Args:
            file_data: Raw file bytes
            content_type: Declared MIME type
            filename: Original filename

        Returns:
            ValidationResult with status and any errors
        """
        # 1. Check content type is allowed
        if content_type not in ALLOWED_DOCUMENT_TYPES:
            return ValidationResult(
                valid=False,
                error=f"Unsupported document type: {content_type}. Allowed: PDF"
            )

        # 2. Check file size
        file_size = len(file_data)
        if file_size > self.max_document_size:
            size_mb = file_size / (1024 * 1024)
            max_mb = self.max_document_size / (1024 * 1024)
            return ValidationResult(
                valid=False,
                error=f"Document too large: {size_mb:.1f}MB (maximum {max_mb:.0f}MB)"
            )

        if file_size < 100:
            return ValidationResult(
                valid=False,
                error="Document file too small to be valid"
            )

        # 3. Verify magic bytes
        if not self._verify_magic_bytes(file_data, content_type):
            return ValidationResult(
                valid=False,
                error="File content does not match declared type (possible file spoofing)"
            )

        # 4. Basic PDF structure validation
        try:
            # Check for basic PDF structure
            if not file_data.startswith(b"%PDF-"):
                return ValidationResult(
                    valid=False,
                    error="Invalid PDF: missing PDF header"
                )

            # Check for EOF marker (last 1KB)
            tail = file_data[-1024:]
            if b"%%EOF" not in tail:
                return ValidationResult(
                    valid=False,
                    error="Invalid PDF: missing EOF marker"
                )

            file_info = {
                "size_bytes": file_size,
                "format": "PDF",
            }

        except Exception as e:
            logger.warning(f"Failed to validate PDF: {e}")
            return ValidationResult(
                valid=False,
                error=f"Invalid or corrupted PDF file: {str(e)}"
            )

        return ValidationResult(
            valid=True,
            file_info=file_info,
        )

    def validate_file(
        self,
        file_data: bytes,
        content_type: str,
        filename: str,
    ) -> ValidationResult:
        """
        Validate any file based on its content type.

        Args:
            file_data: Raw file bytes
            content_type: Declared MIME type
            filename: Original filename

        Returns:
            ValidationResult with status and any errors
        """
        if content_type in ALLOWED_IMAGE_TYPES:
            return self.validate_image(file_data, content_type, filename)
        elif content_type in ALLOWED_DOCUMENT_TYPES:
            return self.validate_document(file_data, content_type, filename)
        else:
            return ValidationResult(
                valid=False,
                error=f"Unsupported file type: {content_type}"
            )

    def _verify_magic_bytes(self, file_data: bytes, content_type: str) -> bool:
        """Verify file magic bytes match the declared content type."""
        expected_magics = MAGIC_BYTES.get(content_type)
        if not expected_magics:
            # If we don't have magic bytes for this type, skip check
            return True

        for magic in expected_magics:
            if file_data.startswith(magic):
                # Special handling for WebP - need to verify "WEBP" signature
                if content_type == "image/webp":
                    if len(file_data) >= 12:
                        return file_data[8:12] == b"WEBP"
                    return False
                return True

        return False


@lru_cache(maxsize=1)
def get_file_validator() -> FileValidator:
    """Get or create the file validator singleton."""
    return FileValidator()
