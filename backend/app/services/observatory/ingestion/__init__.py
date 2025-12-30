"""
Observatory data ingestion pipeline.

Provides base classes and implementations for ingesting external
geospatial datasets into the observatory.
"""
from app.services.observatory.ingestion.base import (
    BaseIngestion,
    IngestionError,
    ValidationError,
)

__all__ = [
    "BaseIngestion",
    "IngestionError",
    "ValidationError",
]
