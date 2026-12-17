from datetime import datetime
from typing import Any, Callable
from zoneinfo import ZoneInfo

import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config import Settings, get_settings
from app.pipeline.analysis import analyze_pending
from app.pipeline.briefing import build_and_send_daily_brief
from app.pipeline.ingestion import collect_and_persist

logger = structlog.get_logger(__name__)


async def run_evening_pipeline() -> dict[str, Any]:
    """Analyze stored candidates and send the daily brief; failures never create a fake brief."""
    logger.info("scheduled_brief_pipeline_started", started_at=datetime.now().astimezone().isoformat())
    analysis = await analyze_pending()
    logger.info("scheduled_analysis_completed", **analysis)
    result = await build_and_send_daily_brief()
    logger.info("scheduled_brief_pipeline_completed", **result)
    return result


def create_scheduler(
    settings: Settings | None = None,
    *,
    collection_job: Callable[..., Any] = collect_and_persist,
    daily_job: Callable[..., Any] = run_evening_pipeline,
) -> AsyncIOScheduler:
    """Create the single-process scheduler using the configured local timezone."""
    active_settings = settings or get_settings()
    scheduler = AsyncIOScheduler(timezone=ZoneInfo(active_settings.timezone))
    common = {"coalesce": True, "max_instances": 1, "misfire_grace_time": 3600, "replace_existing": True}

    # Collection cadence from the implementation spec, including a final 5:30 PM pass.
    for hour, minute in ((6, 0), (9, 0), (12, 0), (15, 0), (17, 0), (17, 30)):
        scheduler.add_job(
            collection_job,
            "cron",
            hour=hour,
            minute=minute,
            id=f"collect-{hour:02d}-{minute:02d}",
            name=f"Content collection {hour:02d}:{minute:02d}",
            **common,
        )

    hour_text, minute_text = active_settings.briefing_time.split(":", maxsplit=1)
    scheduler.add_job(
        daily_job,
        "cron",
        hour=int(hour_text),
        minute=int(minute_text),
        id="daily-brief",
        name="Analyze content and email daily brief",
        **common,
    )
    return scheduler
