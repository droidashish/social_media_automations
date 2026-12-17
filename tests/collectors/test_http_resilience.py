import httpx
import pytest

from app.collectors.base import request


@pytest.mark.asyncio
async def test_request_retries_transient_server_failure():
    call_count = 0

    async def handler(request):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return httpx.Response(503)
        return httpx.Response(200, json={"ok": True})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        response = await request(client, "GET", "https://example.com/api")
    assert response.json() == {"ok": True}
    assert call_count == 2


@pytest.mark.asyncio
async def test_request_does_not_retry_permanent_auth_error():
    call_count = 0

    async def handler(request):
        nonlocal call_count
        call_count += 1
        return httpx.Response(401)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(httpx.HTTPStatusError):
            await request(client, "GET", "https://example.com/api")
    assert call_count == 1
