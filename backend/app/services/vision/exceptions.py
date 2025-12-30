"""
Custom exceptions for the vision module.
"""


class VisionError(Exception):
    """Base exception for all vision-related errors."""

    pass


class FileValidationError(VisionError):
    """Raised when file validation fails."""

    def __init__(self, message: str, field: str | None = None):
        super().__init__(message)
        self.field = field


class ImageAnalysisError(VisionError):
    """Raised when image analysis fails."""

    pass


class DocumentProcessingError(VisionError):
    """Raised when document processing fails."""

    pass


class AddressExtractionError(VisionError):
    """Raised when address extraction fails."""

    pass


class GeocodingError(VisionError):
    """Raised when geocoding fails."""

    pass


class MapInterpretationError(VisionError):
    """Raised when map interpretation fails."""

    pass


class RateLimitExceededError(VisionError):
    """Raised when rate limit is exceeded."""

    pass
