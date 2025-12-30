"""
Vision Services Module - Multimodal Input Analysis.

This module provides GPT-4 Vision integration for:
- Image analysis (satellite, photos, maps)
- PDF document processing and address extraction
- Landmark detection and geolocation
- Map image to GeoJSON conversion
"""

from app.services.vision.address_extractor import (
    AddressComponents,
    AddressExtractionResult,
    AddressExtractor,
    ExtractedAddress,
    get_address_extractor,
)
from app.services.vision.document_processor import (
    DocumentProcessingResult,
    DocumentProcessor,
    ExtractedImage,
    PageContent,
    get_document_processor,
)
from app.services.vision.exceptions import (
    AddressExtractionError,
    DocumentProcessingError,
    FileValidationError,
    GeocodingError,
    ImageAnalysisError,
    MapInterpretationError,
    RateLimitExceededError,
    VisionError,
)
from app.services.vision.geocoder import (
    Geocoder,
    GeocodingResult,
    ReverseGeocodingResult,
    get_geocoder,
)
from app.services.vision.image_analyzer import (
    ImageAnalyzer,
    get_image_analyzer,
)
from app.services.vision.validators import (
    FileValidator,
    ValidationResult,
    get_file_validator,
)

__all__ = [
    # Exceptions
    "VisionError",
    "FileValidationError",
    "ImageAnalysisError",
    "DocumentProcessingError",
    "AddressExtractionError",
    "GeocodingError",
    "MapInterpretationError",
    "RateLimitExceededError",
    # Validators
    "FileValidator",
    "ValidationResult",
    "get_file_validator",
    # Image Analyzer
    "ImageAnalyzer",
    "get_image_analyzer",
    # Document Processor
    "DocumentProcessor",
    "DocumentProcessingResult",
    "PageContent",
    "ExtractedImage",
    "get_document_processor",
    # Address Extractor
    "AddressExtractor",
    "AddressExtractionResult",
    "ExtractedAddress",
    "AddressComponents",
    "get_address_extractor",
    # Geocoder
    "Geocoder",
    "GeocodingResult",
    "ReverseGeocodingResult",
    "get_geocoder",
]
