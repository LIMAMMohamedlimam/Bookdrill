"""Requests the UI can send twice at once (React StrictMode runs effects twice in dev)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from bookdrill.db.models import Card


def test_parallel_play_creates_one_card(client: TestClient, generated: Any, app: Any) -> None:
    roadmap = client.get(f"/api/books/{generated['id']}/roadmap").json()
    inc_id = next(s for s in roadmap if s["title"] == "Replication")["incidents"][0]["id"]
    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = list(
            pool.map(lambda _: client.post(f"/api/incidents/{inc_id}/play"), range(16))
        )
    assert [r.status_code for r in responses] == [200] * 16
    assert len({r.json()["card_id"] for r in responses}) == 1
    with Session(app.state.bookdrill.engine) as s:
        assert len(s.exec(select(Card).where(Card.item_id == inc_id)).all()) == 1


def test_parallel_lesson_open_creates_one_card_each(
    client: TestClient, generated: Any, app: Any
) -> None:
    lesson_id = client.get("/api/session/today").json()["new_lesson"]["id"]
    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = list(
            pool.map(lambda _: client.post(f"/api/lessons/{lesson_id}/open"), range(16))
        )
    assert [r.status_code for r in responses] == [200] * 16
    with Session(app.state.bookdrill.engine) as s:
        item_ids = [c.item_id for c in s.exec(select(Card)).all()]
    assert len(item_ids) == len(set(item_ids)) == 8
