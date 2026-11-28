from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from bookdrill.api.app import create_app
from bookdrill.config import AppConfig

TEST_CONFIG = {
    "providers": {
        "fake": {"adapter": "fake"},
        "fake2": {"adapter": "fake"},
    },
    "roles": {
        "generate": {"provider": "fake", "model": "fake-gen"},
        "verify": {"provider": "fake", "model": "fake-verify"},
        "grade": {"provider": "fake", "model": "fake-grade"},
        "fallback": ["fake2"],
    },
    "pricing": {
        "fake-gen": {"input": 1.0, "output": 2.0},
        "fake-verify": {"input": 3.0, "output": 15.0},
    },
    "llm": {"backoff_base_s": 0.0, "max_retries": 2},
    "chunking": {"min_section_tokens": 50},
}

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def config() -> AppConfig:
    return AppConfig.model_validate(TEST_CONFIG)


@pytest.fixture
def app(tmp_path: Path, config: AppConfig):  # type: ignore[no-untyped-def]
    return create_app(config, tmp_path / "data")


@pytest.fixture
def client(app) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    with TestClient(app) as c:
        yield c


@pytest.fixture
def session(app) -> Iterator[Session]:  # type: ignore[no-untyped-def]
    with Session(app.state.bookdrill.engine) as s:
        yield s


@pytest.fixture(scope="session")
def fixture_files(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    from tests.fixtures.books import build_epub, build_pdf, build_scanned_pdf

    d = tmp_path_factory.mktemp("books")
    return {
        "epub": build_epub(d / "notes.epub"),
        "pdf": build_pdf(d / "notes.pdf"),
        "pdf_no_outline": build_pdf(d / "notes-plain.pdf", outline=False),
        "scanned": build_scanned_pdf(d / "scan.pdf"),
    }


def upload(client: TestClient, path: Path):  # type: ignore[no-untyped-def]
    with path.open("rb") as f:
        return client.post("/api/books", files={"file": (path.name, f)})
