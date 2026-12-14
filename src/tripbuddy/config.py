"""Centralized runtime configuration for TripBuddy."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables (never hardcoded)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Google Cloud / Vertex AI
    google_cloud_project: str | None = Field(default=None, alias="GOOGLE_CLOUD_PROJECT")
    google_cloud_location: str = Field(default="us-central1", alias="GOOGLE_CLOUD_LOCATION")
    use_vertexai: bool = Field(default=False, alias="GOOGLE_GENAI_USE_VERTEXAI")

    # Strategic model routing
    fast_model: str = Field(default="gemini-2.5-flash", alias="TRIPBUDDY_FAST_MODEL")
    reasoning_model: str = Field(default="gemini-2.5-pro", alias="TRIPBUDDY_REASONING_MODEL")

    # Persistent session & memory storage
    session_db_url: str = Field(
        default="sqlite+aiosqlite:///./data/tripbuddy_sessions.db",
        alias="TRIPBUDDY_SESSION_DB_URL",
    )
    memory_db_path: Path = Field(
        default=Path("./data/tripbuddy_memory.db"),
        alias="TRIPBUDDY_MEMORY_DB_PATH",
    )

    # Context compaction settings
    compaction_interval: int = Field(default=4, alias="TRIPBUDDY_COMPACTION_INTERVAL")
    compaction_overlap_size: int = Field(default=1, alias="TRIPBUDDY_COMPACTION_OVERLAP_SIZE")
    max_history_tokens: int = Field(default=6000, alias="TRIPBUDDY_MAX_HISTORY_TOKENS")

    # Security & Cloud integrations
    use_secret_manager: bool = Field(default=False, alias="TRIPBUDDY_USE_SECRET_MANAGER")
    use_cloud_dlp: bool = Field(default=False, alias="TRIPBUDDY_USE_CLOUD_DLP")
    otel_exporter: Literal["console", "otlp", "gcp", "none"] = Field(
        default="console", alias="TRIPBUDDY_OTEL_EXPORTER"
    )
    otlp_endpoint: str | None = Field(default=None, alias="OTEL_EXPORTER_OTLP_ENDPOINT")

    # Guardrails & Human-in-the-Loop thresholds
    hitl_confirmation_threshold_usd: float = Field(
        default=250.0, alias="TRIPBUDDY_HITL_CONFIRMATION_THRESHOLD_USD"
    )
    max_trip_budget_usd: float = Field(default=15000.0, alias="TRIPBUDDY_MAX_TRIP_BUDGET_USD")
    log_level: str = Field(default="INFO", alias="TRIPBUDDY_LOG_LEVEL")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
