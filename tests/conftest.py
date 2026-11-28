from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from bookdrill.api.app import create_app
from bookdrill.config import AppConfig
from bookdrill.llm.adapters.fake import FakeProvider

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
    "incidents": {"min_chapter_tokens": 200},
}

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def config() -> AppConfig:
    return AppConfig.model_validate(TEST_CONFIG)


@pytest.fixture
def fakes() -> dict[str, FakeProvider]:
    return {"fake": FakeProvider("fake"), "fake2": FakeProvider("fake2")}


@pytest.fixture
def app(tmp_path: Path, config: AppConfig, fakes: dict[str, FakeProvider]):
    return create_app(config, tmp_path / "data", providers=dict(fakes))


@pytest.fixture
def client(app) -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


@pytest.fixture
def session(app) -> Iterator[Session]:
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


def upload(client: TestClient, path: Path):
    with path.open("rb") as f:
        return client.post("/api/books", files={"file": (path.name, f)})


def wait_job(client: TestClient, job_id: int, timeout: float = 15.0) -> Any:
    import time

    deadline = time.time() + timeout
    while time.time() < deadline:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] not in ("pending", "running"):
            return job
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} did not finish")


@pytest.fixture
def generated(client: TestClient, fixture_files: dict[str, Path]) -> Any:
    """The fixture EPUB, uploaded and fully generated with the fake provider."""
    book = upload(client, fixture_files["epub"]).json()["book"]
    job = client.post(f"/api/books/{book['id']}/generate", json={}).json()
    assert wait_job(client, job["id"])["status"] == "done"
    return client.get(f"/api/books/{book['id']}").json()
