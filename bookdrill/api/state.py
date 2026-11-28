"""Shared app state: config, database engine, data dir."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fastapi import Request
from sqlalchemy.engine import Engine
from sqlmodel import Session

from bookdrill.config import AppConfig
from bookdrill.core.jobs import JobRunner
from bookdrill.core.pipeline import Pipeline, Recorder
from bookdrill.llm.router import LLMRouter


@dataclass
class AppState:
    config: AppConfig
    data_dir: Path
    engine: Engine
    router: LLMRouter
    pipeline: Pipeline
    runner: JobRunner
    extras: dict[str, Any] = field(default_factory=dict)

    @property
    def books_dir(self) -> Path:
        return self.data_dir / "books"

    def pipeline_recorder(self) -> Recorder:
        """Logs calls made outside a job (grading) to llm_calls."""
        return Recorder(self.engine, None)


def get_state(request: Request) -> AppState:
    state: AppState = request.app.state.bookdrill
    return state


def get_session(request: Request) -> Iterator[Session]:
    with Session(get_state(request).engine) as session:
        yield session
