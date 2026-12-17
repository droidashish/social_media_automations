from datetime import datetime
from zoneinfo import ZoneInfo

from apscheduler.triggers.cron import CronTrigger

from app.config import Settings
from app.scheduler.jobs import create_scheduler


async def _noop():
    return {}


def test_scheduler_registers_collection_and_brief_jobs_in_configured_timezone():
    settings = Settings(timezone="Asia/Kolkata", briefing_time="19:00")
    scheduler = create_scheduler(settings, collection_job=_noop, daily_job=_noop)

    jobs = {job.id: job for job in scheduler.get_jobs()}
    assert len(jobs) == 7
    assert set(jobs) == {
        "collect-06-00", "collect-09-00", "collect-12-00", "collect-15-00",
        "collect-17-00", "collect-17-30", "daily-brief",
    }
    assert isinstance(jobs["daily-brief"].trigger, CronTrigger)
    assert jobs["daily-brief"].trigger.timezone == ZoneInfo("Asia/Kolkata")
    assert jobs["daily-brief"].trigger.get_next_fire_time(
        None, datetime(2026, 12, 17, 18, 59, tzinfo=ZoneInfo("Asia/Kolkata"))
    ) == datetime(2026, 12, 17, 19, 0, tzinfo=ZoneInfo("Asia/Kolkata"))


def test_scheduler_uses_configured_briefing_time():
    scheduler = create_scheduler(Settings(briefing_time="20:15"), collection_job=_noop, daily_job=_noop)
    trigger = next(job.trigger for job in scheduler.get_jobs() if job.id == "daily-brief")
    next_run = trigger.get_next_fire_time(None, datetime(2026, 12, 17, 20, 0, tzinfo=ZoneInfo("Asia/Kolkata")))
    assert next_run.hour == 20
    assert next_run.minute == 15
