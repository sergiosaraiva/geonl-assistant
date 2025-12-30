"""
Saved query schemas - Request/Response models for saved queries and sharing.
"""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

# =============================================================================
# Request Schemas
# =============================================================================


class SaveQueryRequest(BaseModel):
    """Request to save a query."""

    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = Field(None, max_length=1000)
    natural_query: str = Field(..., min_length=1)
    query_intent: dict  # Parsed QueryIntent JSON
    tags: list[str] = Field(default_factory=list, max_length=10)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Parks near Central Park",
                "description": "Find all parks within 1km of Central Park",
                "natural_query": "Find parks within 1km of Central Park",
                "query_intent": {
                    "action": "select",
                    "target_layer": "geo_parks",
                    "columns": ["*"],
                    "spatial_relation": {
                        "predicate": "dwithin",
                        "reference_layer": "geo_parks",
                        "reference_filter": {
                            "column": "name",
                            "operator": "ILIKE",
                            "value": "%Central Park%",
                        },
                        "distance_meters": 1000,
                    },
                    "limit": 100,
                },
                "tags": ["parks", "spatial"],
            }
        }
    )


class UpdateSavedQueryRequest(BaseModel):
    """Request to update a saved query."""

    name: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = Field(None, max_length=1000)
    tags: list[str] | None = Field(None, max_length=10)


class RunSavedQueryRequest(BaseModel):
    """Request to run a saved query with optional parameter overrides."""

    parameter_overrides: dict | None = None  # Override filter values


# =============================================================================
# Response Schemas
# =============================================================================


class SavedQueryResponse(BaseModel):
    """Saved query details."""

    id: UUID
    name: str
    description: str | None
    natural_query: str
    query_intent: dict
    is_public: bool
    share_url: str | None  # Full URL if shared
    tags: list[str]
    run_count: int
    last_run_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SavedQueryListResponse(BaseModel):
    """Paginated list of saved queries."""

    queries: list[SavedQueryResponse]
    total: int
    page: int
    page_size: int


class ShareQueryResponse(BaseModel):
    """Response after sharing a query."""

    share_url: str
    share_token: UUID


# =============================================================================
# Public Query Schemas
# =============================================================================


class PublicQuerySummary(BaseModel):
    """Public query for gallery view."""

    share_token: UUID
    name: str
    description: str | None
    natural_query: str
    tags: list[str]
    run_count: int
    view_count: int
    author_username: str  # Display name only
    created_at: datetime


class PublicQueryListResponse(BaseModel):
    """Paginated list of public queries."""

    queries: list[PublicQuerySummary]
    total: int
    page: int
    page_size: int
