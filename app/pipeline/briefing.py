import math
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import structlog
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.database.models import Author, BriefItem, ContentItem, DailyBrief, LLMUsage, Source
from app.database.session import SessionLocal
from app.email.render import render_daily_brief
from app.email.sender import ResendSender
from app.intelligence.provider import OpenRouterProvider, UsageRecord

logger = structlog.get_logger(__name__)


def _brief_date_window(day: date | None = None) -> tuple[date, datetime, datetime]:
    timezone_info = ZoneInfo(get_settings().timezone)
    selected_day = day or datetime.now(timezone_info).date()
    start_local = datetime.combine(selected_day, time.min, tzinfo=timezone_info)
    end_local = start_local + timedelta(days=1)
    return selected_day, start_local.astimezone(timezone.utc), end_local.astimezone(timezone.utc)


def _item_card(item: ContentItem, source_name: str, author_name: str | None,
               timezone_info: ZoneInfo) -> dict[str, Any]:
    published_at = item.published_at
    published_display = None
    if published_at:
        if published_at.tzinfo is None:
            published_at = published_at.replace(tzinfo=timezone.utc)
        published_display = published_at.astimezone(timezone_info).strftime("%b %d, %I:%M %p %Z")
    return {
        "id": str(item.id),
        "title": item.title or "Untitled item",
        "url": item.canonical_url,
        "source_name": source_name,
        "author_name": author_name,
        "published_at": published_display,
        "category": item.category or "Other",
        "content_type": item.content_type,
        "summary": item.summary or "",
        "why_it_matters": item.why_it_matters,
        "interesting_insight": item.interesting_insight,
        "fact_opinion": item.fact_opinion,
        "evidence_confidence": item.evidence_confidence,
        "quality_score": item.quality_score or 0.0,
    }


def _compose_brief(cards: list[dict[str, Any]], synthesis: Any | None) -> dict[str, Any]:
    top_stories = cards[:3]
    top_ids = {item["id"] for item in top_stories}
    section_items: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in cards:
        if item["id"] not in top_ids:
            section_items[item["category"]].append(item)
    sections = [{"category": category, "items": items}
                for category, items in sorted(section_items.items())]
    disagreements = [item for item in cards if (
        item["category"] == "Contrarian thinking" or
        item["content_type"] == "technical_opinion" or
        item["fact_opinion"] == "opinion"
    )][:3]

    def referenced(indexes: list[int]) -> list[dict[str, Any]]:
        return [cards[index] for index in indexes if 0 <= index < len(cards)]

    themes, ideas, angles = [], [], []
    if synthesis:
        themes = [{"title": theme.title, "description": theme.description,
                   "sources": referenced(theme.item_indexes)} for theme in synthesis.emerging_themes]
        ideas = [{"idea": item.idea, "sources": referenced(item.item_indexes)}
                 for item in synthesis.thinking_ideas]
        angles = [{"platform": item.platform, "angle": item.angle,
                   "originality_note": item.originality_note,
                   "sources": referenced(item.item_indexes)} for item in synthesis.post_angles]

    text_to_read = " ".join(
        str(item.get(key) or "") for item in cards
        for key in ("title", "summary", "why_it_matters", "interesting_insight")
    )
    reading_minutes = max(1, math.ceil(len(text_to_read.split()) / 220))
    return {
        "item_count": len(cards),
        "reading_minutes": reading_minutes,
        "top_stories": top_stories,
        "sections": sections,
        "disagreements": disagreements,
        "emerging_themes": themes,
        "thinking_ideas": ideas,
        "post_angles": angles,
    }


async def _store_usage(session, usage: UsageRecord) -> None:
    settings = get_settings()
    estimated_cost = usage.reported_cost_usd
    if estimated_cost is None and settings.llm_input_cost_per_million is not None and settings.llm_output_cost_per_million is not None:
        estimated_cost = (usage.input_tokens * settings.llm_input_cost_per_million +
                          usage.output_tokens * settings.llm_output_cost_per_million) / 1_000_000
    session.add(LLMUsage(provider=usage.provider, model=usage.model, operation=usage.operation,
                         input_tokens=usage.input_tokens, output_tokens=usage.output_tokens,
                         estimated_cost_usd=estimated_cost))


async def generate_daily_brief(brief_date: date | None = None,
                               provider: OpenRouterProvider | None = None) -> dict[str, Any]:
    settings = get_settings()
    selected_day, start_utc, end_utc = _brief_date_window(brief_date)
    async with SessionLocal() as session:
        existing = await session.scalar(select(DailyBrief).where(DailyBrief.brief_date == selected_day))
        if existing:
            return {"id": str(existing.id), "date": selected_day.isoformat(),
                    "item_count": existing.content.get("item_count", 0),
                    "email_status": existing.email_status, "existing": True}
        rows = (await session.execute(
            select(ContentItem, Source.name, Author.name)
            .join(Source, ContentItem.source_id == Source.id)
            .outerjoin(Author, ContentItem.author_id == Author.id)
            .where(ContentItem.summary.is_not(None),
                   ContentItem.quality_score.is_not(None),
                   ContentItem.discovered_at >= start_utc,
                   ContentItem.discovered_at < end_utc)
            .order_by(ContentItem.quality_score.desc(), ContentItem.discovered_at.desc())
            .limit(settings.llm_summary_limit)
        )).all()
    cards = [_item_card(item, source_name, author_name, ZoneInfo(settings.timezone))
             for item, source_name, author_name in rows]
    # Persisted URLs remain canonical source links; synthesis can cite only supplied indexes.
    synthesis = None
    usage = None
    active_provider = provider
    should_close = False
    try:
        if cards:
            if active_provider is None:
                active_provider = OpenRouterProvider(settings)
                should_close = True
            synthesis, usage = await active_provider.synthesize_brief([{
                "title": card["title"], "url": card["url"], "source": card["source_name"],
                "category": card["category"], "summary": card["summary"],
                "why_it_matters": card["why_it_matters"],
                "interesting_insight": card["interesting_insight"],
            } for card in cards])
        content = _compose_brief(cards, synthesis)
        daily_brief = DailyBrief(brief_date=selected_day, content=content, email_status="pending")
        async with SessionLocal() as session:
            async with session.begin():
                session.add(daily_brief)
                await session.flush()
                for position, card in enumerate(cards, start=1):
                    session.add(BriefItem(brief_id=daily_brief.id, content_id=UUID(card["id"]),
                                          position=position, editorial_summary=card["summary"]))
                if usage:
                    await _store_usage(session, usage)
        return {"id": str(daily_brief.id), "date": selected_day.isoformat(),
                "item_count": len(cards), "email_status": daily_brief.email_status, "existing": False}
    except IntegrityError:
        # Another process generated this date concurrently. Return its unique daily brief.
        async with SessionLocal() as retry_session:
            winner = await retry_session.scalar(select(DailyBrief).where(DailyBrief.brief_date == selected_day))
            if winner:
                return {"id": str(winner.id), "date": selected_day.isoformat(),
                        "item_count": winner.content.get("item_count", 0),
                        "email_status": winner.email_status, "existing": True}
        raise
    finally:
        if should_close and active_provider:
            await active_provider.close()


async def send_daily_brief(brief_id: UUID, sender: ResendSender | None = None,
                           session_factory=SessionLocal) -> dict[str, Any]:
    active_sender = sender or ResendSender()
    should_close = sender is None
    try:
        async with session_factory() as session:
            async with session.begin():
                brief = await session.get(DailyBrief, brief_id, with_for_update=True)
                if brief is None:
                    raise ValueError(f"Daily brief {brief_id} does not exist")
                if brief.email_status in {"sent", "sending"}:
                    return {"id": str(brief.id), "status": brief.email_status, "sent": False}
                brief.email_status = "sending"
                brief.email_error = None
                brief_date = brief.brief_date
                content = brief.content

        subject = f"Ideas worth your attention — {brief_date.strftime('%B %d, %Y')}"
        html = render_daily_brief(content, brief_date)
        idempotency_key = f"daily-brief/{brief_date.isoformat()}"
        try:
            response = await active_sender.send(subject, html, idempotency_key)
        except Exception as exc:
            async with session_factory() as session:
                async with session.begin():
                    failed = await session.get(DailyBrief, brief_id, with_for_update=True)
                    if failed:
                        failed.email_status = "failed"
                        failed.email_error = str(exc)[:4000]
            raise

        async with session_factory() as session:
            async with session.begin():
                sent = await session.get(DailyBrief, brief_id, with_for_update=True)
                if sent:
                    sent.email_status = "sent"
                    sent.sent_at = datetime.now(timezone.utc)
                    sent.provider_message_id = str(response["id"])
                    sent.email_error = None
        return {"id": str(brief_id), "status": "sent", "sent": True,
                "provider_message_id": str(response["id"])}
    finally:
        if should_close:
            await active_sender.close()


async def build_and_send_daily_brief() -> dict[str, Any]:
    brief = await generate_daily_brief()
    result = await send_daily_brief(UUID(brief["id"]))
    return {**brief, "delivery": result}
