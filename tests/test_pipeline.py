from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from sqlmodel import Session, col, select

from bookdrill.core.pipeline import Pipeline
from bookdrill.db.models import Chunk, Item, LLMCall, Section
from bookdrill.llm.adapters.fake import FakeProvider, fake_generate
from bookdrill.llm.base import CompletionRequest
from tests.conftest import upload


def _setup(
    client: TestClient, app, fixture_files: dict[str, Path]
) -> tuple[Pipeline, Chunk, Section]:
    upload(client, fixture_files["epub"])
    state = app.state.bookdrill
    with Session(state.engine) as s:
        section = s.exec(select(Section).where(Section.title == "Leaders and Followers")).one()
        chunk = s.exec(select(Chunk).where(Chunk.section_id == section.id)).one()
    return state.pipeline, chunk, section


def _items(app, chunk_id: int) -> list[Item]:
    with Session(app.state.bookdrill.engine) as s:
        return list(s.exec(select(Item).where(Item.chunk_id == chunk_id).order_by(col(Item.id))))


def _verify(overrides: dict[str, tuple[str, str]]):
    """A scripted verify response: pass everything except `overrides`."""

    def respond(req: CompletionRequest) -> str:
        prompt = req.messages[-1].content
        items = json.loads(prompt.split("<items>")[1].split("</items>")[0])
        out = []
        for i in items:
            verdict, reason = overrides.get(i["id"], ("pass", ""))
            out.append({"id": i["id"], "verdict": verdict, "reason": reason})
        return json.dumps({"verdicts": out})

    return respond


async def test_stores_lesson_and_children_with_exact_sources(
    client: TestClient,
    app,
    fixture_files: dict[str, Path],
    fakes: dict[str, FakeProvider],
) -> None:
    pipeline, chunk, section = _setup(client, app, fixture_files)
    outcome = await pipeline.process_chunk(chunk.id)  # type: ignore[arg-type]
    assert outcome.status == "stored", outcome.error
    assert outcome.items == 10 and outcome.passed_first == 9
    items = _items(app, chunk.id)  # type: ignore[arg-type]
    assert [i.type for i in items] == (
        ["lesson"] + ["mcq"] * 3 + ["flashcard"] * 3 + ["open", "diagram", "diagram_q"]
    )
    lesson = items[0]
    assert all(i.parent_id == lesson.id for i in items[1:])
    assert all(i.status == "active" and i.prompt_version == "generate@2" for i in items)
    for item in items[1:]:
        src = item.payload["source"]
        passage = section.text[src["start"] : src["end"]]
        words = lambda s: re.findall(r"\w+", s.lower())  # noqa: E731
        assert words(passage) == words(item.source_quote or "")
    assert len(fakes["fake"].calls) == 2  # generate + verify


async def test_second_run_makes_zero_calls(
    client: TestClient,
    app,
    fixture_files: dict[str, Path],
    fakes: dict[str, FakeProvider],
) -> None:
    pipeline, chunk, _ = _setup(client, app, fixture_files)
    await pipeline.process_chunk(chunk.id)  # type: ignore[arg-type]
    calls = len(fakes["fake"].calls)
    outcome = await pipeline.process_chunk(chunk.id)  # type: ignore[arg-type]
    assert outcome.status == "cached"
    assert len(fakes["fake"].calls) == calls
    with Session(app.state.bookdrill.engine) as s:
        hits = s.exec(select(LLMCall).where(LLMCall.cache_hit == True)).all()  # noqa: E712
    assert len(hits) == 1
    # A new prompt version is a cache miss.
    pipeline.generate_prompt = replace(pipeline.generate_prompt, version="99")
    assert (await pipeline.process_chunk(chunk.id)).status == "stored"  # type: ignore[arg-type]


async def test_rejected_item_is_kept_hidden(
    client: TestClient,
    app,
    fixture_files: dict[str, Path],
    fakes: dict[str, FakeProvider],
) -> None:
    pipeline, chunk, _ = _setup(client, app, fixture_files)
    fakes["fake"].script = [
        fakes["fake"].auto,
        _verify({"mcq-2": ("reject", "needs outside facts")}),
    ]
    outcome = await pipeline.process_chunk(chunk.id)  # type: ignore[arg-type]
    assert outcome.items == 9 and outcome.passed_first == 8
    mcq2 = [i for i in _items(app, chunk.id) if i.type == "mcq"][1]  # type: ignore[arg-type]
    assert mcq2.status == "rejected" and mcq2.verify_reason == "needs outside facts"


async def test_bad_quote_is_fixed_once_then_verified(
    client: TestClient,
    app,
    fixture_files: dict[str, Path],
    fakes: dict[str, FakeProvider],
) -> None:
    pipeline, chunk, _ = _setup(client, app, fixture_files)
    generated = fake_generate(chunk.text)
    good_quote = generated["mcqs"][0]["source_quote"]
    generated["mcqs"][0]["source_quote"] = "words that never appear in the passage at all"
    fixed_mcq = {**generated["mcqs"][0], "source_quote": good_quote}
    fakes["fake"].script = [
        json.dumps(generated),
        _verify({}),
        json.dumps({"items": [{"id": "mcq-1", "mcq": fixed_mcq}]}),
        _verify({}),
    ]
    outcome = await pipeline.process_chunk(chunk.id)  # type: ignore[arg-type]
    assert outcome.items == 10 and outcome.passed_first == 8
    mcq1 = next(i for i in _items(app, chunk.id) if i.type == "mcq")  # type: ignore[arg-type]
    assert mcq1.status == "active"
    assert mcq1.payload["verify"] == {"first": "fix", "final": "pass"}
    assert "exact quote" in str(fakes["fake"].calls[2].messages[-1].content)


async def test_failed_fix_is_rejected(
    client: TestClient,
    app,
    fixture_files: dict[str, Path],
    fakes: dict[str, FakeProvider],
) -> None:
    pipeline, chunk, _ = _setup(client, app, fixture_files)
    fakes["fake"].script = [
        fakes["fake"].auto,
        _verify({"card-1": ("fix", "ambiguous")}),
        json.dumps({"items": []}),
    ]
    outcome = await pipeline.process_chunk(chunk.id)  # type: ignore[arg-type]
    assert outcome.items == 9
    card = next(i for i in _items(app, chunk.id) if i.type == "flashcard")  # type: ignore[arg-type]
    assert card.status == "rejected" and "not fixed" in (card.verify_reason or "")


async def test_rejected_lesson_stores_nothing(
    client: TestClient,
    app,
    fixture_files: dict[str, Path],
    fakes: dict[str, FakeProvider],
) -> None:
    pipeline, chunk, _ = _setup(client, app, fixture_files)
    fakes["fake"].script = [fakes["fake"].auto, _verify({"lesson": ("reject", "invented")})]
    outcome = await pipeline.process_chunk(chunk.id)  # type: ignore[arg-type]
    assert outcome.status == "failed" and "invented" in (outcome.error or "")
    assert _items(app, chunk.id) == []  # type: ignore[arg-type]


async def test_insufficient_text_is_remembered(
    client: TestClient,
    app,
    fixture_files: dict[str, Path],
    fakes: dict[str, FakeProvider],
) -> None:
    pipeline, chunk, _ = _setup(client, app, fixture_files)
    fakes["fake"].script = ['{"insufficient": true}']
    assert (await pipeline.process_chunk(chunk.id)).status == "insufficient"  # type: ignore[arg-type]
    assert (await pipeline.process_chunk(chunk.id)).status == "cached"  # type: ignore[arg-type]
    assert len(fakes["fake"].calls) == 1


async def test_invalid_json_twice_fails_the_chunk_only(
    client: TestClient,
    app,
    fixture_files: dict[str, Path],
    fakes: dict[str, FakeProvider],
) -> None:
    pipeline, chunk, _ = _setup(client, app, fixture_files)
    fakes["fake"].script = ["not json", "still not json"]
    outcome = await pipeline.process_chunk(chunk.id)  # type: ignore[arg-type]
    assert outcome.status == "failed" and "Invalid JSON after one retry" in (outcome.error or "")
    assert _items(app, chunk.id) == []  # type: ignore[arg-type]


async def test_diagram_marked_fix_is_repaired(
    client: TestClient, app: Any, fixture_files: dict[str, Path], fakes: dict[str, FakeProvider]
) -> None:
    # Regression: a "fix" verdict on the diagram crashed the chunk with KeyError: 'diagram'.
    pipeline, chunk, _ = _setup(client, app, fixture_files)
    fakes["fake"].script = [
        fakes["fake"].auto,
        _verify({"diagram-1": ("fix", "arrow is backwards")}),
    ]
    outcome = await pipeline.process_chunk(chunk.id)  # type: ignore[arg-type]
    assert outcome.status == "stored", outcome.error
    items = _items(app, chunk.id)  # type: ignore[arg-type]
    diagram = next(i for i in items if i.type == "diagram")
    assert diagram.status == "active"
    assert diagram.payload["verify"] == {"first": "fix", "final": "pass"}
    assert any(i.type == "diagram_q" for i in items)
