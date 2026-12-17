from functools import lru_cache
from typing import Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    app_name: str = "content-intelligence"
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/content_intelligence"
    api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    openai_model: Optional[str] = None
    openai_classification_model: Optional[str] = None
    x_bearer_token: Optional[str] = None
    github_token: Optional[str] = None
    resend_api_key: Optional[str] = None
    email_from: Optional[str] = None
    email_to: Optional[str] = None
    news_api_key: Optional[str] = None
    timezone: str = "Asia/Kolkata"
    briefing_time: str = "19:00"
    enable_x: bool = True
    enable_linkedin: bool = False
    enable_rss: bool = True
    enable_hackernews: bool = True
    enable_github: bool = True
    enable_news: bool = False
    log_level: str = "INFO"
    http_timeout_seconds: float = Field(default=15.0, gt=0, le=120)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Unknown timezone: {value}") from exc
        return value

    @field_validator("briefing_time")
    @classmethod
    def validate_briefing_time(cls, value: str) -> str:
        try:
            hour, minute = value.split(":", maxsplit=1)
            if not (0 <= int(hour) <= 23 and 0 <= int(minute) <= 59):
                raise ValueError
        except ValueError as exc:
            raise ValueError("briefing_time must use 24-hour HH:MM format") from exc
        return value

    def missing_optional_credentials(self) -> list[str]:
        """Return enabled integrations whose credentials are not configured."""
        missing = []
        if self.enable_x and not self.x_bearer_token:
            missing.append("X (X_BEARER_TOKEN)")
        if self.enable_github and not self.github_token:
            missing.append("GitHub token (public API remains available with lower limits)")
        if not self.openai_api_key:
            missing.append("OpenAI (OPENAI_API_KEY)")
        if self.enable_news and not self.news_api_key:
            missing.append("news search (NEWS_API_KEY)")
        if not self.resend_api_key:
            missing.append("email delivery (RESEND_API_KEY)")
        return missing


@lru_cache
def get_settings() -> Settings:
    return Settings()
