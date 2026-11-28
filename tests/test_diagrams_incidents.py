from __future__ import annotations

import asyncio
import copy
import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlmodel import Session, select

from bookdrill.core.diagrams import diagram_questions
from bookdrill.core.schemas import DiagramSpec, IncidentOutput, IncidentScenario
from bookdrill.db.models import Chunk, Item, Section
from bookdrill.llm.adapters.fake import FakeProvider, fake_generate, fake_incident
from tests.conftest import upload
from tests.test_pipeline import _verify

TEXT = (
    "A leader-based system sends every write to one node, the leader. The leader appends "
    "the write to its log and ships the log to its followers, which apply the same changes "
    "in the same order. Reads can go to any node, which spreads load but means a follower may lag."
)


def _diagram() -> dict[str, Any]:
    return copy.deepcopy(fake_generate(TEXT)["diagram"])


def _scenario() -> dict[str, Any]:
    return copy.deepcopy(fake_incident(TEXT)["scenarios"][0])


# -- diagram schema -----------------------------------------------------------


def test_valid_diagram_and_its_questions() -> None:
    spec = DiagramSpec.model_validate(_diagram())
    qs = diagram_questions(spec, "seed")
    assert len(qs) == 1
    q = qs[0]
    hidden = next(n for n in spec.nodes if n.id == q["hidden"])
    assert q["options"][q["correct_index"]] == hidden.label
    assert sorted(q["options"]) == sorted([hidden.label, "Load balancer", "Cache", "Queue"])
    assert "quiz" not in q["diagram"]  # the answer list isn't sent with the diagram
    assert diagram_questions(spec, "seed") == qs  # deterministic


@pytest.mark.parametrize(
    "mutate, message",
    [
        (lambda d: d["edges"].append({"source": "n0", "target": "zz"}), "unknown node"),
        (lambda d: d["nodes"].append(dict(d["nodes"][0])), "unique"),
        (lambda d: d["edges"].append({"source": "n1", "target": "n1"}), "its own node"),
        (lambda d: d["quiz"][0]["distractors"].__setitem__(0, d["nodes"][1]["label"]), "differ"),
        (
            lambda d: d["nodes"].extend(
                {"id": f"x{i}", "label": f"X {i}", "explanation": "e"} for i in range(10)
            ),
            "at most 12",
        ),
    ],
)
def test_invalid_diagrams_are_rejected(mutate: Any, message: str) -> None:
    d = _diagram()
    mutate(d)
    with pytest.raises(ValidationError, match=message):
        DiagramSpec.model_validate(d)


# -- incident schema ----------------------------------------------------------


def test_valid_incident_best_path() -> None:
    sc = IncidentScenario.model_validate(_scenario())
    assert sc.best_path() == ["s1-a", "s2-a"]


def _deep(n: int) -> dict[str, Any]:
    s = _scenario()
    steps = []
    for i in range(n):
        nxt = f"d{i + 1}" if i + 1 < n else None
        steps.append({"id": f"d{i}", "prompt": "p", "choices": [
            {"id": f"d{i}-a", "text": "a", "outcome": "o", "explanation": "e", "best": True,
             "next": nxt},
            {"id": f"d{i}-b", "text": "b", "outcome": "o", "explanation": "e", "best": False,
             "next": None},
        ]})  # fmt: skip
    s["steps"], s["start"] = steps, "d0"
    return s


def test_depth_four_is_allowed_five_is_not() -> None:
    IncidentScenario.model_validate(_deep(4))
    with pytest.raises(ValidationError, match="at most 4 decisions"):
        IncidentScenario.model_validate(_deep(5))


@pytest.mark.parametrize(
    "mutate, message",
    [
        (lambda s: s["steps"][0]["choices"][1].__setitem__("best", True), "exactly one best"),
        (lambda s: s["steps"][1]["choices"][1].__setitem__("next", "s1"), "loop"),
        (lambda s: s["steps"][0]["choices"][0].__setitem__("next", "nope"), "unknown step"),
        (lambda s: s["steps"][1]["choices"][1].__setitem__("next", None), "reachable"),
        (lambda s: s.__setitem__("start", "zz"), "start must be a step"),
    ],
)
def test_invalid_incidents_are_rejected(mutate: Any, message: str) -> None:
    s = _scenario()
    mutate(s)
    with pytest.raises(ValidationError, match=message):
        IncidentScenario.model_validate(s)


def test_incident_output_needs_one_or_two() -> None:
    with pytest.raises(ValidationError):
        IncidentOutput.model_validate({"scenarios": []})
    assert IncidentOutput.model_validate({"insufficient": True}).insufficient


# -- through the API ----------------------------------------------------------


def _lesson_items(app: Any, title: str) -> list[Item]:
    with Session(app.state.bookdrill.engine) as s:
        section = s.exec(select(Section).where(Section.title == title)).one()
        return list(s.exec(select(Item).where(Item.section_id == section.id)))


def test_generation_stores_diagrams_and_incidents(
    client: TestClient, generated: Any, app: Any
) -> None:
    items = _lesson_items(app, "Leaders and Followers")
    diagram = next(i for i in items if i.type == "diagram")
    q = next(i for i in items if i.type == "diagram_q")
    assert diagram.status == "active" and q.payload["diagram_item"] == diagram.id
    incidents = _lesson_items(app, "Replication")
    inc = next(i for i in incidents if i.type == "incident")
    assert inc.status == "active" and inc.payload["best_path"] == ["s1-a", "s2-a"]
    assert inc.chunk_id is None and inc.prompt_version == "incident@1"


def test_rejected_diagram_makes_no_questions(
    client: TestClient, app: Any, fixture_files: Any, fakes: dict[str, FakeProvider]
) -> None:
    upload(client, fixture_files["epub"])
    pipeline = app.state.bookdrill.pipeline
    with Session(app.state.bookdrill.engine) as s:
        section = s.exec(select(Section).where(Section.title == "Leaders and Followers")).one()
        chunk = s.exec(select(Chunk).where(Chunk.section_id == section.id)).one()
    reject = _verify({"diagram-1": ("reject", "wrong arrows")})
    fakes["fake"].script = [fakes["fake"].auto, reject]
    asyncio.run(pipeline.process_chunk(chunk.id))
    items = _lesson_items(app, "Leaders and Followers")
    assert next(i for i in items if i.type == "diagram").status == "rejected"
    assert not [i for i in items if i.type == "diagram_q"]


def _today(client: TestClient, **params: Any) -> Any:
    return client.get("/api/session/today", params=params).json()


def test_incident_unlocks_when_the_chapter_is_done(client: TestClient, generated: Any) -> None:
    roadmap = client.get(f"/api/books/{generated['id']}/roadmap").json()
    chapter = next(s for s in roadmap if s["title"] == "Replication")
    lessons = [
        s["lessons"][0]
        for s in roadmap
        if s["title"] in {"Leaders and Followers", "Handling Node Outages",
                          "Problems with Replication Lag"}
    ]  # fmt: skip
    queues = [client.post(f"/api/lessons/{lsn['id']}/open").json()["queue"] for lsn in lessons]
    assert all(q["item"]["type"] != "incident" for q in queues[0] + queues[1])
    assert queues[2][-1]["item"]["type"] == "incident"
    roadmap = client.get(f"/api/books/{generated['id']}/roadmap").json()
    chapter = next(s for s in roadmap if s["title"] == "Replication")
    assert chapter["incidents"][0]["status"] == "ready"


def _play(client: TestClient, generated: Any) -> Any:
    roadmap = client.get(f"/api/books/{generated['id']}/roadmap").json()
    inc_id = next(s for s in roadmap if s["title"] == "Replication")["incidents"][0]["id"]
    entry = client.post(f"/api/incidents/{inc_id}/play").json()
    assert entry["item"]["type"] == "incident"
    return entry


@pytest.mark.parametrize(
    "answer, rating, correct",
    [
        ({"choices": ["s1-a", "s2-a"]}, 3, True),  # best path first try
        ({"choices": ["s1-a", "s2-b", "s3-a"]}, 2, False),  # recovered via a recovery step
        ({"choices": ["s1-b", "s1-a", "s2-a"]}, 2, False),  # bad ending, tried again
        ({"choices": ["s1-b"], "gave_up": True}, 1, False),
        ({"choices": ["s1-b"]}, 1, False),  # ended badly
        ({"choices": ["s1-a", "zz"]}, 1, False),  # unknown choice
    ],
)
def test_incident_scoring(
    client: TestClient, generated: Any, answer: dict[str, Any], rating: int, correct: bool
) -> None:
    entry = _play(client, generated)
    res = client.post(
        "/api/reviews",
        json={"card_id": entry["card_id"], "rating": 4, "answer": json.dumps(answer)},
    ).json()
    assert res["rating"] == rating and res["correct"] is correct


def test_play_and_item_not_found(client: TestClient, generated: Any) -> None:
    assert client.post("/api/incidents/999999/play").status_code == 404
    assert client.get("/api/items/999999").status_code == 404
    entry = _play(client, generated)
    assert client.get(f"/api/items/{entry['item']['id']}").json()["card"]["id"] == entry["card_id"]


def test_rejected_incident_is_hidden(
    client: TestClient, app: Any, fixture_files: Any, fakes: dict[str, FakeProvider]
) -> None:
    upload(client, fixture_files["epub"])
    runner = app.state.bookdrill.runner
    with Session(app.state.bookdrill.engine) as s:
        chapter = s.exec(select(Section).where(Section.title == "Partitioning")).one()
    fakes["fake"].script = [fakes["fake"].auto, _verify({"incident-1": ("reject", "made up")})]
    outcome = asyncio.run(runner.incidents.process_chapter(chapter.id))
    assert outcome.status == "stored" and outcome.items == 0
    inc = next(i for i in _lesson_items(app, "Partitioning") if i.type == "incident")
    assert inc.status == "rejected" and inc.verify_reason == "made up"
    # Cached: running it again makes no call.
    calls = len(fakes["fake"].calls)
    assert asyncio.run(runner.incidents.process_chapter(chapter.id)).status == "cached"
    assert len(fakes["fake"].calls) == calls
