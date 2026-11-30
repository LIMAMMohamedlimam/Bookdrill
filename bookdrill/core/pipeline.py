"""Per-chunk generation: cache → generate → local checks → verify → fix once → store.

Items for a chunk are stored in one transaction, so a crash mid-chunk leaves nothing
behind and a resumed job simply processes that chunk again.
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel
from sqlalchemy.engine import Engine
from sqlmodel import Session, select

from bookdrill.config import AppConfig
from bookdrill.core.diagrams import diagram_questions
from bookdrill.core.grounding import locate_quote
from bookdrill.core.prompts import load_prompt
from bookdrill.core.schemas import (
    MCQ,
    DiagramSpec,
    FixedItems,
    Flashcard,
    GenerateOutput,
    Lesson,
    OpenPrompt,
    VerifyOutput,
)
from bookdrill.db.models import Book, Card, Chunk, Item, LLMCall, Section
from bookdrill.llm.router import CallRecord, LLMRouter

log = logging.getLogger("bookdrill.pipeline")

# Item types that become review cards (lessons are read, not reviewed).
CARD_TYPES = {"mcq", "flashcard", "open", "diagram_q", "incident"}


def cache_key(text: str, prompt_id: str, model: str) -> str:
    return hashlib.sha256(f"{prompt_id}\x00{model}\x00{text}".encode()).hexdigest()


@dataclass
class Candidate:
    id: str  # "lesson", "mcq-1", "card-2", "open-1"
    type: str  # lesson | mcq | flashcard | open
    model: BaseModel
    first_verdict: str = "pass"
    verdict: str = "pass"
    reason: str = ""
    source: tuple[int, int] | None = None  # offsets in the chunk text

    def to_prompt(self) -> dict[str, Any]:
        return {"id": self.id, "type": self.type, **self.model.model_dump()}


@dataclass
class ChunkOutcome:
    status: str  # stored | cached | insufficient | failed
    cost_usd: float = 0.0
    items: int = 0
    passed_first: int = 0
    checked: int = 0
    error: str | None = None
    calls: int = 0


@dataclass
class Recorder:
    """Writes every LLM call to llm_calls and keeps the running cost."""

    engine: Engine
    job_id: int | None
    cost_usd: float = 0.0
    records: list[CallRecord] = field(default_factory=list)

    def __call__(self, rec: CallRecord) -> None:
        self.cost_usd += rec.cost_usd
        self.records.append(rec)
        with Session(self.engine) as s:
            s.add(LLMCall(job_id=self.job_id, **rec.__dict__))
            s.commit()


def _candidates(out: GenerateOutput) -> list[Candidate]:
    assert out.lesson is not None
    cands = [Candidate("lesson", "lesson", out.lesson)]
    cands += [Candidate(f"mcq-{i + 1}", "mcq", m) for i, m in enumerate(out.mcqs)]
    cands += [Candidate(f"card-{i + 1}", "flashcard", c) for i, c in enumerate(out.flashcards)]
    if out.open_question:
        cands.append(Candidate("open-1", "open", out.open_question))
    if out.diagram:
        cands.append(Candidate("diagram-1", "diagram", out.diagram))
    return cands


def _local_check(c: Candidate, text: str) -> str | None:
    """A problem the model must fix, found without a call; None if fine."""
    quote = getattr(c.model, "source_quote", None)
    if quote is None:
        return None
    loc = locate_quote(text, quote)
    if loc is None:
        return "source_quote is not an exact quote from the text"
    c.source = loc
    return None


def _from_fixed(fixed: Any, c: Candidate) -> BaseModel | None:
    field_name = {
        "lesson": "lesson",
        "mcq": "mcq",
        "flashcard": "flashcard",
        "open": "open_question",
        "diagram": "diagram",
    }
    expected_types: dict[str, type[BaseModel]] = {
        "lesson": Lesson,
        "mcq": MCQ,
        "flashcard": Flashcard,
        "open": OpenPrompt,
        "diagram": DiagramSpec,
    }
    if c.type not in field_name:
        return None
    value: BaseModel | None = getattr(fixed, field_name[c.type], None)
    return value if isinstance(value, expected_types[c.type]) else None


class Pipeline:
    def __init__(self, engine: Engine, router: LLMRouter, config: AppConfig) -> None:
        self.engine = engine
        self.router = router
        self.config = config
        self.generate_prompt = load_prompt("generate")
        self.verify_prompt = load_prompt("verify")
        self.fix_prompt = load_prompt("fix")

    def chunk_cache_key(self, chunk: Chunk) -> str:
        model = self.router.routes("generate")[0].model
        return cache_key(chunk.text, self.generate_prompt.id, model)

    def is_cached(self, session: Session, chunk: Chunk) -> bool:
        key = self.chunk_cache_key(chunk)
        return (
            session.exec(
                select(Item.id).where(
                    Item.chunk_id == chunk.id, Item.cache_key == key, Item.status != "flagged"
                )
            ).first()
            is not None
        )

    async def process_chunk(self, chunk_id: int, job_id: int | None = None) -> ChunkOutcome:
        with Session(self.engine) as s:
            chunk = s.get(Chunk, chunk_id)
            if chunk is None:
                return ChunkOutcome("failed", error=f"chunk {chunk_id} no longer exists")
            section = s.get(Section, chunk.section_id)
            assert section is not None
            book = s.get(Book, section.book_id)
            assert book is not None
            key = self.chunk_cache_key(chunk)
            if self.is_cached(s, chunk):
                route = self.router.routes("generate")[0]
                s.add(LLMCall(job_id=job_id, role="generate", provider=route.provider,
                              model=route.model, cache_hit=True))  # fmt: skip
                s.commit()
                return ChunkOutcome("cached")
            text, section_title, book_title = chunk.text, section.title, book.title
            section_id, chunk_start = section.id, chunk.char_start

        rec = Recorder(self.engine, job_id)
        gen = await self.router.structured(
            "generate",
            self.generate_prompt.render(
                book_title=book_title, section_title=section_title, text=text
            ),
            GenerateOutput,
            prompt_name="generate",
            recorder=rec,
        )
        if not gen.ok or gen.value is None:
            return ChunkOutcome("failed", rec.cost_usd, error=f"generate: {gen.error}",
                                calls=len(rec.records))  # fmt: skip
        out = gen.value
        if out.insufficient or out.lesson is None:
            self._store_marker(section_id, chunk_id, key, gen.model, "insufficient")
            return ChunkOutcome("insufficient", rec.cost_usd, calls=len(rec.records))

        cands = _candidates(out)
        local = {c.id: _local_check(c, text) for c in cands}
        verify = await self._verify(text, cands, rec)
        if verify is None:
            return ChunkOutcome("failed", rec.cost_usd, error="verify call failed",
                                calls=len(rec.records))  # fmt: skip
        verdicts = {v.id: v for v in verify.verdicts}
        for c in cands:
            v = verdicts.get(c.id)
            c.verdict, c.reason = (v.verdict, v.reason) if v else ("fix", "no verdict returned")
            if local[c.id] and c.verdict == "pass":
                c.verdict, c.reason = "fix", local[c.id] or ""
            c.first_verdict = c.verdict

        await self._fix_round(text, [c for c in cands if c.verdict == "fix"], rec)

        lesson = cands[0]
        if lesson.verdict != "pass":
            return ChunkOutcome("failed", rec.cost_usd,
                                error=f"lesson not supported by the text: {lesson.reason}",
                                calls=len(rec.records))  # fmt: skip
        stored = self._store(section_id, chunk_id, chunk_start, len(text), key, gen.model, cands)
        checked = len(cands)
        passed = sum(c.first_verdict == "pass" for c in cands)
        return ChunkOutcome("stored", rec.cost_usd, stored, passed, checked, calls=len(rec.records))

    async def _verify(
        self, text: str, cands: list[Candidate], rec: Recorder
    ) -> VerifyOutput | None:
        items = json.dumps([c.to_prompt() for c in cands], ensure_ascii=False)
        res = await self.router.structured(
            "verify",
            self.verify_prompt.render(text=text, items=items),
            VerifyOutput,
            prompt_name="verify",
            recorder=rec,
        )
        return res.value

    async def _fix_round(self, text: str, to_fix: list[Candidate], rec: Recorder) -> None:
        """One regeneration for items marked fix, then one verify of the results."""
        if not to_fix:
            return
        payload = json.dumps(
            [{**c.to_prompt(), "reason": c.reason} for c in to_fix], ensure_ascii=False
        )
        res = await self.router.structured(
            "generate",
            self.fix_prompt.render(text=text, items=payload),
            FixedItems,
            prompt_name="fix",
            recorder=rec,
        )
        fixed = {f.id: f for f in (res.value.items if res.value else [])}
        repaired: list[Candidate] = []
        for c in to_fix:
            new = _from_fixed(fixed[c.id], c) if c.id in fixed else None
            if new is None:
                c.verdict, c.reason = "reject", f"not fixed ({c.reason})"
                continue
            c.model = new
            if problem := _local_check(c, text):
                c.verdict, c.reason = "reject", problem
                continue
            repaired.append(c)
        if not repaired:
            return
        verify = await self._verify(text, repaired, rec)
        verdicts = {v.id: v for v in (verify.verdicts if verify else [])}
        for c in repaired:
            v = verdicts.get(c.id)
            if v and v.verdict == "pass":
                c.verdict, c.reason = "pass", "fixed"
            else:
                c.verdict, c.reason = "reject", (v.reason if v else "not verified after fix")

    def _store_marker(
        self, section_id: int | None, chunk_id: int, key: str, model: str, reason: str
    ) -> None:
        assert section_id is not None
        with Session(self.engine) as s:
            s.add(Item(section_id=section_id, chunk_id=chunk_id, type="insufficient",
                       payload={"reason": reason}, status="rejected", verify_reason=reason,
                       prompt_version=self.generate_prompt.id, model=model,
                       cache_key=key))  # fmt: skip
            s.commit()

    def _store(
        self,
        section_id: int | None,
        chunk_id: int,
        chunk_start: int,
        chunk_len: int,
        key: str,
        model: str,
        cands: list[Candidate],
    ) -> int:
        assert section_id is not None
        stored = 0
        with Session(self.engine) as s:
            lesson_item: Item | None = None
            for c in cands:
                start, end = c.source if c.source else (0, chunk_len)
                payload = {
                    **c.model.model_dump(),
                    "source": {"start": chunk_start + start, "end": chunk_start + end},
                    "verify": {"first": c.first_verdict, "final": c.verdict},
                }
                item = Item(
                    section_id=section_id,
                    chunk_id=chunk_id,
                    parent_id=lesson_item.id if lesson_item else None,
                    type=c.type,
                    payload=payload,
                    source_quote=getattr(c.model, "source_quote", None),
                    status="active" if c.verdict == "pass" else "rejected",
                    verify_reason=c.reason or None,
                    prompt_version=self.generate_prompt.id,
                    model=model,
                    cache_key=key,
                )
                s.add(item)
                s.flush()
                if c.type == "lesson":
                    lesson_item = item
                stored += c.verdict == "pass"
                if c.type == "diagram" and c.verdict == "pass" and isinstance(c.model, DiagramSpec):
                    for q in diagram_questions(c.model, key):
                        s.add(
                            Item(
                                section_id=section_id,
                                chunk_id=chunk_id,
                                parent_id=lesson_item.id if lesson_item else None,
                                type="diagram_q",
                                payload={**q, "source": payload["source"], "diagram_item": item.id},
                                source_quote=c.model.source_quote,
                                status="active",
                                prompt_version=self.generate_prompt.id,
                                model=model,
                                cache_key=key,
                            )
                        )
                        stored += 1
            s.commit()
        return stored

    async def regenerate_item(
        self, item_id: int, reason: str, job_id: int | None = None
    ) -> ChunkOutcome:
        """Replace one flagged question with a repaired version (fix → verify)."""
        with Session(self.engine) as s:
            item = s.get(Item, item_id)
            if item is None or item.chunk_id is None:
                return ChunkOutcome("failed", error="item not found")
            if item.type == "diagram_q":  # regenerate the diagram it came from
                diagram_id = item.payload.get("diagram_item")
                diagram = s.get(Item, diagram_id) if isinstance(diagram_id, int) else None
                if diagram is None:
                    return ChunkOutcome("failed", error="diagram not found")
                item = diagram
            chunk = s.get(Chunk, item.chunk_id)
            if chunk is None:
                return ChunkOutcome("failed", error="chunk not found")
            classes: dict[str, type[BaseModel]] = {
                "mcq": MCQ,
                "flashcard": Flashcard,
                "open": OpenPrompt,
                "diagram": DiagramSpec,
            }
            model_cls = classes.get(item.type)
            if model_cls is None:
                return ChunkOutcome("failed", error=f"can't regenerate a {item.type}")
            try:
                model = model_cls.model_validate(item.payload)
            except ValueError as exc:
                return ChunkOutcome("failed", error=f"stored item is invalid: {exc}")
            text, chunk_start, key = chunk.text, chunk.char_start, item.cache_key
            original = item.model_copy()
        why = f"The reader flagged this item as wrong: {reason or 'no reason given'}"
        cand = Candidate(f"{original.type}-1", original.type, model, "fix", "fix", why)
        rec = Recorder(self.engine, job_id)
        await self._fix_round(text, [cand], rec)
        if cand.verdict != "pass":
            return ChunkOutcome(
                "failed", rec.cost_usd, error=f"replacement not verified: {cand.reason}"
            )
        stored = self._store_replacement(original, cand, chunk_start, key)
        return ChunkOutcome("stored", rec.cost_usd, stored, 0, 1, calls=len(rec.records))

    def _store_replacement(self, original: Item, c: Candidate, chunk_start: int, key: str) -> int:
        start, end = c.source or (0, 0)
        payload = {
            **c.model.model_dump(),
            "source": {"start": chunk_start + start, "end": chunk_start + end},
            "verify": {"first": "fix", "final": "pass"},
            "replaces": original.id,
        }
        with Session(self.engine) as s:
            item = Item(
                section_id=original.section_id,
                chunk_id=original.chunk_id,
                parent_id=original.parent_id,
                type=original.type,
                payload=payload,
                source_quote=getattr(c.model, "source_quote", None),
                status="active",
                verify_reason="regenerated after a flag",
                prompt_version=self.fix_prompt.id,
                model=self.router.routes("generate")[0].model,
                cache_key=key,
            )
            s.add(item)
            s.flush()
            new_items = [item]
            if original.type == "diagram" and isinstance(c.model, DiagramSpec):
                # The old diagram's questions go with it.
                for old_q in s.exec(select(Item).where(Item.type == "diagram_q",
                                                       Item.status == "active")):  # fmt: skip
                    if old_q.payload.get("diagram_item") == original.id:
                        old_q.status = "flagged"
                        s.add(old_q)
                for q in diagram_questions(c.model, f"{key}:{item.id}"):
                    qi = Item(
                        section_id=original.section_id,
                        chunk_id=original.chunk_id,
                        parent_id=original.parent_id,
                        type="diagram_q",
                        payload={**q, "source": payload["source"], "diagram_item": item.id},
                        source_quote=c.model.source_quote,
                        status="active",
                        prompt_version=self.fix_prompt.id,
                        model=item.model,
                        cache_key=key,
                    )
                    s.add(qi)
                    new_items.append(qi)
            s.flush()
            # If the lesson was already opened, the replacements become cards right away.
            parent = s.get(Item, original.parent_id) if original.parent_id else None
            if parent is not None and parent.opened_at is not None:
                now = datetime.now(UTC)
                for ni in new_items:
                    if ni.type in CARD_TYPES:
                        s.add(Card(item_id=ni.id or 0, due=now))
            s.commit()
            return len(new_items)
