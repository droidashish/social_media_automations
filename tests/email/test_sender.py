import json

import httpx
import pytest

from app.config import Settings
from app.email.sender import EmailConfigurationError, ResendAPIError, ResendSender


@pytest.mark.asyncio
async def test_resend_sender_uses_auth_and_idempotency_header():
    captured = {}

    async def handler(request):
        captured["auth"] = request.headers["Authorization"]
        captured["idempotency"] = request.headers["Idempotency-Key"]
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": "re_123"})

    settings = Settings(_env_file=None, resend_api_key="test-key", email_from="brief@example.com",
                        email_to="reader@example.com,other@example.com")
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    sender = ResendSender(client=client, settings=settings)
    try:
        result = await sender.send("Subject", "<p>Hello</p>", "daily-brief/2026-12-17")
    finally:
        await client.aclose()
    assert captured["auth"] == "Bearer test-key"
    assert captured["idempotency"] == "daily-brief/2026-12-17"
    assert captured["body"]["to"] == ["reader@example.com", "other@example.com"]
    assert result["id"] == "re_123"


def test_resend_sender_requires_key_and_sender_recipient_addresses():
    with pytest.raises(EmailConfigurationError, match="RESEND_API_KEY"):
        ResendSender(settings=Settings(_env_file=None))
    with pytest.raises(EmailConfigurationError, match="EMAIL_FROM and EMAIL_TO"):
        ResendSender(api_key="test-key", settings=Settings(_env_file=None))


@pytest.mark.asyncio
async def test_resend_sender_surfaces_provider_validation_message():
    async def handler(request):
        return httpx.Response(422, json={"name": "validation_error", "message": "The from address is invalid."})

    settings = Settings(_env_file=None, resend_api_key="test-key", email_from="invalid",
                        email_to="reader@example.com")
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    sender = ResendSender(client=client, settings=settings)
    try:
        with pytest.raises(ResendAPIError, match="The from address is invalid"):
            await sender.send("Subject", "<p>hello</p>", "test/422")
    finally:
        await client.aclose()
