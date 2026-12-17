from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
from pydantic import BaseModel, ConfigDict, Field, HttpUrl
from tenacity import AsyncRetrying, retry_if_exception, stop_after_attempt, wait_exponential, wait_random


class ContentRecord(BaseModel):
    """Validated, provider-neutral representation of a discovered item."""

    model_config = ConfigDict(extra="forbid")

    source: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    url: HttpUrl
    title: Optional[str] = None
    text: str = ""
    author_name: Optional[str] = None
    author_url: Optional[HttpUrl] = None
    published_at: Optional[datetime] = None
    discovered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    engagement: dict[str, int | float | str] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class Collector(ABC):
    """Common async interface for content source adapters."""

    name: str

    @abstractmethod
    async def collect(self) -> list[ContentRecord]:
        raise NotImplementedError


def _transient_http_error(error: BaseException) -> bool:
    if isinstance(error, (httpx.ConnectError, httpx.ReadTimeout, httpx.ConnectTimeout, httpx.RemoteProtocolError)):
        return True
    return isinstance(error, httpx.HTTPStatusError) and (
        error.response.status_code == 429 or error.response.status_code >= 500
    )


async def request(client: httpx.AsyncClient, method: str, url: str, **kwargs: Any) -> httpx.Response:
    """Retry timeouts, throttling and server errors; fail fast on other 4xx responses."""
    async for attempt in AsyncRetrying(
        retry=retry_if_exception(_transient_http_error),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=8) + wait_random(0, 0.25),
        stop=stop_after_attempt(4),
        reraise=True,
    ):
        with attempt:
            response = await client.request(method, url, **kwargs)
            response.raise_for_status()
            return response
    raise RuntimeError("unreachable retry state")
