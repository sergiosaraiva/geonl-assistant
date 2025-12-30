"""
Distributed Tracing - Correlation IDs for request tracking.

Provides correlation IDs for tracing requests across services and logs.
"""
import logging
import re
import uuid
from contextvars import ContextVar
from typing import Any, Callable

from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send

logger = logging.getLogger(__name__)

# Context variable for correlation ID (thread-safe)
_correlation_id: ContextVar[str | None] = ContextVar("correlation_id", default=None)

# Header names for correlation ID
CORRELATION_ID_HEADER = "X-Correlation-ID"
REQUEST_ID_HEADER = "X-Request-ID"

# Validation pattern for correlation IDs (alphanumeric, dashes, underscores)
CORRELATION_ID_PATTERN = re.compile(r'^[a-zA-Z0-9\-_]{1,100}$')
MAX_CORRELATION_ID_LENGTH = 100


def get_correlation_id() -> str | None:
    """Get the current correlation ID from context."""
    return _correlation_id.get()


def set_correlation_id(correlation_id: str) -> None:
    """Set the correlation ID in context."""
    _correlation_id.set(correlation_id)


def generate_correlation_id() -> str:
    """Generate a new correlation ID."""
    return str(uuid.uuid4())


def validate_correlation_id(correlation_id: str | None) -> str | None:
    """
    Validate correlation ID from untrusted input.

    Args:
        correlation_id: The correlation ID to validate

    Returns:
        The correlation ID if valid, None otherwise
    """
    if not correlation_id:
        return None
    if len(correlation_id) > MAX_CORRELATION_ID_LENGTH:
        return None
    if not CORRELATION_ID_PATTERN.match(correlation_id):
        return None
    return correlation_id


class CorrelationIdMiddleware:
    """
    Pure ASGI middleware to manage correlation IDs for request tracing.

    Uses pure ASGI protocol to avoid event loop issues with BaseHTTPMiddleware.

    - Extracts correlation ID from incoming request header
    - Validates correlation ID from untrusted input
    - Generates new ID if not present or invalid
    - Adds correlation ID to response headers
    - Sets correlation ID in context for logging
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        # Extract headers from scope
        headers = dict(scope.get("headers", []))

        # Get correlation ID from headers (headers are bytes in ASGI)
        correlation_id = validate_correlation_id(
            headers.get(CORRELATION_ID_HEADER.lower().encode(), b"").decode()
        )
        if not correlation_id:
            correlation_id = validate_correlation_id(
                headers.get(REQUEST_ID_HEADER.lower().encode(), b"").decode()
            )
        if not correlation_id:
            correlation_id = generate_correlation_id()

        # Set in context
        set_correlation_id(correlation_id)

        # Wrap send to add correlation ID to response headers
        async def send_wrapper(message: dict) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.append((CORRELATION_ID_HEADER.encode(), correlation_id.encode()))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_wrapper)


class CorrelationIdFilter(logging.Filter):
    """
    Logging filter that adds correlation ID to log records.

    Usage:
        handler = logging.StreamHandler()
        handler.addFilter(CorrelationIdFilter())
        formatter = logging.Formatter(
            '%(asctime)s [%(correlation_id)s] %(levelname)s %(name)s: %(message)s'
        )
        handler.setFormatter(formatter)
    """

    def filter(self, record: logging.LogRecord) -> bool:
        """Add correlation_id attribute to log record."""
        record.correlation_id = get_correlation_id() or "no-correlation-id"
        return True


def configure_logging_with_correlation() -> None:
    """
    Configure root logger to include correlation IDs.

    Call this during app startup to enable correlation ID logging.
    """
    # Add filter to root logger
    root_logger = logging.getLogger()
    correlation_filter = CorrelationIdFilter()

    # Add filter to all existing handlers
    for handler in root_logger.handlers:
        handler.addFilter(correlation_filter)

    # Update formatter to include correlation ID
    formatter = logging.Formatter(
        "%(asctime)s [%(correlation_id)s] %(levelname)s %(name)s: %(message)s"
    )
    for handler in root_logger.handlers:
        handler.setFormatter(formatter)


def with_correlation_id(data: dict[str, Any]) -> dict[str, Any]:
    """
    Add correlation ID to a dictionary (useful for structured logging).

    Args:
        data: Dictionary to add correlation ID to

    Returns:
        Dictionary with correlation_id key added
    """
    correlation_id = get_correlation_id()
    if correlation_id:
        data["correlation_id"] = correlation_id
    return data


def log_with_context(
    logger: logging.Logger,
    level: int,
    message: str,
    **extra: Any,
) -> None:
    """
    Log a message with correlation ID and extra context.

    Args:
        logger: Logger instance
        level: Log level (logging.INFO, etc.)
        message: Log message
        **extra: Additional context to include
    """
    extra_with_correlation = with_correlation_id(extra)
    logger.log(level, message, extra=extra_with_correlation)
