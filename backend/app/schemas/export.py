"""
Export schemas - Request/Response models for data export.
"""
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class ExportFormat(str, Enum):
    """Supported export formats."""

    GEOJSON = "geojson"
    CSV = "csv"
    SHAPEFILE = "shapefile"
    KML = "kml"


class ExportRequest(BaseModel):
    """Request body for data export."""

    geojson: dict[str, Any] = Field(
        ...,
        description="GeoJSON FeatureCollection to export",
    )
    format: ExportFormat = Field(
        ...,
        description="Output format",
    )
    filename: str = Field(
        default="export",
        min_length=1,
        max_length=100,
        description="Base filename (without extension)",
    )

    @field_validator("geojson")
    @classmethod
    def validate_geojson(cls, v: dict[str, Any]) -> dict[str, Any]:
        """Validate GeoJSON structure."""
        if not isinstance(v, dict):
            raise ValueError("GeoJSON must be an object")

        geojson_type = v.get("type")
        if geojson_type != "FeatureCollection":
            raise ValueError("GeoJSON must be a FeatureCollection")

        features = v.get("features")
        if not isinstance(features, list):
            raise ValueError("FeatureCollection must have a features array")

        return v

    @field_validator("filename")
    @classmethod
    def sanitize_filename(cls, v: str) -> str:
        """Sanitize filename to prevent path traversal and invalid characters."""
        import re

        # Remove path separators and dangerous characters
        sanitized = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", v)
        # Remove leading/trailing dots and spaces
        sanitized = sanitized.strip(". ")
        # Ensure we have something left
        if not sanitized:
            return "export"
        return sanitized


class ExportResponse(BaseModel):
    """Response metadata for successful export."""

    success: bool = True
    format: ExportFormat
    filename: str
    content_type: str
    size_bytes: int
    feature_count: int


# Content type mapping for exports
EXPORT_CONTENT_TYPES: dict[ExportFormat, str] = {
    ExportFormat.GEOJSON: "application/geo+json",
    ExportFormat.CSV: "text/csv",
    ExportFormat.SHAPEFILE: "application/zip",
    ExportFormat.KML: "application/vnd.google-earth.kml+xml",
}

# File extension mapping
EXPORT_EXTENSIONS: dict[ExportFormat, str] = {
    ExportFormat.GEOJSON: ".geojson",
    ExportFormat.CSV: ".csv",
    ExportFormat.SHAPEFILE: ".zip",
    ExportFormat.KML: ".kml",
}
