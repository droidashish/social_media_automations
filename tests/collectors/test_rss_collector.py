import httpx
import pytest

from app.collectors.rss_collector import RSSCollector


@pytest.mark.asyncio
async def test_rss_collector_normalizes_feed_entry():
    body = b'''<?xml version="1.0"?><rss version="2.0"><channel><title>Example</title><item>
    <guid>entry-1</guid><title><![CDATA[Useful <b>idea</b>]]></title><link>https://example.com/post</link>
    <description><![CDATA[<p>Read <em>this</em> now.</p>]]></description><pubDate>Tue, 17 Dec 2026 12:00:00 GMT</pubDate>
    <author>Writer</author></item></channel></rss>'''

    async def handler(request):
        return httpx.Response(200, content=body)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        records = await RSSCollector([{"name": "Example", "url": "https://example.com/feed"}], client=client).collect()
    assert len(records) == 1
    assert records[0].source_id == "entry-1"
    assert records[0].title == "Useful idea"
    assert records[0].text == "Read this now."
    assert records[0].author_name == "Writer"
    assert records[0].published_at is not None


@pytest.mark.asyncio
async def test_rss_collector_skips_invalid_feed_and_handles_empty_feed():
    responses = {
        "https://example.com/bad": httpx.Response(503),
        "https://example.com/empty": httpx.Response(200, content=b"<rss version='2.0'><channel/></rss>"),
    }

    async def handler(request):
        return responses[str(request.url)]

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        collector = RSSCollector([
            {"name": "bad", "url": "https://example.com/bad"},
            {"name": "empty", "url": "https://example.com/empty"},
        ], client=client)
        collector.item_limit = 1
        # Disable backoff in this isolated feed-failure test by serving a permanent error.
        responses["https://example.com/bad"] = httpx.Response(404)
        records = await collector.collect()
    assert records == []
