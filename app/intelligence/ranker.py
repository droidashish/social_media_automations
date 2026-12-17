import math

from app.intelligence.schemas import RankedSignals

WEIGHTS = {
    "relevance": 0.30,
    "insight_density": 0.25,
    "novelty": 0.20,
    "source_credibility": 0.15,
    "engagement": 0.10,
}


def engagement_score(metrics: dict[str, object]) -> float | None:
    numeric_values = [float(value) for value in metrics.values()
                      if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0]
    if not numeric_values:
        return None
    # Log scaling keeps a single large metric from dominating editorial quality.
    return min(1.0, math.log1p(sum(numeric_values)) / math.log1p(10000))


def quality_score(signals: RankedSignals) -> float:
    values = signals.model_dump(exclude_none=True)
    weight_total = sum(WEIGHTS[name] for name in values)
    if not weight_total:
        return 0.0
    return round(sum(values[name] * WEIGHTS[name] for name in values) / weight_total, 4)


def source_credibility(source: str, configured: dict[str, float] | None = None) -> float:
    configured = configured or {}
    if source in configured:
        return configured[source]
    source_type = source.split(":", maxsplit=1)[0]
    return configured.get(source_type, configured.get("default", 0.6))
