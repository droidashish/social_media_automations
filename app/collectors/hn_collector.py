import asyncio
from datetime import datetime, timezone
from typing import Any

import httpx
import structlog

from app.collectors.base import Collector, ContentRecord, request
from app.collectors.html_text import plain_text
from app.config import get_settings

logger = structlog.get_logger(__name__)


class HackerNewsCollector(Collector):
    name = "hackernews"
    base_url = "https://hacker-news.firebaseio.com/v0"

    def __init__(self, client: httpx.AsyncClient | None = None, item_limit: int | None = None,
                 story_lists: tuple[str, ...] = ("topstories", "newstories", "beststories")) -> None:
        settings = get_settings()
        self.client = client or httpx.AsyncClient(timeout=settings.http_timeout_seconds)
        self._owns_client = client is None
        self.item_limit = item_limit or settings.collection_item_limit
        self.story_lists = story_lists
        self.concurrency = settings.collection_concurrency

    async def close(self) -> None:
        if self._owns_client:
            await self.client.aclose()

    async def _story_ids(self, list_name: str) -> list[int]:
        response = await request(self.client, "GET", f"{self.base_url}/{list_name}.json")
        data = response.json()
        if not isinstance(data, list):
            raise ValueError(f"Hacker News {list_name} response must be a list")
        return [value for value in data[:self.item_limit] if isinstance(value, int)]

    async def _story(self, item_id: int) -> dict[str, Any] | None:
        response = await request(self.client, "GET", f"{self.base_url}/item/{item_id}.json")
        data = response.json()
        if not isinstance(data, dict) or data.get("type") != "story" or data.get("dead") or data.get("deleted"):
            return None
        return data

    async def collect(self) -> list[ContentRecord]:
        ids_by_list = await asyncio.gather(*(self._story_ids(name) for name in self.story_lists))
        ids = list(dict.fromkeys(item_id for group in ids_by_list for item_id in group))
        semaphore = asyncio.Semaphore(self.concurrency)

        async def fetch(item_id: int) -> dict[str, Any] | None:
            async with semaphore:
                return await self._story(item_id)

        stories = await asyncio.gather(*(fetch(item_id) for item_id in ids), return_exceptions=True)
        records = []
        for item_id, story in zip(ids, stories):
            if isinstance(story, BaseException):
                logger.warning("hackernews_item_failed", item_id=item_id, error=str(story))
                continue
            if not story:
                continue
            published = story.get("time")
            published_at = datetime.fromtimestamp(published, timezone.utc) if isinstance(published, (int, float)) else None
            discussion_url = f"https://news.ycombinator.com/item?id={item_id}"
            target_url = story.get("url") or discussion_url
            title = plain_text(story.get("title"))
            text = plain_text(story.get("text"))
            records.append(ContentRecord(
                source=self.name,
                source_id=str(item_id),
                url=target_url,
                title=title or None,
                text=text or title,
                author_name=story.get("by"),
                author_url=f"https://news.ycombinator.com/user?id={story['by']}" if story.get("by") else None,
                published_at=published_at,
                engagement={"score": int(story.get("score", 0)), "comments": int(story.get("descendants", 0))},
                metadata={"discussion_url": discussion_url, "type": story.get("type", "story"),
                          "hn_id": item_id, "source_endpoint": self.base_url},
            ))
        return records
