"""API server for Playwright: throwaway data dir, fake LLM provider, seeded sample book.

Run: uv run python -m tests.e2e_server --port 8765
"""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import uvicorn

from bookdrill.api.app import create_app
from bookdrill.config import AppConfig
from tests.conftest import TEST_CONFIG


def build_app(data_dir: Path):  # type: ignore[no-untyped-def]
    app = create_app(AppConfig.model_validate(TEST_CONFIG), data_dir)
    try:
        from tests.seed import seed_sample_book
    except ImportError:  # seeding arrives with the learning loop
        return app
    seed_sample_book(app)
    return app


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    data_dir = Path(tempfile.mkdtemp(prefix="bookdrill-e2e-"))
    uvicorn.run(build_app(data_dir), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
