from collections.abc import Sequence
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.collectors.base import ContentRecord
from app.database.models import Author, CollectionRun, ContentItem, Source
from app.utils.fingerprints import text_fingerprint
from app.utils.url_normalization import normalize_url


async def persist_records(session: AsyncSession, records: Sequence[ContentRecord]) -> int:
    """Persist a batch atomically, ignoring URL, source ID, or exact-text duplicates."""
    inserted = 0
    async with session.begin():
        source_cache: dict[str, Source] = {}
        for record in records:
            source = source_cache.get(record.source)
            if source is None:
                source = await session.scalar(select(Source).where(Source.name == record.source))
                if source is None:
                    source_type = record.source.split(":", maxsplit=1)[0]
                    source = Source(name=record.source, source_type=source_type,
                                    endpoint=record.metadata.get("source_endpoint") or str(record.url),
                                    category=str(record.metadata.get("category", "")) or None,
                                    configuration={})
                    session.add(source)
                    await session.flush()
                source_cache[record.source] = source

            author_id = None
            if record.author_name:
                author_insert = insert(Author).values(
                    name=record.author_name,
                    profile_url=str(record.author_url) if record.author_url else None,
                    source=record.source,
                ).on_conflict_do_update(
                    constraint="uq_author_source_name",
                    set_={"profile_url": insert(Author).excluded.profile_url},
                ).returning(Author.id)
                author_id = await session.scalar(author_insert)

            canonical_url = normalize_url(str(record.url))
            fingerprint = text_fingerprint("\n".join(part for part in (record.title or "", record.text) if part))
            statement = insert(ContentItem).values(
                source_id=source.id,
                external_id=record.source_id,
                author_id=author_id,
                canonical_url=canonical_url,
                content_fingerprint=fingerprint,
                title=record.title,
                raw_text=record.text,
                published_at=record.published_at,
                discovered_at=record.discovered_at,
                engagement_metadata=record.engagement,
                category=str(record.metadata.get("category", "")) or None,
            ).on_conflict_do_nothing().returning(ContentItem.id)
            persisted_id = await session.scalar(statement)
            inserted += int(persisted_id is not None)
    return inserted


async def record_collection_run(session: AsyncSession, source: str, started_at: datetime,
                                items_collected: int, error_message: str | None = None) -> None:
    async with session.begin():
        session.add(CollectionRun(
            source=source,
            started_at=started_at,
            completed_at=datetime.now(timezone.utc),
            status="failed" if error_message else "completed",
            items_collected=items_collected,
            error_message=error_message,
        ))
