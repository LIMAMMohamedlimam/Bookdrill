"""The learning loop: introduce lessons, build today's session, record reviews."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlmodel import Session, col, func, select
from sqlmodel.sql.expression import SelectOfScalar

from bookdrill.config import AppConfig
from bookdrill.core.pipeline import CARD_TYPES
from bookdrill.core.scheduler import AGAIN, GOOD, apply_review, aware, make_scheduler
from bookdrill.db.models import Book, Card, Chunk, Item, Review, Section

MAX_REVIEW_BACKDATE = timedelta(days=7)  # offline reviews older than this are dated now


class LearningError(Exception):
    pass


@dataclass
class QueueEntry:
    card: Card
    item: Item
    section_title: str
    book_title: str


@dataclass
class Today:
    due: list[QueueEntry]
    due_total: int
    new_lesson: Item | None
    new_lesson_context: tuple[str, str] | None  # section title, book title
    reviewed_today: int
    opened_today: int
    extra: dict[str, Any] = field(default_factory=dict)


def _context(session: Session, section_id: int) -> tuple[str, str]:
    section = session.get(Section, section_id)
    book = session.get(Book, section.book_id) if section else None
    return (section.title if section else "", book.title if book else "")


def lesson_order() -> SelectOfScalar[Item]:
    """Lessons in book order: book upload order, section position, chunk position."""
    return (
        select(Item)
        .join(Section, col(Section.id) == Item.section_id)
        .join(Book, col(Book.id) == Section.book_id)
        .outerjoin(Chunk, col(Chunk.id) == Item.chunk_id)
        .where(Item.type == "lesson", Item.status == "active")
        .order_by(col(Book.created_at), col(Section.position), col(Chunk.position), col(Item.id))
    )


def next_lesson(session: Session) -> Item | None:
    query = lesson_order().where(col(Item.opened_at).is_(None), col(Section.enabled).is_(True))
    skipped = col(Item.payload)["skipped"].as_boolean()
    query = query.where((skipped.is_(None)) | (skipped.is_(False)))
    return session.exec(query).first()


def children(session: Session, lesson_id: int) -> list[Item]:
    return list(
        session.exec(
            select(Item)
            .where(Item.parent_id == lesson_id, Item.status == "active")
            .order_by(col(Item.id))
        )
    )


def introduce_lesson(session: Session, lesson: Item, now: datetime) -> list[Card]:
    """Mark a lesson opened and create a card (due now) for each of its questions."""
    if lesson.type != "lesson":
        raise LearningError("Only lessons can be opened.")
    if lesson.opened_at is None:
        lesson.opened_at = now
        session.add(lesson)
    cards = []
    for child in children(session, lesson.id or 0):
        if child.type not in CARD_TYPES:
            continue
        card = session.exec(select(Card).where(Card.item_id == child.id)).first()
        if card is None:
            card = Card(item_id=child.id or 0, due=now)
            session.add(card)
        cards.append(card)
    session.commit()
    for c in cards:
        session.refresh(c)
    return cards


def queue_entries(session: Session, cards: list[Card]) -> list[QueueEntry]:
    out = []
    for card in cards:
        item = session.get(Item, card.item_id)
        if item is None or item.status != "active":
            continue
        section_title, book_title = _context(session, item.section_id)
        out.append(QueueEntry(card, item, section_title, book_title))
    return out


def today(
    session: Session, config: AppConfig, day_start: datetime, now: datetime, extra: bool = False
) -> Today:
    due_filter = (
        select(Card)
        .join(Item, col(Item.id) == Card.item_id)
        .where(Card.due <= now, Item.status == "active")
    )
    due_cards = list(
        session.exec(due_filter.order_by(col(Card.due)).limit(config.session.max_due_cards))
    )
    due_total = session.exec(
        select(func.count())
        .select_from(Card)
        .join(Item, col(Item.id) == Card.item_id)
        .where(Card.due <= now, Item.status == "active")
    ).one()
    opened_today = session.exec(
        select(func.count())
        .select_from(Item)
        .where(Item.type == "lesson", col(Item.opened_at) >= day_start)
    ).one()
    reviewed_today = session.exec(
        select(func.count()).select_from(Review).where(Review.reviewed_at >= day_start)
    ).one()
    lesson = None
    if extra or opened_today < config.session.new_lessons_per_day:
        lesson = next_lesson(session)
    return Today(
        due=queue_entries(session, due_cards),
        due_total=int(due_total),
        new_lesson=lesson,
        new_lesson_context=_context(session, lesson.section_id) if lesson else None,
        reviewed_today=int(reviewed_today),
        opened_today=int(opened_today),
    )


@dataclass
class ReviewOutcome:
    card: Card
    review: Review
    correct: bool | None
    rating: int


def record_review(
    session: Session,
    config: AppConfig,
    card_id: int,
    *,
    rating: int | None,
    answer: str | None,
    duration_ms: int | None,
    client_id: str | None,
    reviewed_at: datetime | None,
    now: datetime,
) -> ReviewOutcome:
    if client_id:
        prior = session.exec(select(Review).where(Review.client_id == client_id)).first()
        if prior is not None:  # an offline review sent twice
            card = session.get(Card, prior.card_id)
            assert card is not None
            return ReviewOutcome(card, prior, prior.correct, prior.rating)
    card = session.get(Card, card_id)
    if card is None:
        raise LearningError("Card not found.")
    item = session.get(Item, card.item_id)
    if item is None:
        raise LearningError("Card not found.")

    correct: bool | None = None
    if item.type in {"mcq", "diagram_q", "placement"}:
        try:
            correct = answer is not None and int(answer) == int(item.payload["correct_index"])
        except (ValueError, KeyError):
            correct = False
        if not correct:
            rating = AGAIN  # a wrong answer is always Again
        elif rating is None or rating == AGAIN:
            rating = GOOD
    if rating is None:
        raise LearningError("A rating (1–4) is required for this card.")

    when = aware(reviewed_at) or now
    if when > now or now - when > MAX_REVIEW_BACKDATE:
        when = now
    apply_review(make_scheduler(config.session.desired_retention), card, rating, when)
    review = Review(
        card_id=card.id or 0,
        rating=rating,
        answer=answer,
        correct=correct,
        duration_ms=duration_ms,
        client_id=client_id,
        reviewed_at=when,
    )
    session.add_all([card, review])
    session.commit()
    session.refresh(card)
    session.refresh(review)
    return ReviewOutcome(card, review, correct, rating)


def utc_day_start(now: datetime) -> datetime:
    return now.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
