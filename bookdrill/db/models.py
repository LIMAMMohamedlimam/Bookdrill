"""SQLModel tables. Every change here needs an Alembic migration (docs/05-data-api.md)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(UTC)


class Book(SQLModel, table=True):
    __tablename__ = "books"
    id: int | None = Field(default=None, primary_key=True)
    title: str
    author: str | None = None
    format: str  # "epub" | "pdf"
    file_path: str
    file_hash: str = Field(index=True)
    created_at: datetime = Field(default_factory=utcnow)


class Section(SQLModel, table=True):
    __tablename__ = "sections"
    id: int | None = Field(default=None, primary_key=True)
    book_id: int = Field(foreign_key="books.id", index=True)
    parent_id: int | None = Field(default=None, foreign_key="sections.id")
    position: int  # order within the book (depth-first)
    level: int = 0  # 0 = chapter, 1 = section, 2 = sub-section
    title: str
    text: str = ""
    char_start: int = 0  # offsets into the book's full extracted text
    char_end: int = 0
    ref: str | None = None  # page number (PDF) or document href/anchor (EPUB)
    enabled: bool = True


class Chunk(SQLModel, table=True):
    __tablename__ = "chunks"
    id: int | None = Field(default=None, primary_key=True)
    section_id: int = Field(foreign_key="sections.id", index=True)
    position: int
    text: str
    char_start: int  # offsets into the section text
    char_end: int
    token_count: int
    chunk_hash: str = Field(index=True)


class Item(SQLModel, table=True):
    __tablename__ = "items"
    id: int | None = Field(default=None, primary_key=True)
    section_id: int = Field(foreign_key="sections.id", index=True)
    chunk_id: int | None = Field(default=None, foreign_key="chunks.id", index=True)
    parent_id: int | None = Field(default=None, foreign_key="items.id")  # e.g. MCQ → its lesson
    type: str  # lesson | mcq | flashcard | open | diagram | diagram_q | incident | placement
    payload: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    source_quote: str | None = None
    status: str = "active"  # active | flagged | rejected | failed
    verify_reason: str | None = None
    prompt_version: str
    model: str
    cache_key: str = Field(index=True)
    opened_at: datetime | None = None  # lessons: first time you opened it
    created_at: datetime = Field(default_factory=utcnow)


class Card(SQLModel, table=True):
    __tablename__ = "cards"
    id: int | None = Field(default=None, primary_key=True)
    item_id: int = Field(foreign_key="items.id", index=True, unique=True)
    state: int = 1  # fsrs.State: 1 learning, 2 review, 3 relearning
    step: int | None = 0
    stability: float | None = None
    difficulty: float | None = None
    due: datetime = Field(default_factory=utcnow, index=True)
    reps: int = 0
    lapses: int = 0
    last_review: datetime | None = None


class Review(SQLModel, table=True):
    __tablename__ = "reviews"
    id: int | None = Field(default=None, primary_key=True)
    card_id: int = Field(foreign_key="cards.id", index=True)
    rating: int  # 1 Again, 2 Hard, 3 Good, 4 Easy
    answer: str | None = None
    correct: bool | None = None
    duration_ms: int | None = None
    client_id: str | None = Field(default=None, index=True, unique=True)  # offline sync dedupe
    reviewed_at: datetime = Field(default_factory=utcnow, index=True)


class Job(SQLModel, table=True):
    __tablename__ = "jobs"
    id: int | None = Field(default=None, primary_key=True)
    book_id: int = Field(foreign_key="books.id", index=True)
    kind: str  # generate | regenerate
    status: str = "pending"  # pending | running | done | failed | stopped
    progress: int = 0
    total: int = 0
    params: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    spent_usd: float = 0.0
    error: str | None = None
    created_at: datetime = Field(default_factory=utcnow)
    finished_at: datetime | None = None


class LLMCall(SQLModel, table=True):
    __tablename__ = "llm_calls"
    id: int | None = Field(default=None, primary_key=True)
    job_id: int | None = Field(default=None, foreign_key="jobs.id", index=True)
    role: str
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0
    cache_hit: bool = False
    prompt_hash: str = ""
    error: str | None = None
    created_at: datetime = Field(default_factory=utcnow, index=True)
