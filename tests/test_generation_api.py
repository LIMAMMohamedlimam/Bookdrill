from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, col, func, select

from bookdrill.api.app import create_app
from bookdrill.config import AppConfig
from bookdrill.db.models import Item, Job
from bookdrill.llm.adapters.fake import FakeProvider
from tests.conftest import upload


def _book(client: TestClient, fixture_files: dict[str, Path]) -> Any:
    return upload(client, fixture_files["epub"]).json()["book"]


def _wait(client: TestClient, job_id: int, timeout: float = 10.0) -> Any:
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] not in ("pending", "running"):
            return job
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} did not finish: {job}")


def test_estimate_lists_tokens_and_cost(client: TestClient, fixture_files: dict[str, Path]) -> None:
    book = _book(client, fixture_files)
    est = client.post(f"/api/books/{book['id']}/estimate", json={}).json()
    assert est["sections"] == 5  # 7 enabled, 2 chapter intros too short
    assert est["skipped_short"] == 2
    assert est["cached_chunks"] == 0
    roles = {r["role"]: r for r in est["roles"]}
    assert roles["generate"]["model"] == "fake-gen" and roles["generate"]["input_tokens"] > 0
    assert est["total_usd"] > 0 and est["can_start"] is True
    assert any("short section" in w for w in est["warnings"])


def test_generate_job_runs_and_rerun_makes_zero_calls(
    client: TestClient, fixture_files: dict[str, Path], fakes: dict[str, FakeProvider]
) -> None:
    book = _book(client, fixture_files)
    job = client.post(f"/api/books/{book['id']}/generate", json={}).json()
    assert job["status"] == "pending" and job["total"] == 7  # 5 chunks + 2 chapters
    done = _wait(client, job["id"])
    assert done["status"] == "done", done
    assert done["progress"] == 7 and done["stats"]["items"] == 52  # 50 + 2 incidents
    assert done["spent_usd"] > 0
    refreshed = client.get(f"/api/books/{book['id']}").json()
    assert refreshed["generated_count"] == 5

    calls = len(fakes["fake"].calls)
    est = client.post(f"/api/books/{book['id']}/estimate", json={}).json()
    assert est["cached_chunks"] == 5 and est["total_usd"] == 0
    assert est["incident_chapters"] == 2
    again = _wait(client, client.post(f"/api/books/{book['id']}/generate", json={}).json()["id"])
    assert again["status"] == "done" and again["spent_usd"] == 0
    assert len(fakes["fake"].calls) == calls

    costs = client.get("/api/costs").json()
    assert costs["calls"] == calls and costs["cache_hits"] == 7
    assert {line["key"] for line in costs["by_role"]} == {"generate", "verify"}


def test_spend_cap_blocks_the_job(client: TestClient, fixture_files: dict[str, Path]) -> None:
    book = _book(client, fixture_files)
    est = client.post(f"/api/books/{book['id']}/estimate", json={"cap_usd": 0.0001}).json()
    assert est["can_start"] is False and any("spend cap" in w for w in est["warnings"])
    res = client.post(f"/api/books/{book['id']}/generate", json={"cap_usd": 0.0001})
    assert res.status_code == 409 and "spend cap" in res.json()["detail"]


def test_missing_key_blocks_the_job(
    tmp_path: Path, fixture_files: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("BD_MISSING", raising=False)
    config = AppConfig.model_validate(
        {
            "providers": {"c": {"adapter": "anthropic", "api_key_env": "BD_MISSING"}},
            "roles": {r: {"provider": "c", "model": "m"} for r in ("generate", "verify", "grade")},
            "chunking": {"min_section_tokens": 50},
        }
    )
    with TestClient(create_app(config, tmp_path / "d")) as c:
        book = _book(c, fixture_files)
        res = c.post(f"/api/books/{book['id']}/generate", json={})
        assert res.status_code == 409 and "Set BD_MISSING" in res.json()["detail"]
        health = c.get("/api/providers/health").json()
        assert health[0]["ok"] is False and health[0]["missing_key"] == "BD_MISSING"


def test_selected_sections_only(client: TestClient, fixture_files: dict[str, Path]) -> None:
    book = _book(client, fixture_files)
    leaders = next(s for s in book["sections"] if s["title"] == "Leaders and Followers")
    job = client.post(
        f"/api/books/{book['id']}/generate", json={"section_ids": [leaders["id"]]}
    ).json()
    assert job["total"] == 2  # its chunk + its chapter's incident
    assert _wait(client, job["id"])["status"] == "done"


def _app_without_worker(tmp_path: Path, config: AppConfig, fakes: dict[str, FakeProvider]):
    return create_app(config, tmp_path / "d", providers=dict(fakes), run_jobs=False)


def test_resume_after_crash_has_no_duplicates(
    tmp_path: Path,
    config: AppConfig,
    fakes: dict[str, FakeProvider],
    fixture_files: dict[str, Path],
) -> None:
    app = _app_without_worker(tmp_path, config, fakes)
    state = app.state.bookdrill
    with TestClient(app) as c:
        book = _book(c, fixture_files)
        job_id = c.post(f"/api/books/{book['id']}/generate", json={}).json()["id"]

    real = state.pipeline.process_chunk
    seen: list[int] = []
    third_started = asyncio.Event()

    async def crash_on_third(chunk_id: int, job: int | None = None):
        seen.append(chunk_id)
        if len(seen) >= 3:  # the process dies here: this chunk and the rest never finish
            third_started.set()
            await asyncio.sleep(3600)
        return await real(chunk_id, job)

    state.pipeline.process_chunk = crash_on_third
    state.config.jobs.concurrency = 1

    async def run_then_die() -> None:
        task = asyncio.create_task(state.runner.run_job(job_id))
        await asyncio.wait_for(third_started.wait(), 10)
        task.cancel()

    asyncio.run(run_then_die())
    with Session(state.engine) as s:
        assert s.get(Job, job_id).status == "running"  # type: ignore[union-attr]
        lessons_before = s.exec(
            select(func.count()).select_from(Item).where(Item.type == "lesson")
        ).one()
    assert lessons_before == 2

    state.pipeline.process_chunk = real
    asyncio.run(state.runner.run_job(job_id))
    with Session(state.engine) as s:
        job = s.get(Job, job_id)
        assert job is not None and job.status == "done"
        per_chunk = s.exec(
            select(Item.chunk_id, func.count())
            .where(Item.type == "lesson")
            .group_by(col(Item.chunk_id))
        ).all()
    assert len(per_chunk) == 5 and all(n == 1 for _, n in per_chunk)


def test_stop_and_conflict(
    tmp_path: Path,
    config: AppConfig,
    fakes: dict[str, FakeProvider],
    fixture_files: dict[str, Path],
) -> None:
    with TestClient(_app_without_worker(tmp_path, config, fakes)) as c:
        book = _book(c, fixture_files)
        job = c.post(f"/api/books/{book['id']}/generate", json={}).json()
        res = c.post(f"/api/books/{book['id']}/generate", json={})
        assert res.status_code == 409 and "already running" in res.json()["detail"]
        stopped = c.post(f"/api/jobs/{job['id']}/stop").json()
        assert stopped["status"] == "stopped"
        assert c.get("/api/jobs/999").status_code == 404


def test_providers_health(client: TestClient) -> None:
    health = {h["name"]: h for h in client.get("/api/providers/health").json()}
    assert health["fake"]["ok"] and set(health["fake"]["roles"]) == {"generate", "verify", "grade"}
    assert health["fake2"]["roles"] == ["fallback"]


def test_a_crashing_chunk_fails_alone(
    tmp_path: Path,
    config: AppConfig,
    fakes: dict[str, FakeProvider],
    fixture_files: dict[str, Path],
) -> None:
    app = _app_without_worker(tmp_path, config, fakes)
    state = app.state.bookdrill
    with TestClient(app) as c:
        book = _book(c, fixture_files)
        job_id = c.post(f"/api/books/{book['id']}/generate", json={}).json()["id"]

    real = state.pipeline.process_chunk
    calls: list[int] = []

    async def crash_once(chunk_id: int, job: int | None = None):
        calls.append(chunk_id)
        if len(calls) == 2:
            raise KeyError("diagram")
        return await real(chunk_id, job)

    state.pipeline.process_chunk = crash_once
    asyncio.run(state.runner.run_job(job_id))
    with Session(state.engine) as s:
        job = s.get(Job, job_id)
        assert job is not None and job.status == "done"
        assert job.params["stats"]["failed"] == 1
        assert "KeyError" in (job.error or "") and "TaskGroup" not in (job.error or "")
        lessons = s.exec(select(func.count()).select_from(Item).where(Item.type == "lesson")).one()
    assert lessons == 4  # the other chunks were stored
