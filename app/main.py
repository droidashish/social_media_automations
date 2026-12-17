from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from app.config import get_settings
from app.database.session import engine
from app.utils.logging import configure_logging
from app.api.routes import router
from app.scheduler.jobs import create_scheduler

settings = get_settings()
configure_logging(settings.log_level)
logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    missing = settings.missing_optional_credentials()
    if missing:
        logger.warning("optional_integrations_unconfigured", integrations=missing)
    scheduler = create_scheduler(settings) if settings.enable_scheduler else None
    if scheduler:
        scheduler.start()
        logger.info("scheduler_started", timezone=settings.timezone, briefing_time=settings.briefing_time)
    try:
        yield
    finally:
        if scheduler:
            scheduler.shutdown(wait=False)
            logger.info("scheduler_stopped")
        await engine.dispose()


app = FastAPI(title="Content Intelligence", version="0.1.0", lifespan=lifespan)
app.include_router(router)
