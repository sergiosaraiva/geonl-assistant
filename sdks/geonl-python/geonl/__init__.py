"""
GeoNL Python SDK - Natural Language GIS Queries

Query geographic databases using natural language through a simple Python API.

Example:
    >>> from geonl import GeoNLClient
    >>> client = GeoNLClient(api_key="geonl_...")
    >>> result = client.query("Find all restaurants within 1km of Central Park")
    >>> print(result.geojson)
"""

from geonl.client import GeoNLClient
from geonl.exceptions import (
    AuthenticationError,
    GeoNLError,
    QueryError,
    RateLimitError,
    ValidationError,
)
from geonl.models import (
    ExportFormat,
    Layer,
    QueryResult,
    Template,
    TemplateExecution,
)

__version__ = "0.1.0"
__all__ = [
    "GeoNLClient",
    "QueryResult",
    "Layer",
    "Template",
    "TemplateExecution",
    "ExportFormat",
    "GeoNLError",
    "AuthenticationError",
    "RateLimitError",
    "QueryError",
    "ValidationError",
]
