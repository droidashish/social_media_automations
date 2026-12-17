from contextlib import asynccontextmanager
from datetime import date
from uuid import uuid4

import pytest

from app.pipeline.briefing import send_daily_brief


class FakeBrief:
    def __init__(self, status):
        self.id = uuid4()
        self.brief_date = date(2026, 12, 17)
        self.email_status = status
        self.email_error = None
        self.provider_message_id = None
        self.sent_at = None
        self.content = {"item_count": 0, "reading_minutes": 1}


class FakeSession:
    def __init__(self, brief):
        self.brief = brief

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    @asynccontextmanager
    async def begin(self):
        yield

    async def get(self, model, brief_id, with_for_update=False):
        return self.brief if self.brief.id == brief_id else None


class FakeSender:
    def __init__(self, result=None, error=None):
        self.calls = []
        self.result = result or {"id": "re_test"}
        self.error = error

    async def send(self, subject, html, idempotency_key):
        self.calls.append((subject, html, idempotency_key))
        if self.error:
            raise self.error
        return self.result


@pytest.mark.asyncio
async def test_already_sent_brief_is_never_sent_twice():
    brief = FakeBrief("sent")
    sender = FakeSender()
    result = await send_daily_brief(brief.id, sender=sender,
                                    session_factory=lambda: FakeSession(brief))
    assert result["sent"] is False
    assert result["status"] == "sent"
    assert sender.calls == []


@pytest.mark.asyncio
async def test_pending_brief_sends_with_stable_daily_idempotency_key():
    brief = FakeBrief("pending")
    sender = FakeSender()
    result = await send_daily_brief(brief.id, sender=sender,
                                    session_factory=lambda: FakeSession(brief))
    assert result["status"] == "sent"
    assert brief.email_status == "sent"
    assert brief.provider_message_id == "re_test"
    assert sender.calls[0][2] == "daily-brief/2026-12-17"
