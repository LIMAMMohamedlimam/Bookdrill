"""Per-chapter incident scenarios: generate → structural checks (schema) → verify → fix once."""

from __future__ import annotations

import json
from dataclasses import dataclass

from sqlalchemy.engine import Engine
from sqlmodel import Session, col, select

from bookdrill.config import AppConfig
from bookdrill.core.chunking import estimate_tokens
from bookdrill.core.grounding import locate_quote
from bookdrill.core.pipeline import ChunkOutcome, Recorder, cache_key
from bookdrill.core.prompts import load_prompt
from bookdrill.core.schemas import IncidentOutput, IncidentScenario, VerifyOutput
from bookdrill.db.models import Book, Item, LLMCall, Section
from bookdrill.llm.base import Message
from bookdrill.llm.router import LLMRouter


def chapter_of(session: Session, section: Section) -> Section:
    current = section
    seen = set()
    while current.parent_id is not None and current.id not in seen:
        seen.add(current.id)
        parent = session.get(Section, current.parent_id)
        if parent is None:
            break
        current = parent
    return current


def chapter_sections(session: Session, chapter: Section) -> list[Section]:
    """The chapter and every section under it, in book order."""
    ordered = list(
        session.exec(
            select(Section)
            .where(Section.book_id == chapter.book_id)
            .order_by(col(Section.position))
        )
    )
    out, inside = [], False
    for s in ordered:
        if s.id == chapter.id:
            inside = True
        elif inside and s.level <= chapter.level:
            break
        if inside and s.enabled:
            out.append(s)
    return out


def chapter_text(sections: list[Section], max_chars: int) -> str:
    """Join the chapter's sections, trimming each proportionally to fit max_chars."""
    total = sum(len(s.text) for s in sections) or 1
    parts = []
    for s in sections:
        share = max(400, int(max_chars * len(s.text) / total))
        parts.append(s.text[:share])
    return "\n\n".join(parts)[:max_chars]


@dataclass
class ChapterPlan:
    chapter_id: int
    tokens: int


def plan_chapters(
    session: Session, sections: list[Section], config: AppConfig
) -> list[ChapterPlan]:
    """Chapters touched by `sections` that are long enough for an incident."""
    if config.incidents.per_chapter == 0:
        return []
    plans: dict[int, ChapterPlan] = {}
    max_chars = int(config.incidents.max_input_tokens * config.llm.chars_per_token)
    for s in sections:
        chapter = chapter_of(session, s)
        if chapter.id is None or chapter.id in plans:
            continue
        text = chapter_text(chapter_sections(session, chapter), max_chars)
        tokens = estimate_tokens(text, config.llm.chars_per_token)
        if tokens >= config.incidents.min_chapter_tokens:
            plans[chapter.id] = ChapterPlan(chapter.id, tokens)
    return list(plans.values())


class IncidentGenerator:
    def __init__(self, engine: Engine, router: LLMRouter, config: AppConfig) -> None:
        self.engine = engine
        self.router = router
        self.config = config
        self.prompt = load_prompt("incident")
        self.verify_prompt = load_prompt("incident_verify")

    def _load(self, chapter_id: int) -> tuple[Section, str, str] | None:
        with Session(self.engine) as s:
            chapter = s.get(Section, chapter_id)
            if chapter is None:
                return None
            book = s.get(Book, chapter.book_id)
            max_chars = int(
                self.config.incidents.max_input_tokens * self.config.llm.chars_per_token
            )
            text = chapter_text(chapter_sections(s, chapter), max_chars)
            return chapter, text, book.title if book else ""

    def key(self, text: str) -> str:
        return cache_key(text, self.prompt.id, self.router.routes("generate")[0].model)

    def is_cached(self, session: Session, chapter_id: int, text: str) -> bool:
        return (
            session.exec(
                select(Item.id).where(
                    Item.section_id == chapter_id,
                    Item.type.in_(["incident", "incident_none"]),  # type: ignore[attr-defined]
                    Item.cache_key == self.key(text),
                    Item.status != "flagged",
                )
            ).first()
            is not None
        )

    async def process_chapter(self, chapter_id: int, job_id: int | None = None) -> ChunkOutcome:
        loaded = self._load(chapter_id)
        if loaded is None:
            return ChunkOutcome("failed", error=f"chapter {chapter_id} no longer exists")
        chapter, text, book_title = loaded
        key = self.key(text)
        with Session(self.engine) as s:
            if self.is_cached(s, chapter_id, text):
                route = self.router.routes("generate")[0]
                s.add(LLMCall(job_id=job_id, role="generate", provider=route.provider,
                              model=route.model, cache_hit=True))  # fmt: skip
                s.commit()
                return ChunkOutcome("cached")

        rec = Recorder(self.engine, job_id)
        messages = self.prompt.render(
            book_title=book_title,
            chapter_title=chapter.title,
            count=str(self.config.incidents.per_chapter),
            text=text,
        )
        gen = await self.router.structured(
            "generate", messages, IncidentOutput, prompt_name="incident", recorder=rec
        )
        if gen.value is None:
            return ChunkOutcome("failed", rec.cost_usd, error=f"incident: {gen.error}")
        if gen.value.insufficient:
            self._store(chapter_id, key, gen.model, [], insufficient=True)
            return ChunkOutcome("insufficient", rec.cost_usd)

        scenarios = gen.value.scenarios[: self.config.incidents.per_chapter]
        results: list[tuple[IncidentScenario, str, str, str]] = []  # scenario, first, final, reason
        verdicts = await self._verify(text, scenarios, rec)
        for i, sc in enumerate(scenarios):
            sid = f"incident-{i + 1}"
            verdict, reason = verdicts.get(sid, ("fix", "no verdict returned"))
            if verdict == "pass" and locate_quote(text, sc.source_quote) is None:
                verdict, reason = "fix", "source_quote is not an exact quote from the text"
            first = verdict
            if verdict == "fix":
                fixed = await self._fix(messages, sc, reason, rec)
                if fixed is not None and locate_quote(text, fixed.source_quote) is not None:
                    again = await self._verify(text, [fixed], rec)
                    if again.get("incident-1", ("reject", ""))[0] == "pass":
                        sc, verdict, reason = fixed, "pass", "fixed"
                    else:
                        verdict = "reject"
                else:
                    verdict, reason = "reject", f"not fixed ({reason})"
            results.append((sc, first, verdict, reason))

        stored = self._store(chapter_id, key, gen.model, results, text=text)
        passed = sum(1 for _, first, _, _ in results if first == "pass")
        return ChunkOutcome("stored", rec.cost_usd, stored, passed, len(results))

    async def _verify(
        self, text: str, scenarios: list[IncidentScenario], rec: Recorder
    ) -> dict[str, tuple[str, str]]:
        items = json.dumps(
            [{"id": f"incident-{i + 1}", **sc.model_dump()} for i, sc in enumerate(scenarios)],
            ensure_ascii=False,
        )
        res = await self.router.structured(
            "verify",
            self.verify_prompt.render(text=text, items=items),
            VerifyOutput,
            prompt_name="incident_verify",
            recorder=rec,
        )
        if res.value is None:
            return {}
        return {v.id: (v.verdict, v.reason) for v in res.value.verdicts}

    async def _fix(
        self, messages: list[Message], sc: IncidentScenario, reason: str, rec: Recorder
    ) -> IncidentScenario | None:
        repair = [
            *messages,
            Message("assistant", json.dumps({"scenarios": [sc.model_dump()]})),
            Message(
                "user",
                f"A reviewer found a problem: {reason}. Return the corrected scenario "
                'only, as {"scenarios": [ ... ]}.',
            ),
        ]
        res = await self.router.structured(
            "generate", repair, IncidentOutput, prompt_name="incident", recorder=rec
        )
        if res.value is None or not res.value.scenarios:
            return None
        return res.value.scenarios[0]

    def _store(
        self,
        chapter_id: int,
        key: str,
        model: str,
        results: list[tuple[IncidentScenario, str, str, str]],
        *,
        insufficient: bool = False,
        text: str = "",
    ) -> int:
        stored = 0
        with Session(self.engine) as s:
            chapter = s.get(Section, chapter_id)
            if insufficient or not results:
                s.add(Item(section_id=chapter_id, type="incident_none", payload={},
                           status="rejected", verify_reason="insufficient",
                           prompt_version=self.prompt.id, model=model, cache_key=key))  # fmt: skip
            for sc, first, final, reason in results:
                loc = locate_quote(chapter.text if chapter else "", sc.source_quote)
                payload = {
                    **sc.model_dump(),
                    "best_path": sc.best_path(),
                    "verify": {"first": first, "final": final},
                    "source": {"start": loc[0], "end": loc[1]} if loc else None,
                }
                s.add(
                    Item(
                        section_id=chapter_id,
                        type="incident",
                        payload=payload,
                        source_quote=sc.source_quote,
                        status="active" if final == "pass" else "rejected",
                        verify_reason=reason or None,
                        prompt_version=self.prompt.id,
                        model=model,
                        cache_key=key,
                    )
                )
                stored += final == "pass"
            s.commit()
        return stored
