"""API server for Playwright: a throwaway data dir and the fake LLM provider.

Run: uv run python -m tests.e2e_server --port 8765
"""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import uvicorn
from fastapi import APIRouter, FastAPI
from sqlmodel import Session, delete, select

from bookdrill.api.app import create_app
from bookdrill.config import AppConfig
from bookdrill.core.books import delete_book
from bookdrill.db.models import Book, Job, LLMCall
from tests.conftest import TEST_CONFIG


def add_reset(app: FastAPI) -> None:
    """Test-only: wipe all books, jobs and calls so each e2e test starts clean."""
    router = APIRouter()

    @router.post("/api/_test/reset", status_code=204)
    def reset() -> None:
        state = app.state.bookdrill
        with Session(state.engine) as s:
            for book in s.exec(select(Book)).all():
                delete_book(s, book)
            s.exec(delete(LLMCall))
            s.exec(delete(Job))
            s.commit()

    app.include_router(router)


def build_app(data_dir: Path) -> FastAPI:
    app = create_app(AppConfig.model_validate(TEST_CONFIG), data_dir)
    add_reset(app)
    return app


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    data_dir = Path(tempfile.mkdtemp(prefix="bookdrill-e2e-"))
    uvicorn.run(build_app(data_dir), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
