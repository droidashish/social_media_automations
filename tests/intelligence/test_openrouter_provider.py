import json

import httpx
import pytest

from app.config import Settings
from app.intelligence.provider import LLMConfigurationError, LLMResponseError, OpenRouterProvider


def _classification_payload(item_index: int) -> dict:
    return {"items": [{
        "item_index": item_index,
        "category": "AI and artificial intelligence",
        "subcategory": "Agents",
        "content_type": "technical_analysis",
        "geography": "global",
        "relevance": 0.9,
        "insight_density": 0.8,
        "novelty": 0.7,
    }]}


def _completion(content: str) -> dict:
    return {
        "id": "chatcmpl-test", "object": "chat.completion", "created": 1797508800,
        "model": "test/classifier", "choices": [{"index": 0, "finish_reason": "stop",
            "message": {"role": "assistant", "content": content}}],
        "usage": {"prompt_tokens": 50, "completion_tokens": 25, "total_tokens": 75},
    }


def _settings() -> Settings:
    return Settings(_env_file=None, llm_provider="openrouter", openrouter_api_key="test-key",
                    openrouter_model="test/editor", openrouter_classification_model="test/classifier")


@pytest.mark.asyncio
async def test_provider_sends_json_schema_request_to_openrouter_and_validates_response():
    captured = {}

    async def handler(request):
        captured["url"] = str(request.url)
        captured["authorization"] = request.headers["Authorization"]
        captured["payload"] = json.loads(request.content)
        return httpx.Response(200, json=_completion(json.dumps(_classification_payload(0))))

    provider = OpenRouterProvider(_settings(), http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    try:
        categories = [{"name": "AI and artificial intelligence", "subcategories": ["Agents"]}]
        result, usage = await provider.classify([{"source_id": "item-1", "text": "test source"}], categories=categories)
    finally:
        await provider.close()
    assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert captured["authorization"] == "Bearer test-key"
    assert captured["payload"]["model"] == "test/classifier"
    assert captured["payload"]["messages"][1]["content"].find("AI and artificial intelligence") >= 0
    assert captured["payload"]["response_format"]["type"] == "json_schema"
    assert result.items[0].relevance == 0.9
    assert usage.input_tokens == 50 and usage.output_tokens == 25


@pytest.mark.asyncio
async def test_provider_rejects_response_with_unrequested_source_id():
    async def handler(request):
        return httpx.Response(200, json=_completion(json.dumps(_classification_payload(8))))

    provider = OpenRouterProvider(_settings(), http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    try:
        with pytest.raises(LLMResponseError, match="item indexes"):
            await provider.classify([{"source_id": "real-item", "text": "test source"}])
    finally:
        await provider.close()


@pytest.mark.asyncio
async def test_provider_rejects_category_outside_configured_taxonomy():
    def payload_with_general(item_index: int) -> dict:
        payload = _classification_payload(item_index)
        payload["items"][0]["category"] = "General"
        return payload

    async def handler(request):
        return httpx.Response(200, json=_completion(json.dumps(payload_with_general(0))))

    provider = OpenRouterProvider(_settings(), http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    try:
        with pytest.raises(LLMResponseError, match="unconfigured categories"):
            await provider.classify([{"source_id": "item-1", "text": "test source"}],
                                    categories=[{"name": "AI and artificial intelligence"}])
    finally:
        await provider.close()


def test_provider_requires_key_and_model_configuration():
    with pytest.raises(LLMConfigurationError, match="API key"):
        OpenRouterProvider(Settings(_env_file=None, openrouter_model="test/model"))
    with pytest.raises(LLMConfigurationError, match="OPENROUTER_MODEL"):
        OpenRouterProvider(Settings(_env_file=None, openrouter_api_key="test-key"))
