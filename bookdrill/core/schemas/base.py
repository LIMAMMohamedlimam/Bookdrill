"""Shared base for items that carry a source quote."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

SOURCE_QUOTE_MAX_WORDS = 25  # PRD: one short quote per item


class Sourced(BaseModel):
    source_quote: str = Field(
        description="Words copied exactly from the text that support the answer, at most 25 words."
    )

    @field_validator("source_quote")
    @classmethod
    def _short_quote(cls, v: str) -> str:
        v = v.strip().strip('"“”')
        if not v:
            raise ValueError("source_quote must not be empty")
        if len(v.split()) > SOURCE_QUOTE_MAX_WORDS:
            raise ValueError(f"source_quote must be at most {SOURCE_QUOTE_MAX_WORDS} words")
        return v
