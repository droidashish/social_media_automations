import asyncio
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import feedparser
import httpx
import structlog

from app.collectors.base import Collector, ContentRecord, request
from app.collectors.html_text import plain_text
from app.config import get_settings

logger = structlog.get_logger(__name__)


def _published(entry: Any) -> datetime | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        return datetime(*parsed[:6], tzinfo=timezone.utc)
    raw = entry.get("published") or entry.get("updated")
    if raw:
        try:
            value = parsedate_to_datetime(raw)
            return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
        except (TypeError, ValueError, OverflowError):
            return None
    return None


class RSSCollector(Collector):
    name = "rss"

    def __init__(self, feeds: list[dict[str, str]], client: httpx.AsyncClient | None = None,
                 item_limit: int | None = None) -> None:
        settings = get_settings()
        self.feeds = feeds
        self.client = client or httpx.AsyncClient(timeout=settings.http_timeout_seconds,
                                                  headers={"User-Agent": "ContentIntelligence/0.1 (+RSS reader)"})
        self._owns_client = client is None
        self.item_limit = item_limit or settings.collection_item_limit

    async def close(self) -> None:
        if self._owns_client:
            await self.client.aclose()

    async def _fetch_feed(self, feed: dict[str, str]) -> list[ContentRecord]:
        response = await request(self.client, "GET", feed["url"])
        parsed = feedparser.parse(response.content)
        if parsed.bozo and not parsed.entries:
            raise ValueError(f"Invalid RSS feed {feed.get('name', feed['url'])}: {parsed.bozo_exception}")
        results = []
        for entry in parsed.entries[:self.item_limit]:
            link = entry.get("link")
            if not link:
                continue
            entry_id = str(entry.get("id") or entry.get("guid") or link)
            title = plain_text(entry.get("title"))
            summary = plain_text(entry.get("summary") or entry.get("description"))
            author = entry.get("author")
            results.append(ContentRecord(
                source=f"rss:{feed.get('name', feed['url'])}",
                source_id=entry_id,
                url=link,
                title=title or None,
                text=summary or title,
                author_name=author,
                published_at=_published(entry),
                metadata={"feed_name": feed.get("name", feed["url"]), "source_endpoint": feed["url"],
                          "category": feed.get("category", "uncategorized")},
            ))
        return results

    async def collect(self) -> list[ContentRecord]:
        results = await asyncio.gather(*(self._fetch_feed(feed) for feed in self.feeds), return_exceptions=True)
        records = []
        for feed, result in zip(self.feeds, results):
            if isinstance(result, BaseException):
                logger.warning("rss_feed_failed", feed=feed.get("name", feed.get("url")), error=str(result))
                continue
            records.extend(result)
        return records
