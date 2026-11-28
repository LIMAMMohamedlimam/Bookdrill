# ADR-0003 — In-process asyncio job runner on a jobs table

- Status: Accepted
- Date: 2026-11-28

## Context
Generation of a chapter takes minutes and must survive restarts, but there is one user and one job at a time.

## Decision
An asyncio worker inside the API process reads the `jobs` table (status, progress, error) and resumes `pending` chunks after a restart. The UI polls `GET /jobs/{id}` every 2 s.

## Consequences
- No Redis, Celery or second container.
- A long CPU-bound step would block the API; parsing runs in a thread pool if it ever does.
- Idempotency comes from the content-hash cache: a resumed chunk never duplicates stored items.

## Alternatives considered
- Celery + Redis: two more moving parts for a single user.
- FastAPI `BackgroundTasks`: lost on restart, no progress record.
