from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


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
