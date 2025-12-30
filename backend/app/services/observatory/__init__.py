"""
Observatory services for the Geospatial Data Observatory.

This module provides services for:
- Catalog management (listing, searching, filtering datasets)
- Data querying (preview, spatial queries on observatory tables)
- Data ingestion (loading external datasets into PostGIS)
"""
from app.services.observatory.catalog_service import (
    CatalogService,
    CatalogServiceError,
    DatasetNotFoundError,
    TierAccessDeniedError,
    MaxDatasetsExceededError,
    get_catalog_service,
)
from app.services.observatory.data_service import (
    DataService,
    DataServiceError,
    get_data_service,
)

__all__ = [
    # Catalog service
    "CatalogService",
    "CatalogServiceError",
    "DatasetNotFoundError",
    "TierAccessDeniedError",
    "MaxDatasetsExceededError",
    "get_catalog_service",
    # Data service
    "DataService",
    "DataServiceError",
    "get_data_service",
]
