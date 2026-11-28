"""Token and cost estimates, shown before any generation job starts."""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlmodel import Session, col, select

from bookdrill.config import AppConfig, RoleName
from bookdrill.core.chunking import estimate_tokens
from bookdrill.core.incidents import (
    IncidentGenerator,
    chapter_sections,
    chapter_text,
    plan_chapters,
)
from bookdrill.core.pipeline import Pipeline
from bookdrill.db.models import Chunk, Section
from bookdrill.llm.router import LLMRouter

FIX_EXTRA_INPUT = 600  # tokens of items + reasons sent with a fix call
FIX_OUTPUT = 800  # tokens a fix call returns
REVERIFY_OUTPUT = 200


@dataclass
class RoleEstimate:
    role: str
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    price_known: bool = True


@dataclass
class Estimate:
    sections: int
    chunks: int
    cached_chunks: int
    skipped_short: int
    roles: list[RoleEstimate]
    total_usd: float
    cap_usd: float
    warnings: list[str] = field(default_factory=list)
    chunk_ids: list[int] = field(default_factory=list)  # chunks a job would process, in order
    chapters: dict[int, int] = field(default_factory=dict)  # incident chapters → tokens
    incident_chapters: int = 0


def plan_chunks(
    session: Session, book_id: int, section_ids: list[int] | None, config: AppConfig
) -> tuple[list[Section], list[Chunk], int]:
    """Sections and chunks to generate, in book order. Returns (sections, chunks, skipped_short)."""
    query = select(Section).where(Section.book_id == book_id).order_by(col(Section.position))
    sections = list(session.exec(query))
    if section_ids is not None:
        wanted = set(section_ids)
        sections = [s for s in sections if s.id in wanted]
    else:
        sections = [s for s in sections if s.enabled]
    chosen, chunks, skipped = [], [], 0
    for s in sections:
        sc = list(
            session.exec(
                select(Chunk).where(Chunk.section_id == s.id).order_by(col(Chunk.position))
            )
        )
        if sum(c.token_count for c in sc) < config.chunking.min_section_tokens:
            skipped += 1
            continue
        chosen.append(s)
        chunks += sc
    return chosen, chunks, skipped


def chunk_tokens(
    pipeline: Pipeline, config: AppConfig, chunk_tokens: int
) -> dict[str, tuple[int, int]]:
    """Expected (input, output) tokens per role for one chunk."""
    cpt = config.llm.chars_per_token
    gen_overhead = estimate_tokens(
        pipeline.generate_prompt.system + pipeline.generate_prompt.user, cpt
    )
    ver_overhead = estimate_tokens(pipeline.verify_prompt.system + pipeline.verify_prompt.user, cpt)
    est = config.estimate
    gen_in = gen_overhead + chunk_tokens + 400  # + JSON schema
    gen_out = est.generate_output_tokens
    ver_in = ver_overhead + chunk_tokens + gen_out
    ver_out = est.verify_output_tokens
    fix_in = int(est.fix_rate * (gen_overhead + chunk_tokens + FIX_EXTRA_INPUT))
    fix_out = int(est.fix_rate * FIX_OUTPUT)
    rever_in = int(est.fix_rate * (ver_overhead + chunk_tokens + FIX_OUTPUT))
    rever_out = int(est.fix_rate * REVERIFY_OUTPUT)
    return {
        "generate": (gen_in + fix_in, gen_out + fix_out),
        "verify": (ver_in + rever_in, ver_out + rever_out),
    }


def chunk_cost(pipeline: Pipeline, router: LLMRouter, config: AppConfig, tokens: int) -> float:
    total = 0.0
    for role, (i, o) in chunk_tokens(pipeline, config, tokens).items():
        model = router.routes(role)[0].model  # type: ignore[arg-type]
        total += router.cost(model, i, o)[0]
    return total


def incident_tokens(config: AppConfig, chapter_tokens: int) -> dict[str, tuple[int, int]]:
    inc = config.incidents
    overhead = 600  # prompt + schema
    gen_in = overhead + chapter_tokens + 800
    ver_in = overhead + chapter_tokens + inc.output_tokens
    return {
        "generate": (gen_in, inc.output_tokens),
        "verify": (ver_in, inc.verify_output_tokens),
    }


def incident_cost(router: LLMRouter, config: AppConfig, chapter_tokens: int) -> float:
    total = 0.0
    for role, (i, o) in incident_tokens(config, chapter_tokens).items():
        model = router.routes(role)[0].model  # type: ignore[arg-type]
        total += router.cost(model, i, o)[0]
    return total


def estimate(
    session: Session,
    pipeline: Pipeline,
    router: LLMRouter,
    config: AppConfig,
    book_id: int,
    section_ids: list[int] | None,
    cap_usd: float | None = None,
) -> Estimate:
    sections, chunks, skipped = plan_chunks(session, book_id, section_ids, config)
    todo = [c for c in chunks if not pipeline.is_cached(session, c)]
    roles: dict[str, RoleEstimate] = {}
    for role in ("generate", "verify"):
        route = router.routes(role)[0]
        roles[role] = RoleEstimate(role, route.provider, route.model)
    for c in todo:
        for role, (i, o) in chunk_tokens(pipeline, config, c.token_count).items():
            roles[role].input_tokens += i
            roles[role].output_tokens += o
    generator = IncidentGenerator(pipeline.engine, router, config)
    chapters: dict[int, int] = {}
    for plan in plan_chapters(session, sections, config):
        chapters[plan.chapter_id] = plan.tokens
        chapter = session.get(Section, plan.chapter_id)
        if chapter is None:
            continue
        max_chars = int(config.incidents.max_input_tokens * config.llm.chars_per_token)
        text = chapter_text(chapter_sections(session, chapter), max_chars)
        if generator.is_cached(session, plan.chapter_id, text):
            continue
        for role, (i, o) in incident_tokens(config, plan.tokens).items():
            roles[role].input_tokens += i
            roles[role].output_tokens += o
    warnings: list[str] = []
    for r in roles.values():
        cost, known = router.cost(r.model, r.input_tokens, r.output_tokens)
        r.cost_usd, r.price_known = cost, known
        if not known:
            warnings.append(f"No price for model {r.model} in config pricing; counted as $0.")
    role_names: list[RoleName] = ["generate", "verify"]
    for env in router.missing_keys(role_names):
        warnings.append(f"Set {env} before generating.")
    if skipped:
        warnings.append(f"{skipped} short section(s) skipped; merge them into a neighbour.")
    total = sum(r.cost_usd for r in roles.values())
    cap = config.jobs.spend_cap_usd if cap_usd is None else min(cap_usd, config.jobs.spend_cap_usd)
    if total > cap:
        warnings.append(
            f"Estimate ${total:.2f} is above the ${cap:.2f} spend cap; pick fewer sections "
            "or raise jobs.spend_cap_usd."
        )
    return Estimate(
        sections=len(sections),
        chunks=len(chunks),
        cached_chunks=len(chunks) - len(todo),
        skipped_short=skipped,
        roles=list(roles.values()),
        total_usd=total,
        cap_usd=cap,
        warnings=warnings,
        chunk_ids=[c.id for c in chunks if c.id is not None],
        chapters=chapters,
        incident_chapters=len(chapters),
    )
