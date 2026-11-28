"""Placement quiz: answer a few existing questions per lesson; lessons you ace are skipped."""

from __future__ import annotations

from dataclasses import dataclass

from sqlmodel import Session, col, select

from bookdrill.config import AppConfig
from bookdrill.core.incidents import chapter_sections
from bookdrill.db.models import Item, Section


def _open_lessons(session: Session, chapter: Section) -> list[Item]:
    section_ids = [s.id for s in chapter_sections(session, chapter)]
    lessons = session.exec(
        select(Item)
        .join(Section, col(Section.id) == Item.section_id)
        .where(
            col(Item.section_id).in_(section_ids),
            Item.type == "lesson",
            Item.status == "active",
            col(Item.opened_at).is_(None),
        )
        .order_by(col(Section.position), col(Item.id))
    ).all()
    return [lsn for lsn in lessons if not lsn.payload.get("skipped")]


def placement_questions(session: Session, chapter: Section, config: AppConfig) -> list[Item]:
    out: list[Item] = []
    for lesson in _open_lessons(session, chapter):
        mcqs = session.exec(
            select(Item)
            .where(Item.parent_id == lesson.id, Item.type == "mcq", Item.status == "active")
            .order_by(col(Item.id))
        ).all()
        out += list(mcqs[: config.placement.per_lesson])
        if len(out) >= config.placement.max_questions:
            break
    return out[: config.placement.max_questions]


@dataclass
class PlacementResult:
    correct: int
    total: int
    skipped_lessons: list[int]


def apply_placement(
    session: Session, chapter: Section, config: AppConfig, answers: dict[int, str]
) -> PlacementResult:
    """Lessons whose sampled questions were all answered correctly are marked skipped."""
    asked = placement_questions(session, chapter, config)
    by_lesson: dict[int, list[bool]] = {}
    correct = 0
    for q in asked:
        if q.id not in answers or q.parent_id is None:
            continue
        try:
            ok = int(answers[q.id]) == int(q.payload["correct_index"])
        except (ValueError, KeyError):
            ok = False
        correct += ok
        by_lesson.setdefault(q.parent_id, []).append(ok)
    skipped = []
    for lesson_id, results in by_lesson.items():
        if results and all(results):
            lesson = session.get(Item, lesson_id)
            if lesson is not None:
                lesson.payload = {**lesson.payload, "skipped": True}
                session.add(lesson)
                skipped.append(lesson_id)
    session.commit()
    total = sum(len(v) for v in by_lesson.values())
    return PlacementResult(correct, total, skipped)
