from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlmodel import Session, col, select

from bookdrill.db.models import Card, Review


def _today(client: TestClient, **params: Any) -> Any:
    return client.get("/api/session/today", params=params).json()


def _open(client: TestClient, lesson_id: int) -> Any:
    res = client.post(f"/api/lessons/{lesson_id}/open")
    assert res.status_code == 200, res.text
    return res.json()


def test_first_session_offers_the_first_lesson(client: TestClient, generated: Any) -> None:
    t = _today(client)
    assert t["due"] == [] and t["due_total"] == 0
    assert t["new_lesson"]["section_title"] == "Leaders and Followers"
    assert t["new_lesson"]["question_count"] == 8
    assert t["lessons_left"] == 5


def test_opening_a_lesson_queues_its_questions(client: TestClient, generated: Any) -> None:
    lesson = _today(client)["new_lesson"]
    opened = _open(client, lesson["id"])
    assert opened["lesson"]["opened_at"] is not None
    assert len(opened["lesson"]["body"].split()) > 100
    types = [q["item"]["type"] for q in opened["queue"]]
    assert types == ["mcq"] * 3 + ["flashcard"] * 3 + ["open", "diagram_q"]
    # Re-opening does not create more cards.
    assert len(_open(client, lesson["id"])["queue"]) == 8

    t = _today(client)
    assert t["opened_today"] == 1 and t["new_lesson"] is None
    assert t["due_total"] == 8
    extra = _today(client, extra=True)
    assert extra["new_lesson"]["section_title"] == "Handling Node Outages"


def test_wrong_answer_soon_easy_answer_later(client: TestClient, generated: Any) -> None:
    queue = _open(client, _today(client)["new_lesson"]["id"])["queue"]
    wrong_card, right_card = queue[0], queue[1]
    correct = right_card["item"]["payload"]["correct_index"]
    wrong_answer = str((wrong_card["item"]["payload"]["correct_index"] + 1) % 4)

    body = {"card_id": wrong_card["card_id"], "rating": 4, "answer": wrong_answer}
    res = client.post("/api/reviews", json=body).json()
    assert res["correct"] is False and res["rating"] == 1  # forced to Again
    assert res["interval_days"] < 1

    body = {"card_id": right_card["card_id"], "rating": 4, "answer": str(correct)}
    res = client.post("/api/reviews", json=body).json()
    assert res["correct"] is True and res["rating"] == 4
    assert res["interval_days"] >= 3


def test_flashcard_needs_a_rating(client: TestClient, generated: Any) -> None:
    queue = _open(client, _today(client)["new_lesson"]["id"])["queue"]
    card = next(q for q in queue if q["item"]["type"] == "flashcard")
    res = client.post("/api/reviews", json={"card_id": card["card_id"]})
    assert res.status_code == 422 and "rating" in res.json()["detail"]
    ok = client.post("/api/reviews", json={"card_id": card["card_id"], "rating": 3})
    assert ok.status_code == 200
    assert client.post("/api/reviews", json={"card_id": 999999, "rating": 3}).status_code == 404


def test_offline_review_is_deduplicated_and_backdated(
    client: TestClient, generated: Any, app: Any
) -> None:
    queue = _open(client, _today(client)["new_lesson"]["id"])["queue"]
    card_id = queue[3]["card_id"]
    when = (datetime.now(UTC) - timedelta(days=2)).isoformat()
    body = {"card_id": card_id, "rating": 3, "client_id": "abc-1", "reviewed_at": when}
    first = client.post("/api/reviews", json=body).json()
    second = client.post("/api/reviews", json=body).json()
    assert first == second
    with Session(app.state.bookdrill.engine) as s:
        reviews = s.exec(select(Review).where(Review.card_id == card_id)).all()
        assert len(reviews) == 1
        assert reviews[0].reviewed_at.date() == (datetime.now(UTC) - timedelta(days=2)).date()


def test_due_cards_come_first_capped_and_oldest_first(
    client: TestClient, generated: Any, app: Any
) -> None:
    _open(client, _today(client)["new_lesson"]["id"])
    _open(client, _today(client, extra=True)["new_lesson"]["id"])
    state = app.state.bookdrill
    state.config.session.max_due_cards = 5
    with Session(state.engine) as s:
        cards = s.exec(select(Card).order_by(col(Card.id))).all()
        for i, card in enumerate(cards):
            card.due = datetime.now(UTC) - timedelta(days=30 - i)
            s.add(card)
        s.commit()
        oldest = cards[0].id
    t = _today(client)
    assert t["due_total"] == 16 and len(t["due"]) == 5
    assert t["due"][0]["card_id"] == oldest


def test_out_of_order_lesson_is_skipped_by_today(client: TestClient, generated: Any) -> None:
    roadmap = client.get(f"/api/books/{generated['id']}/roadmap").json()
    titles = [s["title"] for s in roadmap]
    assert titles == [
        "Replication",
        "Leaders and Followers",
        "Handling Node Outages",
        "Problems with Replication Lag",
        "Partitioning",
        "Partitioning of Key-Value Data",
        "Rebalancing Partitions",
    ]
    by_title = {s["title"]: s for s in roadmap}
    assert by_title["Replication"]["lessons"] == []
    assert by_title["Replication"]["incidents"][0]["status"] == "locked"
    third = by_title["Problems with Replication Lag"]["lessons"][0]
    _open(client, third["id"])
    roadmap = client.get(f"/api/books/{generated['id']}/roadmap").json()
    by_title = {s["title"]: s for s in roadmap}
    assert by_title["Problems with Replication Lag"]["lessons"][0]["status"] == "seen"
    assert by_title["Problems with Replication Lag"]["lessons"][0]["due"] == 8
    assert by_title["Leaders and Followers"]["lessons"][0]["status"] == "new"
    # Today counts it as today's lesson; tomorrow the next one is Leaders, not the third.
    tomorrow = (datetime.now(UTC) + timedelta(days=1)).replace(hour=0, minute=0).isoformat()
    next_day = _today(client, day_start=tomorrow)
    assert next_day["new_lesson"]["section_title"] == "Leaders and Followers"
    later = _today(client, extra=True)
    assert later["new_lesson"]["section_title"] == "Leaders and Followers"


def test_source_points_at_the_exact_passage(client: TestClient, generated: Any) -> None:
    lesson = client.get(f"/api/lessons/{_today(client)['new_lesson']['id']}").json()
    words = lambda s: re.findall(r"\w+", s.lower())  # noqa: E731
    for q in lesson["questions"]:
        src = client.get(f"/api/items/{q['id']}/source").json()
        assert src["section_title"] == "Leaders and Followers"
        assert words(src["text"][src["start"] : src["end"]]) == words(q["source_quote"])
    lesson_src = client.get(f"/api/items/{lesson['id']}/source").json()
    assert lesson_src["start"] == 0 and lesson_src["end"] > 100


def test_not_found(client: TestClient, generated: Any) -> None:
    assert client.get("/api/lessons/999999").status_code == 404
    assert client.get("/api/items/999999/source").status_code == 404
    lesson = client.get(f"/api/lessons/{_today(client)['new_lesson']['id']}").json()
    mcq_id = lesson["questions"][0]["id"]
    assert client.post(f"/api/lessons/{mcq_id}/open").status_code == 404
