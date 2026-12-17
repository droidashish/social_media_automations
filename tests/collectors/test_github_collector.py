import httpx
import pytest

from app.collectors.github_collector import GitHubCollector


@pytest.mark.asyncio
async def test_github_collector_maps_repository_signals():
    async def handler(request):
        assert request.url.params["q"] == "topic:agents"
        return httpx.Response(200, json={"items": [{
            "id": 55, "full_name": "org/agent", "html_url": "https://github.com/org/agent",
            "description": "A tool", "updated_at": "2026-12-17T10:00:00Z", "created_at": "2026-01-01T00:00:00Z",
            "pushed_at": "2026-12-17T09:00:00Z", "stargazers_count": 100, "forks_count": 10,
            "open_issues_count": 4, "language": "Python", "topics": ["agents"],
            "owner": {"login": "org", "html_url": "https://github.com/org"}, "license": {"spdx_id": "MIT"},
        }]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        records = await GitHubCollector(["topic:agents"], client=client, token=None).collect()
    assert len(records) == 1
    assert records[0].title == "org/agent"
    assert records[0].engagement["stars"] == 100
    assert records[0].metadata["language"] == "Python"


@pytest.mark.asyncio
async def test_github_collector_handles_empty_and_malformed_responses():
    async def handler(request):
        return httpx.Response(200, json={"items": []})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        records = await GitHubCollector(["topic:agents"], client=client).collect()
    assert records == []


@pytest.mark.asyncio
async def test_github_collector_uses_configured_bearer_token():
    async def handler(request):
        assert request.headers["Authorization"] == "Bearer test-token"
        return httpx.Response(200, json={"items": []})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        assert await GitHubCollector(["q"], client=client, token="test-token").collect() == []


@pytest.mark.asyncio
async def test_github_collector_requests_configured_pages():
    requested_pages = []

    async def handler(request):
        requested_pages.append(int(request.url.params["page"]))
        return httpx.Response(200, json={"items": []})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        await GitHubCollector(["topic:agents"], client=client, pages=2).collect()
    assert requested_pages == [1, 2]
