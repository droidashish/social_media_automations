import asyncio
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import structlog
import yaml

from app.collectors.base import Collector
from app.collectors.github_collector import GitHubCollector
from app.collectors.hn_collector import HackerNewsCollector
from app.collectors.rss_collector import RSSCollector
from app.config import get_settings
from app.database.repository import persist_records, record_collection_run
from app.database.session import SessionLocal

logger = structlog.get_logger(__name__)
SOURCE_CONFIG = Path(__file__).resolve().parents[2] / "config" / "sources.yaml"


def build_collectors(config_path: Path = SOURCE_CONFIG) -> list[Collector]:
    settings = get_settings()
    config: dict[str, Any] = yaml.safe_load(config_path.read_text()) or {}
    collectors: list[Collector] = []
    if settings.enable_rss:
        collectors.append(RSSCollector(config.get("feeds", [])))
    if settings.enable_hackernews:
        collectors.append(HackerNewsCollector())
    if settings.enable_github:
        collectors.append(GitHubCollector(config.get("github_queries", [])))
    return collectors


async def collect_and_persist(collectors: list[Collector] | None = None) -> dict[str, Any]:
    active_collectors = collectors if collectors is not None else build_collectors()

    async def collect_one(collector: Collector) -> tuple[str, list, str | None, datetime]:
        started_at = datetime.now(timezone.utc)
        try:
            return collector.name, await collector.collect(), None, started_at
        except Exception as exc:
            return collector.name, [], str(exc), started_at

    report: dict[str, Any] = {"collected": 0, "persisted": 0, "sources": {}, "errors": []}
    try:
        results = await asyncio.gather(*(collect_one(collector) for collector in active_collectors))
        for source_name, records, error, started_at in results:
            source_report: dict[str, Any] = {"collected": len(records), "persisted": 0}
            if error:
                source_report["error"] = error
                report["errors"].append({"source": source_name, "error": error})
                logger.error("collector_failed", source=source_name, error=error)
            elif records:
                try:
                    async with SessionLocal() as session:
                        source_report["persisted"] = await persist_records(session, records)
                except Exception as exc:
                    source_report["error"] = str(exc)
                    report["errors"].append({"source": source_name, "error": str(exc)})
                    logger.exception("source_persistence_failed", source=source_name)
            try:
                async with SessionLocal() as session:
                    await record_collection_run(session, source_name, started_at, len(records), source_report.get("error"))
            except Exception as exc:
                logger.exception("collection_run_logging_failed", source=source_name)
                report["errors"].append({"source": source_name, "error": f"run logging failed: {exc}"})
            report["sources"][source_name] = source_report
            report["collected"] += len(records)
            report["persisted"] += source_report["persisted"]
    finally:
        for collector in active_collectors:
            close = getattr(collector, "close", None)
            if close:
                try:
                    await close()
                except Exception:
                    logger.warning("collector_close_failed", source=collector.name)
    logger.info("ingestion_complete", collected=report["collected"], persisted=report["persisted"],
                failed_sources=len(report["errors"]))
    return report
