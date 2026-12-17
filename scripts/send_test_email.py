import asyncio
import json
from datetime import date
from uuid import uuid4

from app.email.render import render_daily_brief
from app.email.sender import ResendSender


async def main() -> None:
    sender = ResendSender()
    try:
        html = render_daily_brief({
            "item_count": 0,
            "reading_minutes": 1,
            "top_stories": [],
            "sections": [],
            "disagreements": [],
            "emerging_themes": [],
            "thinking_ideas": [],
            "post_angles": [],
        }, date.today())
        result = await sender.send(
            subject="Content Intelligence test email",
            html=html,
            idempotency_key=f"test-email/{uuid4()}",
        )
    finally:
        await sender.close()
    print(json.dumps({"status": "sent", "provider_message_id": result["id"]}, indent=2))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, indent=2))
        raise SystemExit(1) from exc
