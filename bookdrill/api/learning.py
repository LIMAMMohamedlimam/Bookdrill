"""Daily session, lessons, reviews, source passages and the roadmap."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, col, func, select

from bookdrill.api.books import get_book_or_404
from bookdrill.api.schemas import (
    CardOut,
    ItemOut,
    LessonOut,
    LessonSummary,
    OpenLessonOut,
    QueueItemOut,
    ReviewIn,
    ReviewOut,
    RoadmapLesson,
    RoadmapSection,
    SourceOut,
    TodayOut,
)
from bookdrill.api.state import AppState, get_session, get_state
from bookdrill.core.learning import (
    LearningError,
    QueueEntry,
    children,
    introduce_lesson,
    lesson_order,
    queue_entries,
    record_review,
    today,
    utc_day_start,
)
from bookdrill.core.scheduler import aware
from bookdrill.db.models import Book, Card, Item, Section

router = APIRouter()


def now_utc() -> datetime:
    return datetime.now(UTC)


def card_out(card: Card) -> CardOut:
    return CardOut(
        id=card.id or 0,
        due=aware(card.due) or card.due,
        state=card.state,
        reps=card.reps,
        lapses=card.lapses,
    )


def item_out(session: Session, item: Item, with_card: bool = True) -> ItemOut:
    card = session.exec(select(Card).where(Card.item_id == item.id)).first() if with_card else None
    return ItemOut(
        id=item.id or 0,
        type=item.type,
        payload=item.payload,
        source_quote=item.source_quote,
        status=item.status,
        card=card_out(card) if card else None,
    )


def queue_out(session: Session, entries: list[QueueEntry]) -> list[QueueItemOut]:
    return [
        QueueItemOut(
            card_id=e.card.id or 0,
            item=item_out(session, e.item),
            section_title=e.section_title,
            book_title=e.book_title,
        )
        for e in entries
    ]


def lesson_summary(session: Session, lesson: Item) -> LessonSummary:
    section = session.get(Section, lesson.section_id)
    assert section is not None
    book = session.get(Book, section.book_id)
    assert book is not None
    return LessonSummary(
        id=lesson.id or 0,
        title=str(lesson.payload.get("title", section.title)),
        section_id=section.id or 0,
        section_title=section.title,
        book_id=book.id or 0,
        book_title=book.title,
        question_count=len(children(session, lesson.id or 0)),
        opened_at=aware(lesson.opened_at),
    )


def _lesson_or_404(session: Session, lesson_id: int) -> Item:
    lesson = session.get(Item, lesson_id)
    if lesson is None or lesson.type != "lesson" or lesson.status != "active":
        raise HTTPException(404, "Lesson not found.")
    return lesson


def lesson_out(session: Session, lesson: Item) -> LessonOut:
    return LessonOut(
        **lesson_summary(session, lesson).model_dump(),
        body=str(lesson.payload.get("body", "")),
        questions=[item_out(session, c) for c in children(session, lesson.id or 0)],
    )


@router.get("/session/today", response_model=TodayOut)
def get_today(
    day_start: datetime | None = None,
    extra: bool = False,
    session: Session = Depends(get_session),
    state: AppState = Depends(get_state),
) -> TodayOut:
    now = now_utc()
    start = aware(day_start) or utc_day_start(now)
    t = today(session, state.config, start, now, extra)
    left = session.exec(
        select(func.count())
        .select_from(Item)
        .where(Item.type == "lesson", Item.status == "active", col(Item.opened_at).is_(None))
    ).one()
    return TodayOut(
        due=queue_out(session, t.due),
        due_total=t.due_total,
        new_lesson=lesson_summary(session, t.new_lesson) if t.new_lesson else None,
        reviewed_today=t.reviewed_today,
        opened_today=t.opened_today,
        lessons_left=int(left),
    )


@router.get("/lessons/{lesson_id}", response_model=LessonOut)
def get_lesson(lesson_id: int, session: Session = Depends(get_session)) -> LessonOut:
    return lesson_out(session, _lesson_or_404(session, lesson_id))


@router.post("/lessons/{lesson_id}/open", response_model=OpenLessonOut)
def open_lesson(lesson_id: int, session: Session = Depends(get_session)) -> OpenLessonOut:
    lesson = _lesson_or_404(session, lesson_id)
    now = now_utc()
    cards = introduce_lesson(session, lesson, now)
    due_now = [c for c in cards if (aware(c.due) or now) <= now]
    return OpenLessonOut(
        lesson=lesson_out(session, lesson),
        queue=queue_out(session, queue_entries(session, due_now)),
    )


@router.post("/reviews", response_model=ReviewOut)
def post_review(
    body: ReviewIn, session: Session = Depends(get_session), state: AppState = Depends(get_state)
) -> ReviewOut:
    now = now_utc()
    try:
        outcome = record_review(
            session,
            state.config,
            body.card_id,
            rating=body.rating,
            answer=body.answer,
            duration_ms=body.duration_ms,
            client_id=body.client_id,
            reviewed_at=body.reviewed_at,
            now=now,
        )
    except LearningError as exc:
        status = 404 if "not found" in str(exc) else 422
        raise HTTPException(status, str(exc)) from exc
    due = aware(outcome.card.due) or now
    reviewed = aware(outcome.review.reviewed_at) or now
    return ReviewOut(
        card=card_out(outcome.card),
        rating=outcome.rating,
        correct=outcome.correct,
        interval_days=round((due - reviewed).total_seconds() / 86400, 4),
    )


@router.get("/items/{item_id}/source", response_model=SourceOut)
def get_source(item_id: int, session: Session = Depends(get_session)) -> SourceOut:
    item = session.get(Item, item_id)
    if item is None:
        raise HTTPException(404, "Item not found.")
    section = session.get(Section, item.section_id)
    assert section is not None
    book = session.get(Book, section.book_id)
    assert book is not None
    src = item.payload.get("source") or {}
    start = int(src.get("start", 0)) if isinstance(src, dict) else 0
    end = int(src.get("end", len(section.text))) if isinstance(src, dict) else len(section.text)
    start, end = max(0, min(start, len(section.text))), max(0, min(end, len(section.text)))
    return SourceOut(
        item_id=item.id or 0,
        book_title=book.title,
        section_title=section.title,
        ref=section.ref,
        text=section.text,
        start=start,
        end=max(start, end),
    )


@router.get("/books/{book_id}/roadmap", response_model=list[RoadmapSection])
def get_roadmap(book_id: int, session: Session = Depends(get_session)) -> list[RoadmapSection]:
    get_book_or_404(session, book_id)
    now = now_utc()
    sections: dict[int, RoadmapSection] = {}
    for lesson in session.exec(lesson_order().where(Section.book_id == book_id)):
        section = session.get(Section, lesson.section_id)
        assert section is not None and section.id is not None
        kids = children(session, lesson.id or 0)
        kid_ids = [k.id for k in kids]
        due = session.exec(
            select(func.count())
            .select_from(Card)
            .where(col(Card.item_id).in_(kid_ids), Card.due <= now)
        ).one()
        status = (
            "skipped"
            if lesson.payload.get("skipped")
            else ("seen" if lesson.opened_at is not None else "new")
        )
        entry = sections.setdefault(
            section.id,
            RoadmapSection(
                section_id=section.id, title=section.title, level=section.level, lessons=[]
            ),
        )
        entry.lessons.append(
            RoadmapLesson(
                id=lesson.id or 0,
                title=str(lesson.payload.get("title", section.title)),
                status=status,
                questions=len(kids),
                due=int(due),
            )
        )
    return list(sections.values())
