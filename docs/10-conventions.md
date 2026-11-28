# 10 — Conventions

## Python
- Python 3.12, type hints everywhere; mypy strict on `bookdrill/llm` and `bookdrill/core`.
- ruff for lint and formatting. No bare `except`; never swallow errors.
- Pydantic models at every boundary (HTTP, config, LLM output, DB JSON columns).
- Async I/O for HTTP and LLM calls (httpx); no blocking calls in request handlers.
- Units in names when ambiguous: `latency_ms`, `cost_usd`, `token_count`.
- Functions ≤ 60 lines, files ≤ 400 lines; split before going over.

## Tunables
Numbers that shape behavior (chunk size, overlap, retry counts, concurrency, session cap, spend cap) live in `config.yaml` with defaults in the config schema, each with a unit and a one-line comment. No magic numbers in pipeline or scheduler code.

## TypeScript (web)
- `strict`, ESM only, no `any`. Validate API responses at the boundary.
- UI copy: sentence case, plain verbs; buttons say what happens ("Generate chapter", "Flag question"). Errors say what happened and what to do.

## Dependencies
- Few, maintained, permissively licensed. Exact versions. A new runtime dependency needs an ADR; anything in the stack table of `02-architecture.md` counts as decided.

## Git and PRs
- Short branches named `m<N>-<slug>`, merged to `main` via PR.
- Conventional Commits: `feat(llm): …`, `fix(parse): …`, `test(pipeline): …`, `docs: …`, `chore: …`.
- Aim under ~500 changed lines per PR, excluding fixtures and lock files.
- PR template: What / Why / How tested (commands, devices) / Docs updated / Risks and follow-ups.

## Docs as code
- Behavior, config key, schema, API or command changed → update the matching doc in the same PR.
- Architecture or dependency decision → new ADR (`docs/adr/NNNN-title.md`).
- Unresolved question → `OPEN-QUESTIONS.md`. Status → `PROGRESS.md`.
- Keep docs short; delete what's no longer true rather than adding caveats.
