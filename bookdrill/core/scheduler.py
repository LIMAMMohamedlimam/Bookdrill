"""FSRS scheduling via the fsrs package, with default parameters (ADR-0004)."""

from __future__ import annotations

from datetime import UTC, datetime

from fsrs import Card as FsrsCard
from fsrs import Rating, Scheduler, State

from bookdrill.db.models import Card

AGAIN, HARD, GOOD, EASY = 1, 2, 3, 4


def make_scheduler(desired_retention: float = 0.9) -> Scheduler:
    return Scheduler(desired_retention=desired_retention, enable_fuzzing=False)


def aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def to_fsrs(card: Card) -> FsrsCard:
    return FsrsCard(
        card_id=card.id or 0,
        state=State(card.state),
        step=card.step,
        stability=card.stability,
        difficulty=card.difficulty,
        due=aware(card.due),
        last_review=aware(card.last_review),
    )


def apply_review(scheduler: Scheduler, card: Card, rating: int, when: datetime) -> Card:
    """Update `card` in place with the result of one review."""
    was_review = card.state == State.Review.value
    new, _log = scheduler.review_card(to_fsrs(card), Rating(rating), when)
    card.state = int(new.state.value)
    card.step = new.step
    card.stability = new.stability
    card.difficulty = new.difficulty
    card.due = new.due
    card.last_review = new.last_review
    card.reps += 1
    if rating == AGAIN and was_review:
        card.lapses += 1
    return card


def retrievability(scheduler: Scheduler, card: Card, now: datetime) -> float | None:
    if card.stability is None or card.last_review is None:
        return None
    return float(scheduler.get_card_retrievability(to_fsrs(card), now))
