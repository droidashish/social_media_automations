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
    llm_provider: str = "openrouter"
    openrouter_api_key: Optional[str] = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: Optional[str] = None
    openrouter_classification_model: Optional[str] = None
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
    enable_scheduler: bool = False
    enable_x: bool = True
    enable_linkedin: bool = False
    enable_rss: bool = True
    enable_hackernews: bool = True
    enable_github: bool = True
    enable_news: bool = False
    log_level: str = "INFO"
    http_timeout_seconds: float = Field(default=15.0, gt=0, le=120)
    llm_timeout_seconds: float = Field(default=120.0, gt=0, le=300)
    collection_item_limit: int = Field(default=50, gt=0, le=500)
    collection_concurrency: int = Field(default=8, gt=0, le=32)
    llm_batch_size: int = Field(default=10, gt=0, le=50)
    llm_max_candidates: int = Field(default=400, gt=0, le=2000)
    llm_summary_limit: int = Field(default=15, gt=0, le=50)
    llm_input_cost_per_million: Optional[float] = Field(default=None, ge=0)
    llm_output_cost_per_million: Optional[float] = Field(default=None, ge=0)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore",
                                     env_ignore_empty=True)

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

    @field_validator("llm_provider")
    @classmethod
    def validate_llm_provider(cls, value: str) -> str:
        normalized = value.lower()
        if normalized not in {"openrouter", "openai"}:
            raise ValueError("llm_provider must be 'openrouter' or 'openai'")
        return normalized

    @property
    def llm_api_key(self) -> Optional[str]:
        return self.openrouter_api_key if self.llm_provider == "openrouter" else self.openai_api_key

    @property
    def llm_model(self) -> Optional[str]:
        if self.llm_provider == "openrouter":
            return self.openrouter_model or self.openai_model
        return self.openai_model

    @property
    def llm_classification_model(self) -> Optional[str]:
        if self.llm_provider == "openrouter":
            return self.openrouter_classification_model or self.openrouter_model or self.openai_classification_model or self.openai_model
        return self.openai_classification_model or self.openai_model

    @property
    def llm_base_url(self) -> str:
        if self.llm_provider == "openrouter":
            return self.openrouter_base_url
        return "https://api.openai.com/v1"

    def missing_optional_credentials(self) -> list[str]:
        """Return enabled integrations whose credentials are not configured."""
        missing = []
        if self.enable_x and not self.x_bearer_token:
            missing.append("X (X_BEARER_TOKEN)")
        if self.enable_github and not self.github_token:
            missing.append("GitHub token (public API remains available with lower limits)")
        if not self.llm_api_key:
            missing.append(f"{self.llm_provider} LLM (" + ("OPENROUTER_API_KEY" if self.llm_provider == "openrouter" else "OPENAI_API_KEY") + ")")
        if self.enable_news and not self.news_api_key:
            missing.append("news search (NEWS_API_KEY)")
        if not self.resend_api_key:
            missing.append("email delivery (RESEND_API_KEY)")
        return missing


@lru_cache
def get_settings() -> Settings:
    return Settings()
