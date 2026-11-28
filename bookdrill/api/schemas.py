"""Request and response bodies."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class SectionOut(BaseModel):
    id: int
    parent_id: int | None
    position: int
    level: int
    title: str
    enabled: bool
    ref: str | None
    token_count: int
    chunk_count: int
    item_count: int
    lesson_count: int
    too_short: bool  # below chunking.min_section_tokens: generation skips it


class BookSummary(BaseModel):
    id: int
    title: str
    author: str | None
    format: str
    created_at: datetime
    section_count: int
    enabled_count: int
    generated_count: int  # sections with at least one lesson


class BookOut(BookSummary):
    sections: list[SectionOut]
    active_job_id: int | None = None


class UploadOut(BaseModel):
    book: BookOut
    created: bool


class SectionDetail(SectionOut):
    text: str


class SectionPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    enabled: bool | None = None
    action: Literal["merge_next", "split"] | None = None
    split_at: int | None = Field(default=None, ge=1)  # char offset in the section text
    split_title: str | None = Field(default=None, max_length=300)


class GenerateRequest(BaseModel):
    section_ids: list[int] | None = None  # None = every enabled section
    cap_usd: float | None = Field(default=None, ge=0)  # lower than the config cap only


class RoleEstimateOut(BaseModel):
    role: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    price_known: bool


class EstimateOut(BaseModel):
    sections: int
    chunks: int
    cached_chunks: int
    skipped_short: int
    incident_chapters: int
    roles: list[RoleEstimateOut]
    total_usd: float
    cap_usd: float
    warnings: list[str]
    can_start: bool


class JobOut(BaseModel):
    id: int
    book_id: int
    kind: str
    status: str
    progress: int
    total: int
    spent_usd: float
    cap_usd: float
    error: str | None
    stats: dict[str, int]
    created_at: datetime
    finished_at: datetime | None


class ProviderHealthOut(BaseModel):
    name: str
    adapter: str
    roles: list[str]
    ok: bool
    latency_ms: int | None
    error: str | None
    missing_key: str | None


class CostLine(BaseModel):
    key: str
    calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: float


class CostsOut(BaseModel):
    total_usd: float
    last_30_days_usd: float
    calls: int
    cache_hits: int
    failed_calls: int
    by_role: list[CostLine]
    by_model: list[CostLine]


class CardOut(BaseModel):
    id: int
    due: datetime
    state: int
    reps: int
    lapses: int


class ItemOut(BaseModel):
    id: int
    type: str
    payload: dict[str, object]
    source_quote: str | None
    status: str
    card: CardOut | None = None


class QueueItemOut(BaseModel):
    card_id: int
    item: ItemOut
    section_title: str
    book_title: str


class LessonSummary(BaseModel):
    id: int
    title: str
    section_id: int
    section_title: str
    book_id: int
    book_title: str
    question_count: int
    opened_at: datetime | None


class LessonOut(LessonSummary):
    body: str
    questions: list[ItemOut]


class TodayOut(BaseModel):
    due: list[QueueItemOut]
    due_total: int
    new_lesson: LessonSummary | None
    reviewed_today: int
    opened_today: int
    lessons_left: int  # not yet opened, in all books


class OpenLessonOut(BaseModel):
    lesson: LessonOut
    queue: list[QueueItemOut]  # its questions, due now


class ReviewIn(BaseModel):
    card_id: int
    rating: int | None = Field(default=None, ge=1, le=4)
    answer: str | None = Field(default=None, max_length=5000)
    duration_ms: int | None = Field(default=None, ge=0)
    client_id: str | None = Field(default=None, max_length=64)
    reviewed_at: datetime | None = None


class ReviewOut(BaseModel):
    card: CardOut
    rating: int
    correct: bool | None
    interval_days: float


class SourceOut(BaseModel):
    item_id: int
    book_title: str
    section_title: str
    ref: str | None
    text: str
    start: int
    end: int


class RoadmapLesson(BaseModel):
    id: int
    title: str
    status: Literal["new", "seen", "skipped"]
    questions: int
    due: int


class RoadmapIncident(BaseModel):
    id: int
    title: str
    status: Literal["locked", "ready", "played"]  # locked = chapter lessons not all opened yet


class RoadmapSection(BaseModel):
    section_id: int
    title: str
    level: int
    lessons: list[RoadmapLesson]
    incidents: list[RoadmapIncident] = Field(default_factory=list)


class FlagIn(BaseModel):
    reason: str | None = Field(default=None, max_length=500)
    regenerate: bool = False


class FlagOut(BaseModel):
    flagged: list[int]
    job: JobOut | None = None


class GradeIn(BaseModel):
    answer: str = Field(min_length=1, max_length=5000)


class GradeOut(BaseModel):
    verdict: Literal["correct", "partial", "wrong"]
    feedback: str
    missing: list[str]
    suggested_rating: int


class PlacementChapter(BaseModel):
    chapter_id: int
    title: str
    lessons_left: int
    questions: int


class PlacementQuiz(BaseModel):
    chapter_id: int
    title: str
    questions: list[ItemOut]


class PlacementAnswer(BaseModel):
    item_id: int
    answer: str


class PlacementIn(BaseModel):
    answers: list[PlacementAnswer]


class PlacementOut(BaseModel):
    correct: int
    total: int
    skipped_lessons: list[int]


class StatsOut(BaseModel):
    streak_days: int
    reviewed_today: bool
    due_now: int
    reviews_today: int
    reviews_total: int
    retention_pct: float | None
    lessons_opened: int
    lessons_total: int
    items_seen: int
    flagged: int
    flag_rate_pct: float | None
    verify_first_pass_pct: float | None
    spend_total_usd: float
