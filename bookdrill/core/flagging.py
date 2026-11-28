"""Flag a wrong item, and regenerate it as a background job."""

from __future__ import annotations

from sqlmodel import Session, select

from bookdrill.core.incidents import IncidentGenerator
from bookdrill.core.pipeline import ChunkOutcome, Pipeline
from bookdrill.db.models import Item

REGENERATABLE = {"lesson", "mcq", "flashcard", "open", "diagram", "diagram_q", "incident"}


class FlagError(Exception):
    pass


def flag_item(session: Session, item: Item, reason: str | None) -> list[Item]:
    """Hide an item. A flagged lesson takes its questions with it. Returns what was flagged."""
    if item.status != "active":
        raise FlagError("Only active items can be flagged.")
    if item.type not in REGENERATABLE:
        raise FlagError(f"A {item.type} can't be flagged.")
    flagged = [item]
    if item.type == "lesson":
        flagged += list(
            session.exec(select(Item).where(Item.parent_id == item.id, Item.status == "active"))
        )
    for it in flagged:
        it.status = "flagged"
        it.verify_reason = f"flagged: {reason}" if reason else "flagged"
        session.add(it)
    session.commit()
    return flagged


async def regenerate(
    pipeline: Pipeline, incidents: IncidentGenerator, item_id: int, reason: str, job_id: int
) -> ChunkOutcome:
    with Session(pipeline.engine) as s:
        item = s.get(Item, item_id)
        if item is None:
            return ChunkOutcome("failed", error="item not found")
        kind, chunk_id, section_id = item.type, item.chunk_id, item.section_id
    if kind == "lesson" and chunk_id is not None:
        return await pipeline.process_chunk(chunk_id, job_id)  # flagged items aren't a cache hit
    if kind == "incident":
        return await incidents.process_chapter(section_id, job_id)
    return await pipeline.regenerate_item(item_id, reason, job_id)
