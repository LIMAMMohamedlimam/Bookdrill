# ADR-0002 — One process, one SQLite file

- Status: Accepted
- Date: 2026-11-28

## Context
One user, one book at a time, a few hundred reviews a week. Backup should be copying a folder.

## Decision
One FastAPI process; SQLModel over a single SQLite file in `data/`, with Alembic migrations. Uploaded books sit next to it in `data/books/`.

## Consequences
- Backup and move = copy `data/`. No database server to run.
- Writes are serialized; fine for one user plus one background job.
- Multi-user (a non-goal) would need a rethink.

## Alternatives considered
- Postgres: more ops for no v1 benefit.
