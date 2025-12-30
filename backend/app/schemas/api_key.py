"""
API key schemas for request/response validation.
"""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

# =============================================================================
# Available Scopes
# =============================================================================

AVAILABLE_SCOPES: dict[str, str] = {
    "query": "Execute natural language queries",
    "export": "Export query results",
    "layers:read": "List and read layer metadata",
    "layers:write": "Upload and manage custom layers",
    "saved_queries:read": "Access saved queries",
    "saved_queries:write": "Create and modify saved queries",
}

DEFAULT_SCOPES: list[str] = ["query", "export", "layers:read"]
PRO_SCOPES: list[str] = ["query", "export", "layers:read", "layers:write", "saved_queries:read", "saved_queries:write"]


# =============================================================================
# Request Schemas
# =============================================================================

class CreateAPIKeyRequest(BaseModel):
    """Request to create a new API key."""
    name: str = Field(..., min_length=1, max_length=100)
    scopes: list[str] = Field(
        default=DEFAULT_SCOPES,
        min_length=1,  # At least one scope required
        description="Permissions for this key (at least one required)"
    )
    expires_in_days: int | None = Field(
        None,
        ge=1,
        le=365,
        description="Days until expiration (None = never)"
    )


class UpdateAPIKeyRequest(BaseModel):
    """Request to update an API key."""
    name: str | None = Field(None, min_length=1, max_length=100)
    is_active: bool | None = None


# =============================================================================
# Response Schemas
# =============================================================================

class APIKeyResponse(BaseModel):
    """API key details (without the actual key)."""
    id: UUID
    name: str
    key_prefix: str  # "geonl_ab" for display
    scopes: list[str]
    rate_limit_per_minute: int
    is_active: bool
    last_used_at: datetime | None
    expires_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class APIKeyCreatedResponse(BaseModel):
    """Response when creating a new key (includes the full key ONCE)."""
    id: UUID
    name: str
    key: str  # Full key - shown only once!
    key_prefix: str
    scopes: list[str]
    rate_limit_per_minute: int
    expires_at: datetime | None
    created_at: datetime
    warning: str = "Save this key now. It cannot be retrieved again."


class APIKeyListResponse(BaseModel):
    """List of API keys."""
    keys: list[APIKeyResponse]
    total: int


# =============================================================================
# Usage Schemas
# =============================================================================

class UsageSummary(BaseModel):
    """Usage summary for a time period."""
    total_requests: int
    total_errors: int
    total_tokens: int
    requests_by_endpoint: dict[str, int]
    requests_by_day: list[dict]  # [{date, count}, ...]


class APIKeyUsageResponse(BaseModel):
    """Usage statistics for an API key."""
    api_key_id: UUID
    api_key_name: str
    period_start: datetime
    period_end: datetime
    summary: UsageSummary
