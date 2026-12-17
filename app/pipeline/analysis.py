from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import UUID

import structlog
import yaml
from sqlalchemy import select, update

from app.config import get_settings
from app.database.models import ContentCluster, ContentItem, LLMUsage, Source
from app.database.session import SessionLocal
from app.intelligence.clustering import cluster_items
from app.intelligence.provider import OpenRouterProvider, UsageRecord
from app.intelligence.ranker import RankedSignals, engagement_score, quality_score, source_credibility
from app.intelligence.topics import configured_categories

logger = structlog.get_logger(__name__)
RANKING_CONFIG = Path(__file__).resolve().parents[2] / "config" / "ranking.yaml"


def _estimated_cost(usage: UsageRecord) -> float | None:
    settings = get_settings()
    if usage.reported_cost_usd is not None:
        return usage.reported_cost_usd
    if settings.llm_input_cost_per_million is None or settings.llm_output_cost_per_million is None:
        return None
    return (usage.input_tokens * settings.llm_input_cost_per_million +
            usage.output_tokens * settings.llm_output_cost_per_million) / 1_000_000


def _ranking_priors() -> dict[str, float]:
    config: dict[str, Any] = yaml.safe_load(RANKING_CONFIG.read_text()) or {}
    sources = config.get("sources", {})
    return {**sources, "default": config.get("default", 0.6)}


async def _record_usage(usage: UsageRecord) -> None:
    async with SessionLocal() as session:
        async with session.begin():
            session.add(LLMUsage(
                provider=usage.provider,
                model=usage.model,
                operation=usage.operation,
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                estimated_cost_usd=_estimated_cost(usage),
            ))


async def _classify(provider: OpenRouterProvider, candidates: list[dict[str, Any]], batch_size: int,
                    priors: dict[str, float], categories: list[dict[str, Any]]) -> tuple[int, list[UsageRecord]]:
    classified = 0
    usage_rows = []
    total_batches = (len(candidates) + batch_size - 1) // batch_size
    for batch_number, offset in enumerate(range(0, len(candidates), batch_size), start=1):
        batch = candidates[offset:offset + batch_size]
        logger.info("classification_batch_started", batch=batch_number, total_batches=total_batches,
                    candidate_count=len(batch))
        request_started = perf_counter()
        try:
            response, usage = await provider.classify(batch, categories=categories)
        except Exception:
            logger.exception("classification_batch_failed", batch=batch_number, total_batches=total_batches)
            raise
        updates = []
        for classification in response.items:
            candidate = batch[classification.item_index]
            engagement = engagement_score(candidate["engagement"])
            score = quality_score(RankedSignals(
                relevance=classification.relevance,
                insight_density=classification.insight_density,
                novelty=classification.novelty,
                source_credibility=source_credibility(candidate["source"], priors),
                engagement=engagement,
            ))
            updates.append({
                "id": UUID(candidate["id"]),
                "category": classification.category,
                "subcategory": classification.subcategory,
                "content_type": classification.content_type,
                "geography": classification.geography,
                "relevance_score": classification.relevance,
                "insight_density_score": classification.insight_density,
                "novelty_score": classification.novelty,
                "quality_score": score,
            })
        async with SessionLocal() as session:
            async with session.begin():
                for values in updates:
                    await session.execute(update(ContentItem).where(ContentItem.id == values.pop("id")).values(**values))
                session.add(LLMUsage(
                    provider=usage.provider, model=usage.model, operation=usage.operation,
                    input_tokens=usage.input_tokens, output_tokens=usage.output_tokens,
                    estimated_cost_usd=_estimated_cost(usage),
                ))
        classified += len(updates)
        usage_rows.append(usage)
        logger.info("classification_batch_completed", batch=batch_number, total_batches=total_batches,
                    classified=classified, elapsed_seconds=round(perf_counter() - request_started, 2),
                    model=usage.model, input_tokens=usage.input_tokens, output_tokens=usage.output_tokens)
    return classified, usage_rows


async def _summarize(provider: OpenRouterProvider, candidates: list[dict[str, Any]]) -> tuple[int, UsageRecord | None]:
    if not candidates:
        return 0, None
    logger.info("editorial_synthesis_started", item_count=len(candidates))
    request_started = perf_counter()
    response, usage = await provider.summarize(candidates)
    by_index = {item.item_index: item for item in response.items}
    async with SessionLocal() as session:
        async with session.begin():
            for index, candidate in enumerate(candidates):
                editorial = by_index[index]
                await session.execute(update(ContentItem).where(
                    ContentItem.id == UUID(candidate["source_id"])
                ).values(
                    summary=editorial.summary,
                    why_it_matters=editorial.why_it_matters,
                    interesting_insight=editorial.interesting_insight,
                    fact_opinion=editorial.fact_opinion,
                    evidence_confidence=editorial.evidence_confidence,
                ))
            session.add(LLMUsage(
                provider=usage.provider, model=usage.model, operation=usage.operation,
                input_tokens=usage.input_tokens, output_tokens=usage.output_tokens,
                estimated_cost_usd=_estimated_cost(usage),
            ))
    logger.info("editorial_synthesis_completed", item_count=len(candidates), model=usage.model,
                elapsed_seconds=round(perf_counter() - request_started, 2),
                input_tokens=usage.input_tokens, output_tokens=usage.output_tokens)
    return len(candidates), usage


async def _cluster_summaries(items: list[dict[str, str]]) -> int:
    groups = cluster_items(items)
    if not groups:
        return 0
    async with SessionLocal() as session:
        async with session.begin():
            for group in groups:
                cluster = ContentCluster(
                    title=group.title,
                    description=f"{len(group.item_ids)} related items grouped by title and category similarity.",
                    category=group.category,
                )
                session.add(cluster)
                await session.flush()
                for item_id in group.item_ids:
                    await session.execute(update(ContentItem).where(
                        ContentItem.id == UUID(item_id)
                    ).values(cluster_id=cluster.id))
    return len(groups)


async def analyze_pending(provider: OpenRouterProvider | None = None) -> dict[str, Any]:
    """Classify unprocessed items, rank them, editorially summarize the top candidates, and cluster them."""
    settings = get_settings()
    active_provider = provider or OpenRouterProvider(settings)
    should_close = provider is None
    report: dict[str, Any] = {"classified": 0, "summarized": 0, "clusters": 0, "usage": [], "errors": []}
    try:
        async with SessionLocal() as session:
            rows = (await session.execute(
                select(ContentItem, Source.name)
                .join(Source, ContentItem.source_id == Source.id)
                .where(ContentItem.quality_score.is_(None))
                .order_by(ContentItem.discovered_at.desc())
                .limit(settings.llm_max_candidates)
            )).all()
        candidates = [{
            "id": str(item.id), "source_id": str(item.id), "source": source_name,
            "external_id": item.external_id, "url": item.canonical_url, "title": item.title or "",
            "text": item.raw_text or "", "engagement": item.engagement_metadata or {},
        } for item, source_name in rows]
        logger.info("analysis_candidates_loaded", candidate_count=len(candidates),
                    candidate_limit=settings.llm_max_candidates,
                    batch_size=settings.llm_batch_size)
        classified, classify_usage = await _classify(
            active_provider, candidates, settings.llm_batch_size, _ranking_priors(), configured_categories()
        ) if candidates else (0, [])
        report["classified"] = classified
        report["usage"].extend(item.__dict__ for item in classify_usage)

        async with SessionLocal() as session:
            ranked_rows = (await session.execute(
                select(ContentItem, Source.name)
                .join(Source, ContentItem.source_id == Source.id)
                .where(ContentItem.quality_score.is_not(None), ContentItem.summary.is_(None))
                .order_by(ContentItem.quality_score.desc(), ContentItem.discovered_at.desc())
                .limit(settings.llm_summary_limit)
            )).all()
        summary_inputs = [{
            "source_id": str(item.id), "source": source_name, "url": item.canonical_url,
            "title": item.title or "", "text": item.raw_text or "", "category": item.category or "",
            "content_type": item.content_type or "", "quality_score": item.quality_score,
        } for item, source_name in ranked_rows]
        logger.info("analysis_summary_candidates_loaded", candidate_count=len(summary_inputs),
                    summary_limit=settings.llm_summary_limit)
        summarized, summary_usage = await _summarize(active_provider, summary_inputs)
        report["summarized"] = summarized
        if summary_usage:
            report["usage"].append(summary_usage.__dict__)
        clusters = await _cluster_summaries([{
            "id": item["source_id"], "title": item["title"], "category": item["category"]
        } for item in summary_inputs])
        report["clusters"] = clusters
        logger.info("analysis_complete", classified=classified, summarized=summarized, clusters=clusters)
        return report
    except Exception as exc:
        report["errors"].append({"stage": "analysis", "error": str(exc)})
        logger.exception("analysis_failed")
        raise
    finally:
        if should_close:
            await active_provider.close()
