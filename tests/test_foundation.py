from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.collectors.base import ContentRecord
from app.config import Settings
from app.database.models import Base


def test_content_record_defaults_and_validation():
    item = ContentRecord(source="rss", source_id="abc", url="https://example.com/post")
    assert item.discovered_at.tzinfo is not None
    assert item.engagement == {}
    assert item.published_at is None

    with pytest.raises(ValidationError):
        ContentRecord(source="rss", source_id="abc", url="javascript:alert(1)")


def test_content_record_preserves_utc_timestamp():
    timestamp = datetime(2026, 12, 17, tzinfo=timezone.utc)
    item = ContentRecord(source="hn", source_id="42", url="https://news.ycombinator.com/item?id=42",
                         published_at=timestamp)
    assert item.published_at == timestamp


def test_settings_accepts_missing_optional_credentials():
    settings = Settings(_env_file=None, enable_x=True, enable_github=True, openai_api_key=None,
                        resend_api_key=None, timezone="Asia/Kolkata")
    assert "X (X_BEARER_TOKEN)" in settings.missing_optional_credentials()
    assert "openrouter LLM (OPENROUTER_API_KEY)" in settings.missing_optional_credentials()


def test_settings_rejects_invalid_timezone_and_time():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, timezone="Mars/Olympus")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, briefing_time="25:70")


def test_settings_treats_empty_optional_cost_environment_variables_as_unset(monkeypatch):
    monkeypatch.setenv("LLM_INPUT_COST_PER_MILLION", "")
    monkeypatch.setenv("LLM_OUTPUT_COST_PER_MILLION", "")
    settings = Settings(_env_file=None)
    assert settings.llm_input_cost_per_million is None
    assert settings.llm_output_cost_per_million is None


def test_database_schema_contains_expected_tables_and_constraints():
    assert {"sources", "authors", "content_items", "content_embeddings", "daily_briefs",
            "brief_items", "user_feedback", "collection_runs", "content_clusters"} <= set(Base.metadata.tables)
    constraints = Base.metadata.tables["content_items"].constraints
    unique_names = {constraint.name for constraint in constraints}
    assert "uq_content_source_external" in unique_names
    assert "uq_content_canonical_url" in unique_names
