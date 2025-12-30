"""
Application configuration using pydantic-settings.
Loads from environment variables and .env file.
"""
import logging
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Application
    app_name: str = "GeoNL Assistant"
    debug: bool = False
    log_level: str = "INFO"

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/geonl"

    # OpenAI - Required in production
    openai_api_key: str = ""
    openai_model: str = "gpt-4-turbo"

    # Security - These should be set via environment variables
    secret_key: str = "dev-only-change-in-production-32ch"
    nextauth_secret: str = "dev-only-change-in-production-32ch"

    # CORS
    cors_origins: list[str] = ["http://localhost:3000"]

    # Frontend URL (for generating share links)
    frontend_url: str = "http://localhost:3000"

    # Query limits
    max_query_results: int = 1000
    query_timeout_seconds: int = 30
    default_near_distance_meters: int = 1000
    walking_distance_meters: int = 400

    # Rate limiting
    rate_limit_per_minute: int = 30
    rate_limit_burst: int = 10

    # Workflow limits
    max_concurrent_workflows_per_user: int = 3
    max_workflow_history_per_user: int = 100
    workflow_result_max_features: int = 10000
    workflow_retention_days: int = 30  # Days to retain completed workflows

    # Report generation
    report_storage_dir: str = "/tmp/geonl_reports"
    max_reports_per_user: int = 100
    max_report_size_mb: int = 50

    # Vision/Multimodal settings
    vision_max_image_size_mb: int = 10
    vision_max_pdf_size_mb: int = 50
    vision_max_addresses_per_request: int = 500
    vision_geocode_cache_size: int = 10000
    vision_reverse_geocode_cache_size: int = 5000
    vision_max_json_input_kb: int = 64
    vision_rate_limit_analyze: str = "10/minute"
    vision_rate_limit_extract: str = "5/minute"
    vision_rate_limit_map: str = "5/minute"
    vision_rate_limit_landmark: str = "10/minute"

    # SSO encryption - salt for encrypting SSO secrets (client_secret, certificates)
    # If not set, derives from secret_key for per-installation uniqueness
    sso_encryption_salt: str = ""

    @field_validator("openai_api_key")
    @classmethod
    def validate_openai_key(cls, v: str) -> str:
        """Validate OpenAI API key is set."""
        if not v or len(v) < 20:
            logger.warning("OpenAI API key not set or invalid - LLM features will fail")
        return v

    @field_validator("secret_key", "nextauth_secret")
    @classmethod
    def validate_secrets(cls, v: str) -> str:
        """Warn if using default secrets."""
        if "dev-only" in v or "change-me" in v:
            logger.warning(
                "Using default secret key - SET SECRET_KEY and NEXTAUTH_SECRET "
                "environment variables in production!"
            )
        if len(v) < 32:
            raise ValueError("Secret keys must be at least 32 characters")
        return v

    @property
    def sync_database_url(self) -> str:
        """Return synchronous database URL (for Alembic)."""
        return self.database_url.replace("+asyncpg", "")

    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return not self.debug


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()
