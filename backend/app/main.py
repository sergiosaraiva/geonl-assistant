"""
GeoNL Assistant - FastAPI Application Entry Point

Natural language GIS query application that converts plain English
to PostGIS SQL queries and returns results as GeoJSON.
"""
import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.api.routes import admin, analytics, audit, auth, collaboration_ws, developer, export, health, layers, observatory, operation, publishing, query, reports, saved_queries, sharing, sso, templates, vision, workflow, workspaces
from app.core.config import settings
from app.core.database import close_db, init_db
from app.core.tracing import (
    CorrelationIdFilter,
    CorrelationIdMiddleware,
    get_correlation_id,
)
from app.services.websocket_manager import init_websocket_manager, shutdown_websocket_manager
from app.services.collaboration.websocket_manager import (
    init_collaboration_ws_manager,
    shutdown_collaboration_ws_manager,
)

# Rate limiter - uses client IP for identification
limiter = Limiter(key_func=get_remote_address)


def setup_logging() -> None:
    """Configure application logging with correlation ID support."""
    # Base format includes correlation ID
    log_format = "%(asctime)s [%(correlation_id)s] %(name)s - %(levelname)s - %(message)s"
    if settings.is_production:
        # JSON-like format for production log aggregation
        log_format = '{"time":"%(asctime)s","correlation_id":"%(correlation_id)s","logger":"%(name)s","level":"%(levelname)s","message":"%(message)s"}'

    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper()),
        format=log_format,
        stream=sys.stdout,
    )

    # Add correlation ID filter to root logger
    root_logger = logging.getLogger()
    correlation_filter = CorrelationIdFilter()
    for handler in root_logger.handlers:
        handler.addFilter(correlation_filter)

    # Reduce noise from third-party libraries
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)


logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown events."""
    # Startup
    setup_logging()
    logger.info(f"Starting {settings.app_name}...")
    logger.info(f"Debug mode: {settings.debug}")

    await init_db()
    logger.info("Database initialized")

    # Start WebSocket manager cleanup task
    await init_websocket_manager()
    logger.info("WebSocket manager initialized")

    # Start collaboration WebSocket manager
    await init_collaboration_ws_manager()
    logger.info("Collaboration WebSocket manager initialized")

    yield

    # Shutdown
    logger.info("Shutting down...")

    # Stop WebSocket manager cleanup task
    await shutdown_websocket_manager()
    logger.info("WebSocket manager stopped")

    # Stop collaboration WebSocket manager
    await shutdown_collaboration_ws_manager()
    logger.info("Collaboration WebSocket manager stopped")

    await close_db()
    logger.info("Shutdown complete")


app = FastAPI(
    title=settings.app_name,
    description="Query geographic databases using natural language",
    version="0.1.0",
    docs_url="/docs" if settings.debug else None,  # Disable in production
    redoc_url="/redoc" if settings.debug else None,
    lifespan=lifespan,
)

# Add rate limiter to app state
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


# Security headers middleware (pure ASGI to avoid event loop issues)
class SecurityHeadersMiddleware:
    """Add security headers to all responses."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.append((b"x-content-type-options", b"nosniff"))
                headers.append((b"x-frame-options", b"DENY"))
                headers.append((b"x-xss-protection", b"1; mode=block"))
                headers.append((b"referrer-policy", b"strict-origin-when-cross-origin"))
                if settings.is_production:
                    headers.append((b"strict-transport-security", b"max-age=31536000; includeSubDomains"))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_wrapper)


# Add security headers middleware
app.add_middleware(SecurityHeadersMiddleware)

# Correlation ID middleware for distributed tracing
app.add_middleware(CorrelationIdMiddleware)


# CORS middleware - restricted for production
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],  # Only needed methods
    allow_headers=["Content-Type", "Authorization", "X-Request-ID", "X-Correlation-ID", "X-API-Key"],
    expose_headers=["X-Correlation-ID"],  # Allow client to read correlation ID
    max_age=600,  # Cache preflight for 10 minutes
)


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle unhandled exceptions without leaking details."""
    correlation_id = get_correlation_id() or "unknown"
    logger.exception(f"Unhandled exception: {type(exc).__name__}")

    # Don't expose internal error details
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred. Please try again.",
                "correlation_id": correlation_id,
            },
        },
    )


# Include routers
app.include_router(health.router, tags=["Health"])
app.include_router(auth.router, prefix="/api/v1/auth", tags=["Auth"])
app.include_router(layers.router, prefix="/api/v1", tags=["Layers"])
app.include_router(query.router, prefix="/api/v1", tags=["Query"])
app.include_router(operation.router, prefix="/api/v1", tags=["Operations"])
app.include_router(export.router, prefix="/api/v1", tags=["Export"])
app.include_router(saved_queries.router, prefix="/api/v1/queries", tags=["Saved Queries"])
app.include_router(developer.router, prefix="/api/v1/developer", tags=["Developer"])
app.include_router(workflow.router, prefix="/api/v1", tags=["Workflow"])
app.include_router(admin.router, prefix="/api/v1/admin", tags=["Admin"])
app.include_router(observatory.router, prefix="/api/v1", tags=["Observatory"])
app.include_router(analytics.router, prefix="/api/v1", tags=["Analytics"])
app.include_router(workspaces.router, prefix="/api/v1", tags=["Workspaces"])
app.include_router(sharing.router, prefix="/api/v1", tags=["Sharing"])
app.include_router(publishing.router, prefix="/api/v1", tags=["Publishing"])
app.include_router(templates.router, prefix="/api/v1", tags=["Templates"])
app.include_router(vision.router, prefix="/api/v1", tags=["Vision"])
app.include_router(reports.router, prefix="/api/v1", tags=["Reports"])
app.include_router(sso.router, prefix="/api/v1", tags=["SSO"])
app.include_router(audit.router, prefix="/api/v1", tags=["Audit"])
app.include_router(collaboration_ws.router, tags=["Collaboration WebSocket"])


@app.get("/")
async def root():
    """Root endpoint with API info."""
    return {
        "name": settings.app_name,
        "version": "0.1.0",
        "docs": "/docs" if settings.debug else None,
    }


@app.get("/metrics")
async def metrics():
    """
    Prometheus metrics endpoint.

    Returns metrics in Prometheus text format for scraping.
    Includes workflow execution metrics, background task metrics,
    and system health indicators.
    """
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
