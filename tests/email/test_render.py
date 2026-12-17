from datetime import date

from app.email.render import render_daily_brief


def test_html_render_includes_story_and_original_link():
    content = {
        "item_count": 1, "reading_minutes": 2,
        "top_stories": [{"title": "A & B", "url": "https://example.com/story?x=1&y=2",
                         "source_name": "Example", "author_name": "Writer", "published_at": None,
                         "category": "AI", "summary": "Useful <safe> summary", "why_it_matters": "Why",
                         "interesting_insight": "Insight", "fact_opinion": "fact",
                         "evidence_confidence": "high"}],
        "sections": [], "disagreements": [], "emerging_themes": [], "thinking_ideas": [], "post_angles": [],
    }
    html = render_daily_brief(content, date(2026, 12, 17))
    assert "Ideas worth your attention" in html
    assert "https://example.com/story?x=1&amp;y=2" in html
    assert "A &amp; B" in html
    assert "Useful &lt;safe&gt; summary" in html


def test_html_render_handles_no_content():
    html = render_daily_brief({"item_count": 0, "reading_minutes": 1}, date(2026, 12, 17))
    assert "no analyzed items ready" in html


def test_renderer_escapes_untrusted_content_and_blocks_non_http_links():
    content = {"item_count": 1, "reading_minutes": 1,
               "top_stories": [{"title": "Unsafe", "url": "javascript:alert(1)", "source_name": "Feed",
                                "summary": "<script>alert(1)</script>"}],
               "sections": [], "disagreements": [], "emerging_themes": [], "thinking_ideas": [], "post_angles": []}
    html = render_daily_brief(content, date(2026, 12, 17))
    assert 'href="#"' in html
    assert "&lt;script&gt;" in html
    assert "<script>alert(1)</script>" not in html
