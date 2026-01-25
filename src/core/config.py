"""Application configuration using Pydantic Settings."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Application
    app_name: str = "StrokeProcessor"
    app_version: str = "0.1.0"
    debug: bool = False

    # API
    api_prefix: str = "/api/v1"
    api_key: str | None = None  # Optional API key for webhook authentication

    # Orthanc PACS
    orthanc_url: str = "http://localhost:8042"
    orthanc_username: str | None = None
    orthanc_password: str | None = None
    orthanc_timeout: int = 30  # seconds

    # Redis (for Celery broker and result backend)
    redis_url: str = "redis://localhost:6379/0"

    # Database
    database_url: str = "postgresql+asyncpg://user:password@localhost:5432/stroke_processor"
    database_pool_size: int = 5
    database_max_overflow: int = 10

    # Firebase (for push notifications)
    firebase_credentials_path: str | None = None
    firebase_project_id: str | None = None

    # Processing
    processing_timeout: int = 300  # 5 minutes max per study
    enabled_plugins: list[str] = ["placeholder"]

    # Logging
    log_level: str = "INFO"
    log_format: str = "json"  # "json" or "console"

    # Notifications
    notification_webhook_urls: list[str] = []  # Additional webhook URLs for notifications


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()
