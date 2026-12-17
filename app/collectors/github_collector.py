import asyncio
from typing import Any

import httpx
import structlog

from app.collectors.base import Collector, ContentRecord, request
from app.config import get_settings

logger = structlog.get_logger(__name__)


class GitHubCollector(Collector):
    name = "github"
    endpoint = "https://api.github.com/search/repositories"

    def __init__(self, queries: list[str], client: httpx.AsyncClient | None = None,
                 token: str | None = None, item_limit: int | None = None, pages: int = 1) -> None:
        settings = get_settings()
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        auth_token = token if token is not None else settings.github_token
        if auth_token:
            headers["Authorization"] = f"Bearer {auth_token}"
        self.client = client or httpx.AsyncClient(timeout=settings.http_timeout_seconds, headers=headers)
        if client is not None:
            self.client.headers.update(headers)
        self._owns_client = client is None
        self.queries = queries
        self.item_limit = item_limit or settings.collection_item_limit
        self.pages = max(1, pages)

    async def close(self) -> None:
        if self._owns_client:
            await self.client.aclose()

    async def _search_page(self, query: str, page: int) -> list[dict[str, Any]]:
        response = await request(self.client, "GET", self.endpoint,
                                 params={"q": query, "sort": "updated", "order": "desc", "per_page": min(self.item_limit, 100), "page": page})
        data = response.json()
        if not isinstance(data, dict) or not isinstance(data.get("items"), list):
            raise ValueError("GitHub repository search response is malformed")
        return data["items"]

    async def collect(self) -> list[ContentRecord]:
        tasks = [self._search_page(query, page) for query in self.queries for page in range(1, self.pages + 1)]
        responses = await asyncio.gather(*tasks, return_exceptions=True)
        records = {}
        for query, response in zip([query for query in self.queries for _ in range(self.pages)], responses):
            if isinstance(response, BaseException):
                logger.warning("github_search_failed", query=query, error=str(response))
                continue
            for repo in response:
                full_name = repo.get("full_name")
                url = repo.get("html_url")
                if not full_name or not url:
                    continue
                records[str(repo.get("id", full_name))] = ContentRecord(
                    source=self.name,
                    source_id=str(repo.get("id", full_name)),
                    url=url,
                    title=full_name,
                    text=repo.get("description") or "",
                    author_name=(repo.get("owner") or {}).get("login"),
                    author_url=(repo.get("owner") or {}).get("html_url"),
                    published_at=repo.get("updated_at"),
                    engagement={"stars": int(repo.get("stargazers_count", 0)),
                                "forks": int(repo.get("forks_count", 0)),
                                "open_issues": int(repo.get("open_issues_count", 0))},
                    metadata={"language": repo.get("language"), "topics": repo.get("topics", []),
                              "created_at": repo.get("created_at"), "pushed_at": repo.get("pushed_at"),
                              "license": (repo.get("license") or {}).get("spdx_id"), "query_source": True,
                              "source_endpoint": self.endpoint},
                )
        return list(records.values())[:self.item_limit * max(1, len(self.queries))]
