"""Grading of free-text "explain why" answers (role: grade)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class GradeOutput(BaseModel):
    verdict: Literal["correct", "partial", "wrong"]
    feedback: str = Field(description="One or two sentences for the learner.")
    missing: list[str] = Field(default_factory=list, description="Key points the answer missed.")


VERDICT_RATING = {"correct": 3, "partial": 2, "wrong": 1}  # Good, Hard, Again
