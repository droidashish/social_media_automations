from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ItemClassification(StrictSchema):
    item_index: int = Field(ge=0)
    category: str = Field(min_length=1, max_length=100)
    subcategory: str | None = Field(max_length=150)
    content_type: Literal["article", "technical_analysis", "technical_opinion", "announcement",
                          "discussion", "research", "business_story", "news", "other"]
    geography: str = Field(max_length=100)
    relevance: float = Field(ge=0, le=1)
    insight_density: float = Field(ge=0, le=1)
    novelty: float = Field(ge=0, le=1)


class ClassificationBatch(StrictSchema):
    items: list[ItemClassification]


class EditorialItem(StrictSchema):
    item_index: int = Field(ge=0)
    summary: str = Field(min_length=1, max_length=900)
    why_it_matters: str = Field(min_length=1, max_length=700)
    interesting_insight: str = Field(min_length=1, max_length=700)
    fact_opinion: Literal["fact", "opinion", "mixed", "unclear"]
    evidence_confidence: Literal["high", "medium", "low"]


class EditorialBatch(StrictSchema):
    items: list[EditorialItem]


class Theme(StrictSchema):
    title: str = Field(min_length=1, max_length=140)
    description: str = Field(min_length=1, max_length=500)
    item_indexes: list[int] = Field(min_length=1, max_length=15)


class BriefInsight(StrictSchema):
    idea: str = Field(min_length=1, max_length=500)
    item_indexes: list[int] = Field(min_length=1, max_length=5)


class PostAngle(StrictSchema):
    platform: Literal["LinkedIn", "X", "Either"]
    angle: str = Field(min_length=1, max_length=500)
    originality_note: str = Field(min_length=1, max_length=400)
    item_indexes: list[int] = Field(min_length=1, max_length=5)


class BriefSynthesis(StrictSchema):
    emerging_themes: list[Theme] = Field(max_length=5)
    thinking_ideas: list[BriefInsight] = Field(max_length=3)
    post_angles: list[PostAngle] = Field(max_length=2)


class RankedSignals(StrictSchema):
    relevance: float
    insight_density: float
    novelty: float
    source_credibility: float
    engagement: float | None = None
