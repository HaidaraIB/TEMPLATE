"""Typed application settings, loaded from environment variables / `.env`."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

from bot.models.enums import Language


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )

    bot_token: str
    owner_id: int
    errors_channel: int | None = None

    database_url: str = "sqlite+aiosqlite:///data/bot.db"
    jobs_database_url: str = "sqlite:///data/jobs.sqlite3"
    data_dir: Path = Path("data")

    default_language: Language = Language.ARABIC
    log_level: str = "INFO"

    api_id: int | None = None
    api_hash: str | None = None

    @property
    def mtproto_enabled(self) -> bool:
        return bool(self.api_id and self.api_hash)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # required fields come from the environment
