from __future__ import annotations

import copy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from bookdrill.api.app import create_app
from bookdrill.config import AppConfig
from bookdrill.core.stats import streak
from bookdrill.db.models import Card, Item, Review
from tests.conftest import TEST_CONFIG, upload, wait_job


def _today(client: TestClient, **params: Any) -> Any:
    return client.get("/api/session/today", params=params).json()


def _first_lesson(client: TestClient) -> Any:
    return client.get(f"/api/lessons/{_today(client)['new_lesson']['id']}").json()


# -- flag / regenerate --------------------------------------------------------


def test_flagged_question_disappears(client: TestClient, generated: Any) -> None:
    lesson = _first_lesson(client)
    queue = client.post(f"/api/lessons/{lesson['id']}/open").json()["queue"]
    mcq = queue[0]["item"]
    res = client.post(f"/api/items/{mcq['id']}/flag", json={"reason": "two answers are right"})
    assert res.status_code == 200 and res.json()["flagged"] == [mcq["id"]]
    assert res.json()["job"] is None
    assert mcq["id"] not in [
        q["id"] for q in client.get(f"/api/lessons/{lesson['id']}").json()["questions"]
    ]
    assert mcq["id"] not in [d["item"]["id"] for d in _today(client)["due"]]
    again = client.post(f"/api/items/{mcq['id']}/flag", json={})
    assert again.status_code == 409


def test_flag_and_regenerate_a_question(client: TestClient, generated: Any, app: Any) -> None:
    lesson = _first_lesson(client)
    client.post(f"/api/lessons/{lesson['id']}/open")
    card = next(q for q in lesson["questions"] if q["type"] == "flashcard")
    res = client.post(f"/api/items/{card['id']}/flag", json={"reason": "wrong", "regenerate": True})
    job = wait_job(client, res.json()["job"]["id"])
    assert job["status"] == "done", job
    with Session(app.state.bookdrill.engine) as s:
        new = s.exec(select(Item).where(Item.type == "flashcard", Item.status == "active")).all()
        replacement = next(i for i in new if i.payload.get("replaces") == card["id"])
        assert replacement.parent_id == lesson["id"]
        assert s.exec(select(Card).where(Card.item_id == replacement.id)).first() is not None


def test_flag_and_regenerate_a_lesson(client: TestClient, generated: Any, app: Any) -> None:
    lesson = _first_lesson(client)
    res = client.post(f"/api/items/{lesson['id']}/flag", json={"regenerate": True})
    assert len(res.json()["flagged"]) == 1 + len(lesson["questions"])
    assert wait_job(client, res.json()["job"]["id"])["status"] == "done"
    fresh = _today(client)["new_lesson"]
    assert fresh["id"] != lesson["id"]
    assert fresh["section_title"] == lesson["section_title"]


def test_flag_and_regenerate_an_incident(client: TestClient, generated: Any) -> None:
    roadmap = client.get(f"/api/books/{generated['id']}/roadmap").json()
    inc = next(s for s in roadmap if s["title"] == "Replication")["incidents"][0]
    res = client.post(f"/api/items/{inc['id']}/flag", json={"regenerate": True})
    assert wait_job(client, res.json()["job"]["id"])["status"] == "done"
    roadmap = client.get(f"/api/books/{generated['id']}/roadmap").json()
    new = next(s for s in roadmap if s["title"] == "Replication")["incidents"]
    assert len(new) == 1 and new[0]["id"] != inc["id"]


def test_flag_unknown_item(client: TestClient) -> None:
    assert client.post("/api/items/99999/flag", json={}).status_code == 404


# -- grading ------------------------------------------------------------------


@pytest.mark.parametrize(
    "answer, verdict, rating",
    [
        (
            "Because the leader orders all writes so followers apply the same log in order",
            "correct",
            3,
        ),
        ("The leader orders writes", "partial", 2),
        ("No idea", "wrong", 1),
    ],
)
def test_grade_explain_why(
    client: TestClient, generated: Any, answer: str, verdict: str, rating: int
) -> None:
    open_q = next(q for q in _first_lesson(client)["questions"] if q["type"] == "open")
    res = client.post(f"/api/items/{open_q['id']}/grade", json={"answer": answer}).json()
    assert res["verdict"] == verdict and res["suggested_rating"] == rating
    assert res["feedback"]


def test_grade_without_key_says_rate_yourself(
    tmp_path: Path, fixture_files: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("BD_NO_KEY", raising=False)
    raw: dict[str, Any] = copy.deepcopy(TEST_CONFIG)
    raw["providers"]["nokey"] = {"adapter": "anthropic", "api_key_env": "BD_NO_KEY"}
    raw["roles"]["grade"] = {"provider": "nokey", "model": "m"}
    with TestClient(create_app(AppConfig.model_validate(raw), tmp_path / "d")) as c:
        book = upload(c, fixture_files["epub"]).json()["book"]
        assert wait_job(c, c.post(f"/api/books/{book['id']}/generate", json={}).json()["id"])
        open_q = next(q for q in _first_lesson(c)["questions"] if q["type"] == "open")
        res = c.post(f"/api/items/{open_q['id']}/grade", json={"answer": "x"})
        assert res.status_code == 503 and "Rate yourself" in res.json()["detail"]


# -- placement ----------------------------------------------------------------


def test_placement_skips_known_lessons(client: TestClient, generated: Any) -> None:
    chapters = client.get(f"/api/books/{generated['id']}/placement").json()
    assert [c["title"] for c in chapters] == ["Replication", "Partitioning"]
    replication = chapters[0]
    assert replication["lessons_left"] == 3 and replication["questions"] == 3
    quiz = client.get(f"/api/chapters/{replication['chapter_id']}/placement").json()
    qs = quiz["questions"]
    answers = [
        {"item_id": qs[0]["id"], "answer": str(qs[0]["payload"]["correct_index"])},
        {"item_id": qs[1]["id"], "answer": str(qs[1]["payload"]["correct_index"])},
        {"item_id": qs[2]["id"], "answer": str((qs[2]["payload"]["correct_index"] + 1) % 4)},
    ]
    res = client.post(
        f"/api/chapters/{replication['chapter_id']}/placement", json={"answers": answers}
    ).json()
    assert res["correct"] == 2 and res["total"] == 3 and len(res["skipped_lessons"]) == 2
    # Today now starts at the one lesson that wasn't aced.
    assert _today(client)["new_lesson"]["section_title"] == "Problems with Replication Lag"
    roadmap = client.get(f"/api/books/{generated['id']}/roadmap").json()
    statuses = {s["title"]: s["lessons"][0]["status"] for s in roadmap if s["lessons"]}
    assert statuses["Leaders and Followers"] == "skipped"
    # Un-skipping brings it back.
    client.post(f"/api/lessons/{res['skipped_lessons'][0]}/unskip")
    assert _today(client)["new_lesson"]["section_title"] == "Leaders and Followers"
    assert client.get("/api/chapters/99999/placement").status_code == 404


# -- stats --------------------------------------------------------------------


def test_streak_counting() -> None:
    today = datetime(2026, 11, 28).date()
    days = {today - timedelta(days=i) for i in (0, 1, 2, 4)}
    assert streak(days, today) == 3
    assert streak(days - {today}, today) == 2  # nothing yet today: count through yesterday
    assert streak(set(), today) == 0


def test_stats(client: TestClient, generated: Any, app: Any) -> None:
    empty = client.get("/api/stats").json()
    assert empty["streak_days"] == 0 and empty["retention_pct"] is None
    assert empty["lessons_total"] == 5 and empty["verify_first_pass_pct"] == 100.0
    queue = client.post(f"/api/lessons/{_first_lesson(client)['id']}/open").json()["queue"]
    card_id = queue[3]["card_id"]  # a flashcard
    now = datetime.now(UTC)
    with Session(app.state.bookdrill.engine) as s:
        for days_ago, rating in ((2, 3), (1, 1), (0, 3)):
            s.add(
                Review(card_id=card_id, rating=rating, reviewed_at=now - timedelta(days=days_ago))
            )
        s.commit()
    client.post(f"/api/items/{queue[0]['item']['id']}/flag", json={})
    st = client.get("/api/stats").json()
    assert st["streak_days"] == 3 and st["reviewed_today"] is True
    assert st["reviews_total"] == 3
    assert st["retention_pct"] == 50.0  # of the 2 non-first reviews, 1 was Again
    assert st["flagged"] == 1 and st["flag_rate_pct"] is not None
    assert st["spend_total_usd"] > 0
