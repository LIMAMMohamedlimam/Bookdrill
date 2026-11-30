"""Background generation jobs: an asyncio worker inside the API process (ADR-0003).

Jobs live in the `jobs` table. A job left "running" by a crash or restart is
picked up again; finished chunks are cache hits, so nothing is duplicated.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.engine import Engine
from sqlmodel import Session, col, select

from bookdrill.config import AppConfig
from bookdrill.core.estimate import chunk_cost, incident_cost
from bookdrill.core.flagging import regenerate
from bookdrill.core.incidents import IncidentGenerator
from bookdrill.core.pipeline import ChunkOutcome, Pipeline
from bookdrill.db.models import Chunk, Job

log = logging.getLogger("bookdrill.jobs")

POLL_S = 2.0  # how often the idle worker looks for jobs
ACTIVE = ("pending", "running")


def _crash(exc: BaseException) -> str:
    """A short, readable error for the UI (full traceback goes to the log)."""
    while isinstance(exc, BaseExceptionGroup) and exc.exceptions:
        exc = exc.exceptions[0]  # show the real error, not "unhandled errors in a TaskGroup"
    return f"Internal error ({type(exc).__name__}: {exc}). See the server log."


@dataclass
class _RunState:
    spent: float
    stop: str | None = None


class JobRunner:
    def __init__(
        self,
        engine: Engine,
        pipeline: Pipeline,
        config: AppConfig,
        incidents: IncidentGenerator | None = None,
    ) -> None:
        self.engine = engine
        self.pipeline = pipeline
        self.config = config
        self.incidents = incidents or IncidentGenerator(engine, pipeline.router, config)
        self._wake = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._loop(), name="bookdrill-jobs")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    def notify(self) -> None:
        self._wake.set()

    def _next_job(self) -> int | None:
        with Session(self.engine) as s:
            return s.exec(
                select(Job.id).where(col(Job.status).in_(ACTIVE)).order_by(col(Job.id))
            ).first()

    async def _loop(self) -> None:
        while True:
            job_id = self._next_job()
            if job_id is None:
                self._wake.clear()
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._wake.wait(), POLL_S)
                continue
            try:
                await self.run_job(job_id)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # a bug must not kill the worker
                log.exception("job %s crashed", job_id)
                self._finish(job_id, "failed", _crash(exc))

    def _finish(self, job_id: int, status: str, error: str | None = None) -> None:
        with Session(self.engine) as s:
            job = s.get(Job, job_id)
            if job:
                job.status = status
                job.error = error or job.error
                job.finished_at = datetime.now(UTC)
                s.add(job)
                s.commit()

    async def run_regenerate(self, job_id: int, item_id: int, reason: str) -> None:
        with Session(self.engine) as s:
            job = s.get(Job, job_id)
            if job is None:
                return
            job.status = "running"
            s.add(job)
            s.commit()
        try:
            outcome = await regenerate(self.pipeline, self.incidents, item_id, reason, job_id)
        except Exception as exc:
            log.exception("regenerating item %s crashed", item_id)
            outcome = ChunkOutcome("failed", error=_crash(exc))
        stats = {"failed": 0, "stored": 0, "passed_first": 0, "checked": 0, "items": 0}
        errors: list[str] = []
        self._record(job_id, outcome, stats, errors, outcome.cost_usd)
        if outcome.status in ("stored", "cached"):
            self._finish(job_id, "done")
        else:
            self._finish(job_id, "failed", outcome.error or "Regeneration failed.")

    async def run_job(self, job_id: int) -> None:
        with Session(self.engine) as s:
            job = s.get(Job, job_id)
            if job is None or job.status not in ACTIVE:
                return
            if job.kind == "regenerate":
                item_id, reason = int(job.params["item_id"]), str(job.params.get("reason", ""))
            else:
                item_id = None
        if item_id is not None:
            await self.run_regenerate(job_id, item_id, reason)
            return
        with Session(self.engine) as s:
            job = s.get(Job, job_id)
            if job is None:
                return
            chunk_ids: list[int] = list(job.params.get("chunk_ids", []))
            chapters: dict[int, int] = {
                int(k): int(v) for k, v in (job.params.get("chapters") or {}).items()
            }  # chapter id → tokens
            cap = float(job.params.get("cap_usd", self.config.jobs.spend_cap_usd))
            job.status = "running"
            job.total = len(chunk_ids) + len(chapters)
            job.progress = 0
            s.add(job)
            s.commit()
            tokens = {
                c.id: c.token_count
                for c in s.exec(select(Chunk).where(col(Chunk.id).in_(chunk_ids)))
            }
            spent = job.spent_usd

        stats = {"failed": 0, "stored": 0, "passed_first": 0, "checked": 0, "items": 0}
        errors: list[str] = []
        state = _RunState(spent)
        sem = asyncio.Semaphore(self.config.jobs.concurrency)
        lock = asyncio.Lock()

        async def one(chunk_id: int) -> None:
            async with sem:
                async with lock:
                    if state.stop or self._stop_requested(job_id):
                        state.stop = state.stop or "Stopped."
                        return
                    expected = chunk_cost(
                        self.pipeline, self.pipeline.router, self.config, tokens.get(chunk_id, 0)
                    )
                    if state.spent + expected > cap:
                        state.stop = f"Spend cap of ${cap:.2f} reached; the rest was not generated."
                        return
                    state.spent += expected  # reserve it while the chunk runs
                try:
                    outcome = await self.pipeline.process_chunk(chunk_id, job_id)
                except Exception as exc:  # a bug in one chunk must not sink the whole job
                    log.exception("chunk %s crashed", chunk_id)
                    # Keep the reservation: its calls were logged to llm_calls, not returned here.
                    outcome = ChunkOutcome("failed", expected, error=_crash(exc))
                async with lock:
                    state.spent += outcome.cost_usd - expected
                    self._record(job_id, outcome, stats, errors, state.spent)

        # A TaskGroup cancels the other chunks if one raises, so nothing keeps running orphaned.
        async with asyncio.TaskGroup() as group:
            for cid in chunk_ids:
                group.create_task(one(cid))

        # Incidents need the whole chapter, so they run after its chunks.
        for chapter_id, chapter_tokens in chapters.items():
            if state.stop or self._stop_requested(job_id):
                state.stop = state.stop or "Stopped."
                break
            expected = incident_cost(self.pipeline.router, self.config, chapter_tokens)
            if state.spent + expected > cap:
                state.stop = f"Spend cap of ${cap:.2f} reached; the rest was not generated."
                break
            try:
                outcome = await self.incidents.process_chapter(chapter_id, job_id)
            except Exception as exc:
                log.exception("incident for chapter %s crashed", chapter_id)
                outcome = ChunkOutcome("failed", expected, error=_crash(exc))
            state.spent += outcome.cost_usd
            self._record(job_id, outcome, stats, errors, state.spent)

        total = len(chunk_ids) + len(chapters)
        if state.stop:
            self._finish(job_id, "stopped", state.stop)
        elif total and stats["failed"] == total:
            self._finish(job_id, "failed", errors[0] if errors else "Every chunk failed.")
        else:
            summary = f"{stats['failed']} chunk(s) failed: {errors[0]}" if errors else None
            self._finish(job_id, "done", summary)

    def _stop_requested(self, job_id: int) -> bool:
        with Session(self.engine) as s:
            job = s.get(Job, job_id)
            return job is None or bool(job.params.get("stop_requested"))

    def _record(
        self,
        job_id: int,
        outcome: ChunkOutcome,
        stats: dict[str, int],
        errors: list[str],
        spent: float,
    ) -> None:
        if outcome.status == "failed":
            stats["failed"] += 1
            if outcome.error:
                errors.append(outcome.error)
        stats["stored"] += outcome.status == "stored"
        stats["items"] += outcome.items
        stats["passed_first"] += outcome.passed_first
        stats["checked"] += outcome.checked
        with Session(self.engine) as s:
            job = s.get(Job, job_id)
            if job is None:
                return
            job.progress += 1
            job.spent_usd = round(max(spent, 0.0), 6)
            job.params = {**job.params, "stats": dict(stats)}
            s.add(job)
            s.commit()
