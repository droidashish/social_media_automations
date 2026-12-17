from datetime import date

from app.pipeline.briefing import _compose_brief


def _card(item_id: str, category: str, title: str, content_type="article"):
    return {"id": item_id, "title": title, "url": f"https://example.com/{item_id}",
            "source_name": "Example", "author_name": None, "published_at": None,
            "category": category, "content_type": content_type, "summary": "A short summary.",
            "why_it_matters": "A reason.", "interesting_insight": "An insight.",
            "fact_opinion": "fact", "evidence_confidence": "high", "quality_score": 0.8}


def test_brief_groups_items_and_keeps_top_stories_out_of_category_sections():
    cards = [_card(str(i), "AI and artificial intelligence", f"Story {i}") for i in range(1, 6)]
    brief = _compose_brief(cards, None)
    assert brief["item_count"] == 5
    assert len(brief["top_stories"]) == 3
    assert len(brief["sections"][0]["items"]) == 2
    assert brief["reading_minutes"] >= 1


def test_brief_synthesis_references_resolve_to_original_source_cards():
    cards = [_card("a", "AI and artificial intelligence", "Model release")]

    class Synthesis:
        emerging_themes = []
        thinking_ideas = [type("Idea", (), {"idea": "A useful idea", "item_indexes": [0]})()]
        post_angles = [type("Angle", (), {"platform": "LinkedIn", "angle": "A fresh angle",
                                          "originality_note": "New framing", "item_indexes": [0]})()]

    result = _compose_brief(cards, Synthesis())
    assert result["thinking_ideas"][0]["sources"][0]["url"] == "https://example.com/a"
    assert result["post_angles"][0]["sources"][0]["title"] == "Model release"


def test_empty_brief_is_short_and_safe():
    result = _compose_brief([], None)
    assert result["item_count"] == 0
    assert result["top_stories"] == []
    assert result["sections"] == []
