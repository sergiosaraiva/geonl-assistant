"""
GeoNL SDK Exceptions
"""


class GeoNLError(Exception):
    """Base exception for GeoNL SDK errors."""

    def __init__(self, message: str, code: str | None = None, details: str | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details

    def __str__(self) -> str:
        if self.code:
            return f"[{self.code}] {self.message}"
        return self.message


class AuthenticationError(GeoNLError):
    """Raised when API key is invalid or missing."""

    pass


class RateLimitError(GeoNLError):
    """Raised when rate limit is exceeded."""

    def __init__(
        self,
        message: str,
        retry_after: int | None = None,
        limit: int | None = None,
        remaining: int | None = None,
    ):
        super().__init__(message, code="RATE_LIMIT_EXCEEDED")
        self.retry_after = retry_after
        self.limit = limit
        self.remaining = remaining


class QueryError(GeoNLError):
    """Raised when query execution fails."""

    pass


class ValidationError(GeoNLError):
    """Raised when request validation fails."""

    pass


class NotFoundError(GeoNLError):
    """Raised when a resource is not found."""

    pass
