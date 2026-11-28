"""Streak, due counts, retention and quality numbers for the Stats screen."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlmodel import Session, col, func, select

from bookdrill.core.scheduler import aware
from bookdrill.db.models import Card, Item, LLMCall, Review

RETENTION_WINDOW = timedelta(days=30)


@dataclass
class Stats:
    streak_days: int
    reviewed_today: bool
    due_now: int
    reviews_today: int
    reviews_total: int
    retention_pct: float | None  # share of non-first reviews in 30 days not rated Again
    lessons_opened: int
    lessons_total: int
    items_seen: int
    flagged: int
    flag_rate_pct: float | None
    verify_first_pass_pct: float | None
    spend_total_usd: float


def _local_day(dt: datetime, offset: timedelta) -> date:
    return ((aware(dt) or dt) + offset).date()


def streak(days: set[date], today: date) -> int:
    """Consecutive days with a review, ending today (or yesterday if not yet today)."""
    day = today if today in days else today - timedelta(days=1)
    n = 0
    while day in days:
        n += 1
        day -= timedelta(days=1)
    return n


def compute_stats(session: Session, now: datetime, tz_offset_min: int = 0) -> Stats:
    offset = timedelta(minutes=tz_offset_min)
    today = _local_day(now, offset)
    reviews = list(session.exec(select(Review).order_by(col(Review.reviewed_at))))
    days = {_local_day(r.reviewed_at, offset) for r in reviews}

    seen_cards: set[int] = set()
    kept = lapsed = 0
    since = now - RETENTION_WINDOW
    for r in reviews:
        if r.card_id in seen_cards and (aware(r.reviewed_at) or now) >= since:
            if r.rating > 1:
                kept += 1
            else:
                lapsed += 1
        seen_cards.add(r.card_id)

    due_now = session.exec(
        select(func.count())
        .select_from(Card)
        .join(Item, col(Item.id) == Card.item_id)
        .where(Card.due <= now, Item.status == "active")
    ).one()
    lessons_total = session.exec(
        select(func.count()).select_from(Item).where(Item.type == "lesson", Item.status == "active")
    ).one()
    lessons_opened = session.exec(
        select(func.count())
        .select_from(Item)
        .where(Item.type == "lesson", col(Item.opened_at).is_not(None))
    ).one()
    reviewed_items = session.exec(
        select(func.count(func.distinct(Card.item_id))).join(Review, col(Review.card_id) == Card.id)
    ).one()
    items_seen = int(reviewed_items) + int(lessons_opened)
    flagged = session.exec(
        select(func.count()).select_from(Item).where(Item.status == "flagged")
    ).one()
    verified_types = ["lesson", "mcq", "flashcard", "open", "diagram", "incident"]
    verified = session.exec(select(Item.payload).where(col(Item.type).in_(verified_types))).all()
    firsts = [p.get("verify", {}).get("first") for p in verified if isinstance(p, dict)]
    firsts = [f for f in firsts if f]
    spend = session.exec(select(func.sum(LLMCall.cost_usd))).one() or 0.0
    return Stats(
        streak_days=streak(days, today),
        reviewed_today=today in days,
        due_now=int(due_now),
        reviews_today=sum(1 for r in reviews if _local_day(r.reviewed_at, offset) == today),
        reviews_total=len(reviews),
        retention_pct=round(100 * kept / (kept + lapsed), 1) if kept + lapsed else None,
        lessons_opened=int(lessons_opened),
        lessons_total=int(lessons_total),
        items_seen=items_seen,
        flagged=int(flagged),
        flag_rate_pct=round(100 * int(flagged) / items_seen, 1) if items_seen else None,
        verify_first_pass_pct=(
            round(100 * firsts.count("pass") / len(firsts), 1) if firsts else None
        ),
        spend_total_usd=round(float(spend), 4),
    )


def utc_now() -> datetime:
    return datetime.now(UTC)
