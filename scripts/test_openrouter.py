import asyncio
import json

from app.config import get_settings
from app.intelligence.provider import OpenRouterProvider
from app.intelligence.topics import configured_categories


async def main() -> None:
    settings = get_settings()
    provider = OpenRouterProvider(settings)
    sample = {
        "source_id": "smoke-test-item-1",
        "source": "smoke-test",
        "url": "https://example.com/research-note",
        "title": "A small local model changes inference economics",
        "text": ("A fictional engineering note says a smaller model reduced inference latency in one "
                 "internal workload. The note does not provide a benchmark, cost figure, or independent validation."),
        "engagement": {},
    }
    try:
        classification, classification_usage = await provider.classify([sample], categories=configured_categories())
        editorial, editorial_usage = await provider.summarize([{
            **sample,
            "category": classification.items[0].category,
            "content_type": classification.items[0].content_type,
            "quality_score": 0.5,
        }])
    finally:
        await provider.close()

    print(json.dumps({
        "status": "ok",
        "provider": settings.llm_provider,
        "classification_model": classification_usage.model,
        "editorial_model": editorial_usage.model,
        "classification": classification.items[0].model_dump(),
        "editorial": editorial.items[0].model_dump(),
        "usage": [classification_usage.__dict__, editorial_usage.__dict__],
    }, indent=2, default=str))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, indent=2))
        raise SystemExit(1) from exc
