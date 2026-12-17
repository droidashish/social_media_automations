import httpx
import pytest

from app.collectors.hn_collector import HackerNewsCollector


@pytest.mark.asyncio
async def test_hn_collector_fetches_story_metadata_and_deduplicates_lists():
    async def handler(request):
        path = request.url.path
        if path.endswith("topstories.json") or path.endswith("beststories.json"):
            return httpx.Response(200, json=[123])
        if path.endswith("newstories.json"):
            return httpx.Response(200, json=[123, 456])
        if path.endswith("item/123.json"):
            return httpx.Response(200, json={"id": 123, "type": "story", "title": "Story", "by": "alice",
                                            "time": 1797508800, "score": 88, "descendants": 20,
                                            "url": "https://example.com/story"})
        return httpx.Response(200, json={"id": 456, "type": "comment", "text": "not a story"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        records = await HackerNewsCollector(client=client, item_limit=10).collect()
    assert len(records) == 1
    assert records[0].source_id == "123"
    assert records[0].engagement == {"score": 88, "comments": 20}
    assert records[0].metadata["discussion_url"] == "https://news.ycombinator.com/item?id=123"
    assert str(records[0].author_url) == "https://news.ycombinator.com/user?id=alice"


@pytest.mark.asyncio
async def test_hn_collector_accepts_empty_story_lists():
    async def handler(request):
        return httpx.Response(200, json=[])

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        records = await HackerNewsCollector(client=client, story_lists=("topstories",)).collect()
    assert records == []
