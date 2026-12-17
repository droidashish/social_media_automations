from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from app.config import get_settings
from app.database.session import engine
from app.utils.logging import configure_logging
from app.api.routes import router

settings = get_settings()
configure_logging(settings.log_level)
logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    missing = settings.missing_optional_credentials()
    if missing:
        logger.warning("optional_integrations_unconfigured", integrations=missing)
    yield
    await engine.dispose()


app = FastAPI(title="Content Intelligence", version="0.1.0", lifespan=lifespan)
app.include_router(router)
