"""Estimate, generation jobs, provider health and costs."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, col, func, select

from bookdrill.api.books import get_book_or_404
from bookdrill.api.schemas import (
    CostLine,
    CostsOut,
    EstimateOut,
    GenerateRequest,
    JobOut,
    ProviderHealthOut,
    RoleEstimateOut,
)
from bookdrill.api.state import AppState, get_session, get_state
from bookdrill.core.estimate import Estimate, estimate
from bookdrill.db.models import Job, LLMCall

router = APIRouter()


def job_out(job: Job) -> JobOut:
    assert job.id is not None
    return JobOut(
        id=job.id,
        book_id=job.book_id,
        kind=job.kind,
        status=job.status,
        progress=job.progress,
        total=job.total,
        spent_usd=job.spent_usd,
        cap_usd=float(job.params.get("cap_usd", 0.0)),
        error=job.error,
        stats={k: int(v) for k, v in (job.params.get("stats") or {}).items()},
        created_at=job.created_at,
        finished_at=job.finished_at,
    )


def _estimate(
    session: Session, state: AppState, book_id: int, body: GenerateRequest
) -> tuple[Estimate, bool]:
    get_book_or_404(session, book_id)
    est = estimate(
        session, state.pipeline, state.router, state.config, book_id, body.section_ids, body.cap_usd
    )
    missing = state.router.missing_keys(["generate", "verify"])
    can_start = bool(est.chunk_ids) and est.total_usd <= est.cap_usd and not missing
    return est, can_start


@router.post("/books/{book_id}/estimate", response_model=EstimateOut)
def estimate_book(
    book_id: int,
    body: GenerateRequest,
    session: Session = Depends(get_session),
    state: AppState = Depends(get_state),
) -> EstimateOut:
    est, can_start = _estimate(session, state, book_id, body)
    return EstimateOut(
        sections=est.sections,
        chunks=est.chunks,
        cached_chunks=est.cached_chunks,
        skipped_short=est.skipped_short,
        incident_chapters=est.incident_chapters,
        roles=[RoleEstimateOut(**r.__dict__) for r in est.roles],
        total_usd=round(est.total_usd, 4),
        cap_usd=est.cap_usd,
        warnings=est.warnings,
        can_start=can_start,
    )


@router.post("/books/{book_id}/generate", response_model=JobOut)
def generate_book(
    book_id: int,
    body: GenerateRequest,
    session: Session = Depends(get_session),
    state: AppState = Depends(get_state),
) -> JobOut:
    active = session.exec(
        select(Job).where(Job.book_id == book_id, col(Job.status).in_(["pending", "running"]))
    ).first()
    if active:
        raise HTTPException(409, f"Job {active.id} is already running for this book.")
    est, can_start = _estimate(session, state, book_id, body)
    if not can_start:
        if not est.chunk_ids:
            raise HTTPException(409, "Nothing to generate: no long-enough sections are selected.")
        raise HTTPException(409, " ".join(est.warnings) or "This job can't start.")
    job = Job(
        book_id=book_id,
        kind="generate",
        total=len(est.chunk_ids) + len(est.chapters),
        params={
            "chunk_ids": est.chunk_ids,
            "chapters": {str(k): v for k, v in est.chapters.items()},
            "cap_usd": est.cap_usd,
            "estimate_usd": est.total_usd,
        },
    )
    session.add(job)
    session.commit()
    session.refresh(job)
    state.runner.notify()
    return job_out(job)


def _job_or_404(session: Session, job_id: int) -> Job:
    job = session.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "Job not found.")
    return job


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: int, session: Session = Depends(get_session)) -> JobOut:
    return job_out(_job_or_404(session, job_id))


@router.post("/jobs/{job_id}/stop", response_model=JobOut)
def stop_job(job_id: int, session: Session = Depends(get_session)) -> JobOut:
    job = _job_or_404(session, job_id)
    if job.status in ("pending", "running"):
        job.params = {**job.params, "stop_requested": True}
        if job.status == "pending":
            job.status, job.error = "stopped", "Stopped before it started."
            job.finished_at = datetime.now(UTC)
        session.add(job)
        session.commit()
        session.refresh(job)
    return job_out(job)


@router.get("/providers/health", response_model=list[ProviderHealthOut])
async def providers_health(state: AppState = Depends(get_state)) -> list[ProviderHealthOut]:
    return [ProviderHealthOut(**h.__dict__) for h in await state.router.health()]


def _lines(session: Session, column: object) -> list[CostLine]:
    rows = session.exec(
        select(
            column,  # type: ignore[call-overload]
            func.count(),
            func.sum(LLMCall.input_tokens),
            func.sum(LLMCall.output_tokens),
            func.sum(LLMCall.cost_usd),
        )
        .where(col(LLMCall.cache_hit).is_(False))
        .group_by(column)
    )
    return [
        CostLine(
            key=str(k),
            calls=int(n),
            input_tokens=int(i or 0),
            output_tokens=int(o or 0),
            cost_usd=round(float(c or 0), 4),
        )
        for k, n, i, o, c in rows
    ]


@router.get("/costs", response_model=CostsOut)
def costs(session: Session = Depends(get_session)) -> CostsOut:
    since = datetime.now(UTC) - timedelta(days=30)
    total = session.exec(select(func.sum(LLMCall.cost_usd))).one() or 0.0
    recent = (
        session.exec(select(func.sum(LLMCall.cost_usd)).where(LLMCall.created_at >= since)).one()
        or 0.0
    )
    calls = session.exec(
        select(func.count()).select_from(LLMCall).where(col(LLMCall.cache_hit).is_(False))
    ).one()
    hits = session.exec(
        select(func.count()).select_from(LLMCall).where(col(LLMCall.cache_hit).is_(True))
    ).one()
    failed = session.exec(
        select(func.count()).select_from(LLMCall).where(col(LLMCall.error).is_not(None))
    ).one()
    return CostsOut(
        total_usd=round(float(total), 4),
        last_30_days_usd=round(float(recent), 4),
        calls=int(calls),
        cache_hits=int(hits),
        failed_calls=int(failed),
        by_role=_lines(session, LLMCall.role),
        by_model=_lines(session, LLMCall.model),
    )
