from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi.testclient import TestClient
from sqlmodel import SQLModel

from bookdrill.api.app import create_app
from bookdrill.config import AppConfig


def test_healthz(client: TestClient) -> None:
    res = client.get("/api/healthz")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_migrations_match_models(app) -> None:  # type: ignore[no-untyped-def]
    engine = app.state.bookdrill.engine
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), SQLModel.metadata)
    assert diff == []


def test_token_required_when_configured(
    tmp_path: Path, config: AppConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BD_TOKEN", "s3cret")
    config = config.model_copy(update={"auth_token_env": "BD_TOKEN"})
    with TestClient(create_app(config, tmp_path / "d")) as c:
        assert c.get("/api/healthz").status_code == 200
        assert c.get("/api/books").status_code == 401
        res = c.get("/api/books", headers={"Authorization": "Bearer s3cret"})
        assert res.status_code != 401
