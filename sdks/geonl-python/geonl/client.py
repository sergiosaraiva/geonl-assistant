"""
GeoNL SDK Client
"""
from typing import Any

import httpx

from geonl.exceptions import (
    AuthenticationError,
    GeoNLError,
    NotFoundError,
    RateLimitError,
    ValidationError,
)
from geonl.models import (
    ExportFormat,
    Layer,
    QueryResult,
    Template,
    TemplateExecution,
    TemplateSummary,
    UsageSummary,
)


class GeoNLClient:
    """
    Client for the GeoNL API.

    Example:
        >>> client = GeoNLClient(api_key="geonl_...")
        >>> result = client.query("Find all parks in Seattle")
        >>> print(f"Found {result.result_count} parks")
    """

    DEFAULT_BASE_URL = "https://api.geonl.io"
    DEFAULT_TIMEOUT = 60.0

    def __init__(
        self,
        api_key: str,
        base_url: str | None = None,
        timeout: float | None = None,
    ):
        """
        Initialize the GeoNL client.

        Args:
            api_key: Your GeoNL API key (starts with "geonl_")
            base_url: Optional custom API base URL
            timeout: Request timeout in seconds (default: 60)
        """
        if not api_key or not api_key.startswith("geonl_"):
            raise AuthenticationError("Invalid API key format. Key must start with 'geonl_'")

        self._api_key = api_key
        self._base_url = base_url or self.DEFAULT_BASE_URL
        self._timeout = timeout or self.DEFAULT_TIMEOUT
        self._client = httpx.Client(
            base_url=self._base_url,
            timeout=self._timeout,
            headers={
                "X-API-Key": self._api_key,
                "Content-Type": "application/json",
                "User-Agent": "geonl-python/0.1.0",
            },
        )

    def __enter__(self) -> "GeoNLClient":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def close(self) -> None:
        """Close the HTTP client."""
        self._client.close()

    def _handle_response(self, response: httpx.Response) -> dict[str, Any]:
        """Handle API response and raise appropriate exceptions."""
        if response.status_code == 401:
            raise AuthenticationError("Invalid or expired API key")

        if response.status_code == 403:
            data = response.json()
            raise AuthenticationError(
                data.get("detail", "Access denied"),
                code="FORBIDDEN",
            )

        if response.status_code == 404:
            raise NotFoundError("Resource not found")

        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After")
            limit = response.headers.get("X-RateLimit-Limit")
            remaining = response.headers.get("X-RateLimit-Remaining")

            raise RateLimitError(
                "Rate limit exceeded",
                retry_after=int(retry_after) if retry_after else None,
                limit=int(limit) if limit else None,
                remaining=int(remaining) if remaining else None,
            )

        if response.status_code >= 400:
            try:
                data = response.json()
                error = data.get("error", {})
                message = error.get("message", f"HTTP {response.status_code}")
                code = error.get("code", "UNKNOWN")
                details = error.get("details")

                if response.status_code == 400:
                    raise ValidationError(message, code=code, details=details)
                raise GeoNLError(message, code=code, details=details)
            except (ValueError, KeyError):
                raise GeoNLError(f"HTTP {response.status_code}")

        return response.json()

    # =========================================================================
    # Query Methods
    # =========================================================================

    def query(
        self,
        query: str,
        session_id: str | None = None,
    ) -> QueryResult:
        """
        Execute a natural language GIS query.

        Args:
            query: Natural language query (e.g., "Find restaurants near Central Park")
            session_id: Optional session ID for context continuity

        Returns:
            QueryResult with geojson, explanation, and suggestions

        Example:
            >>> result = client.query("Show hospitals within 5km of downtown")
            >>> for feature in result.features:
            ...     print(feature["properties"]["name"])
        """
        payload: dict[str, Any] = {"query": query}
        if session_id:
            payload["session_id"] = session_id

        response = self._client.post("/api/v1/query", json=payload)
        data = self._handle_response(response)

        return QueryResult.model_validate(data)

    # =========================================================================
    # Layer Methods
    # =========================================================================

    def list_layers(self) -> list[Layer]:
        """
        List available data layers.

        Returns:
            List of Layer objects with metadata
        """
        response = self._client.get("/api/v1/layers")
        data = self._handle_response(response)
        return [Layer.model_validate(layer) for layer in data]

    def get_layer(self, layer_id: str) -> Layer:
        """
        Get details about a specific layer.

        Args:
            layer_id: The layer ID or name

        Returns:
            Layer object with full metadata
        """
        response = self._client.get(f"/api/v1/layers/{layer_id}")
        data = self._handle_response(response)
        return Layer.model_validate(data)

    # =========================================================================
    # Template Methods
    # =========================================================================

    def list_templates(
        self,
        category: str | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[TemplateSummary], int]:
        """
        List available analysis templates.

        Args:
            category: Filter by category
            search: Search term
            limit: Maximum results
            offset: Number to skip

        Returns:
            Tuple of (templates list, total count)
        """
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if category:
            params["category"] = category
        if search:
            params["search"] = search

        response = self._client.get("/api/v1/templates", params=params)
        data = self._handle_response(response)

        templates = [TemplateSummary.model_validate(t) for t in data["templates"]]
        return templates, data["total"]

    def get_template(self, slug: str) -> Template:
        """
        Get a template by slug.

        Args:
            slug: Template slug identifier

        Returns:
            Template with full definition
        """
        response = self._client.get(f"/api/v1/templates/{slug}")
        data = self._handle_response(response)
        return Template.model_validate(data)

    def execute_template(
        self,
        slug: str,
        inputs: dict[str, Any],
    ) -> TemplateExecution:
        """
        Execute a template with the provided inputs.

        Args:
            slug: Template slug
            inputs: Dictionary of input values for each step

        Returns:
            TemplateExecution record
        """
        payload = {
            "template_slug": slug,
            "inputs": inputs,
        }

        response = self._client.post("/api/v1/templates/execute", json=payload)
        data = self._handle_response(response)
        return TemplateExecution.model_validate(data)

    def get_execution(self, execution_id: str) -> TemplateExecution:
        """
        Get the status of a template execution.

        Args:
            execution_id: The execution ID

        Returns:
            TemplateExecution with current status
        """
        response = self._client.get(f"/api/v1/templates/executions/{execution_id}")
        data = self._handle_response(response)
        return TemplateExecution.model_validate(data)

    # =========================================================================
    # Export Methods
    # =========================================================================

    def export(
        self,
        geojson: dict[str, Any],
        format: ExportFormat = ExportFormat.GEOJSON,
    ) -> bytes:
        """
        Export GeoJSON data to various formats.

        Args:
            geojson: GeoJSON FeatureCollection to export
            format: Target format (geojson, shapefile, csv, kml)

        Returns:
            Exported data as bytes
        """
        payload = {
            "geojson": geojson,
            "format": format.value,
        }

        response = self._client.post("/api/v1/export", json=payload)

        if response.status_code >= 400:
            self._handle_response(response)

        return response.content

    # =========================================================================
    # Usage Methods
    # =========================================================================

    def get_usage(self, days: int = 30) -> UsageSummary:
        """
        Get API usage statistics.

        Args:
            days: Number of days to include (1-90)

        Returns:
            UsageSummary with request counts and breakdowns
        """
        response = self._client.get("/api/v1/developer/usage", params={"days": days})
        data = self._handle_response(response)
        return UsageSummary.model_validate(data["summary"])


class AsyncGeoNLClient:
    """
    Async client for the GeoNL API.

    Example:
        >>> async with AsyncGeoNLClient(api_key="geonl_...") as client:
        ...     result = await client.query("Find all parks")
    """

    DEFAULT_BASE_URL = "https://api.geonl.io"
    DEFAULT_TIMEOUT = 60.0

    def __init__(
        self,
        api_key: str,
        base_url: str | None = None,
        timeout: float | None = None,
    ):
        """Initialize the async GeoNL client."""
        if not api_key or not api_key.startswith("geonl_"):
            raise AuthenticationError("Invalid API key format. Key must start with 'geonl_'")

        self._api_key = api_key
        self._base_url = base_url or self.DEFAULT_BASE_URL
        self._timeout = timeout or self.DEFAULT_TIMEOUT
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            timeout=self._timeout,
            headers={
                "X-API-Key": self._api_key,
                "Content-Type": "application/json",
                "User-Agent": "geonl-python/0.1.0",
            },
        )

    async def __aenter__(self) -> "AsyncGeoNLClient":
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()

    async def close(self) -> None:
        """Close the HTTP client."""
        await self._client.aclose()

    def _handle_response(self, response: httpx.Response) -> dict[str, Any]:
        """Handle API response (same as sync version)."""
        if response.status_code == 401:
            raise AuthenticationError("Invalid or expired API key")

        if response.status_code == 403:
            data = response.json()
            raise AuthenticationError(
                data.get("detail", "Access denied"),
                code="FORBIDDEN",
            )

        if response.status_code == 404:
            raise NotFoundError("Resource not found")

        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After")
            limit = response.headers.get("X-RateLimit-Limit")
            remaining = response.headers.get("X-RateLimit-Remaining")

            raise RateLimitError(
                "Rate limit exceeded",
                retry_after=int(retry_after) if retry_after else None,
                limit=int(limit) if limit else None,
                remaining=int(remaining) if remaining else None,
            )

        if response.status_code >= 400:
            try:
                data = response.json()
                error = data.get("error", {})
                message = error.get("message", f"HTTP {response.status_code}")
                code = error.get("code", "UNKNOWN")
                details = error.get("details")

                if response.status_code == 400:
                    raise ValidationError(message, code=code, details=details)
                raise GeoNLError(message, code=code, details=details)
            except (ValueError, KeyError):
                raise GeoNLError(f"HTTP {response.status_code}")

        return response.json()

    async def query(
        self,
        query: str,
        session_id: str | None = None,
    ) -> QueryResult:
        """Execute a natural language GIS query (async)."""
        payload: dict[str, Any] = {"query": query}
        if session_id:
            payload["session_id"] = session_id

        response = await self._client.post("/api/v1/query", json=payload)
        data = self._handle_response(response)

        return QueryResult.model_validate(data)

    async def list_layers(self) -> list[Layer]:
        """List available data layers (async)."""
        response = await self._client.get("/api/v1/layers")
        data = self._handle_response(response)
        return [Layer.model_validate(layer) for layer in data]

    async def get_layer(self, layer_id: str) -> Layer:
        """Get details about a specific layer (async)."""
        response = await self._client.get(f"/api/v1/layers/{layer_id}")
        data = self._handle_response(response)
        return Layer.model_validate(data)

    async def list_templates(
        self,
        category: str | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[TemplateSummary], int]:
        """List available analysis templates (async)."""
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if category:
            params["category"] = category
        if search:
            params["search"] = search

        response = await self._client.get("/api/v1/templates", params=params)
        data = self._handle_response(response)

        templates = [TemplateSummary.model_validate(t) for t in data["templates"]]
        return templates, data["total"]

    async def get_template(self, slug: str) -> Template:
        """Get a template by slug (async)."""
        response = await self._client.get(f"/api/v1/templates/{slug}")
        data = self._handle_response(response)
        return Template.model_validate(data)

    async def execute_template(
        self,
        slug: str,
        inputs: dict[str, Any],
    ) -> TemplateExecution:
        """Execute a template with the provided inputs (async)."""
        payload = {
            "template_slug": slug,
            "inputs": inputs,
        }

        response = await self._client.post("/api/v1/templates/execute", json=payload)
        data = self._handle_response(response)
        return TemplateExecution.model_validate(data)

    async def get_execution(self, execution_id: str) -> TemplateExecution:
        """Get the status of a template execution (async)."""
        response = await self._client.get(f"/api/v1/templates/executions/{execution_id}")
        data = self._handle_response(response)
        return TemplateExecution.model_validate(data)

    async def export(
        self,
        geojson: dict[str, Any],
        format: ExportFormat = ExportFormat.GEOJSON,
    ) -> bytes:
        """Export GeoJSON data to various formats (async)."""
        payload = {
            "geojson": geojson,
            "format": format.value,
        }

        response = await self._client.post("/api/v1/export", json=payload)

        if response.status_code >= 400:
            self._handle_response(response)

        return response.content

    async def get_usage(self, days: int = 30) -> UsageSummary:
        """Get API usage statistics (async)."""
        response = await self._client.get("/api/v1/developer/usage", params={"days": days})
        data = self._handle_response(response)
        return UsageSummary.model_validate(data["summary"])
