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
