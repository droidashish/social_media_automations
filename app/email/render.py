import html
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


TEMPLATE_PATH = Path(__file__).resolve().parent / "templates" / "daily_brief.html"


def _escape(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def _source_link(item: dict[str, Any]) -> str:
    url = str(item.get("url") or "")
    scheme = urlsplit(url).scheme.lower()
    safe_url = url if scheme in {"http", "https"} else "#"
    return f'<a href="{_escape(safe_url)}">{_escape(item.get("title") or "Source")}</a>'


def _render_item(item: dict[str, Any]) -> str:
    metadata = []
    if item.get("category"):
        metadata.append(f'<span class="label">{_escape(item["category"])}</span>')
    metadata.append(_escape(item.get("source_name")))
    if item.get("author_name"):
        metadata.append(_escape(item["author_name"]))
    if item.get("published_at"):
        metadata.append(_escape(item["published_at"]))
    parts = [
        '<article class="item">',
        f"<h3>{_source_link(item)}</h3>",
        f'<p class="meta">{" · ".join(metadata)}</p>',
        f'<p>{_escape(item.get("summary"))}</p>',
    ]
    if item.get("why_it_matters"):
        parts.append(f'<p><strong>Why it matters:</strong> {_escape(item["why_it_matters"])}</p>')
    if item.get("interesting_insight"):
        parts.append(f'<p><strong>Insight:</strong> {_escape(item["interesting_insight"])}</p>')
    if item.get("fact_opinion"):
        details = f'Source type: {_escape(item["fact_opinion"])}'
        if item.get("evidence_confidence"):
            details += f' · Evidence confidence: {_escape(item["evidence_confidence"])}'
        parts.append(f'<p class="meta">{details}</p>')
    parts.append("</article>")
    return "\n".join(parts)


def _render_callout(title: str, description: str, items: list[dict[str, Any]], label: str) -> str:
    links = " · ".join(_source_link(item) for item in items)
    return (f'<div class="callout"><h3>{_escape(title)}</h3><p>{_escape(description)}</p>'
            f'<p class="meta">{_escape(label)}: {links}</p></div>')


def _render_content(content: dict[str, Any]) -> str:
    if not content.get("item_count"):
        return "<p>There were no analyzed items ready for today’s briefing. We’ll keep collecting and try again with the next briefing.</p>"
    body = []
    if content.get("top_stories"):
        body.append("<h2>Top stories</h2>")
        body.extend(_render_item(item) for item in content["top_stories"])
    for section in content.get("sections", []):
        body.append(f'<h2>{_escape(section["category"])}</h2>')
        body.extend(_render_item(item) for item in section.get("items", []))
    disagreements = content.get("disagreements", [])
    if disagreements:
        body.append("<h2>Interesting disagreements</h2>")
        body.extend(_render_item(item) for item in disagreements)
    themes = content.get("emerging_themes", [])
    if themes:
        body.append("<h2>Emerging themes</h2>")
        body.extend(_render_callout(item["title"], item["description"], item.get("sources", []), "Sources")
                    for item in themes)
    ideas = content.get("thinking_ideas", [])
    if ideas:
        body.append("<h2>Ideas worth thinking about</h2>")
        body.extend(_render_callout(item["idea"], "", item.get("sources", []), "Grounded in") for item in ideas)
    angles = content.get("post_angles", [])
    if angles:
        body.append("<h2>Potential LinkedIn / X angles</h2>")
        for item in angles:
            links = " · ".join(_source_link(source) for source in item.get("sources", []))
            body.append(
                f'<div class="angle"><p><span class="label">{_escape(item["platform"])}</span>'
                f'{_escape(item["angle"])}</p><p>{_escape(item["originality_note"])}</p>'
                f'<p class="meta">Sources: {links}</p></div>'
            )
    return "\n".join(body)


def render_daily_brief(content: dict[str, Any], brief_date: date) -> str:
    template = TEMPLATE_PATH.read_text()
    replacements = {
        "{{BRIEF_DATE}}": _escape(brief_date.strftime("%A, %B %d, %Y")),
        "{{READING_MINUTES}}": _escape(content.get("reading_minutes", 1)),
        "{{ITEM_COUNT}}": _escape(content.get("item_count", 0)),
        "{{BODY}}": _render_content(content),
    }
    for marker, value in replacements.items():
        template = template.replace(marker, value)
    return template
