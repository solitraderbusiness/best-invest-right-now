"""Central configuration loaded from environment variables."""

from __future__ import annotations

from enum import Enum
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AlertSensitivity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- OpenAI ---
    openai_api_key: str = ""
    openai_model: str = "gpt-4o"

    # --- Telegram Bot (notifications + admin) ---
    telegram_bot_token: str = ""
    telegram_admin_chat_id: str = ""

    # --- Telegram Client (channel monitoring) ---
    telegram_api_id: int = 0
    telegram_api_hash: str = ""
    telegram_phone: str = ""

    # --- Twitter/X ---
    twitter_bearer_token: str = ""

    # --- Alert sensitivity ---
    alert_sensitivity: AlertSensitivity = AlertSensitivity.MEDIUM

    # --- Scan intervals (minutes) ---
    scan_interval_twitter: int = 5
    scan_interval_telegram: int = 3
    scan_interval_news: int = 10
    scan_interval_rss: int = 15

    # --- Database ---
    database_url: str = Field(
        default="sqlite+aiosqlite:///data/intel.db",
    )

    # --- Logging ---
    log_level: str = "INFO"

    # --- Paths ---
    data_dir: Path = Path("data")

    def is_twitter_configured(self) -> bool:
        return bool(self.twitter_bearer_token)

    def is_telegram_client_configured(self) -> bool:
        return bool(self.telegram_api_id and self.telegram_api_hash and self.telegram_phone)

    def is_telegram_bot_configured(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_admin_chat_id)

    def is_openai_configured(self) -> bool:
        return bool(self.openai_api_key)


def load_settings() -> Settings:
    """Load and return application settings."""
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    return settings
