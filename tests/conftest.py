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
