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
