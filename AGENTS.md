# AGENTS.md — rules for coding agents

BookDrill is a single-user, self-hosted app that turns a technical book (PDF or EPUB) into daily lessons, quizzes and flashcards scheduled with FSRS, using any configured LLM provider. These rules apply to every task in this repo.

## Before you write code
- Read `docs/README.md`, then the current milestone in `docs/08-milestones.md` and every doc it links.
- Check `docs/PROGRESS.md` (current milestone) and `docs/OPEN-QUESTIONS.md` (answers and decisions already made).
- Write a 5–10 line plan (files to touch, tests to add) in your PR description or session notes before editing.

## Golden rules
1. **One milestone at a time.** Meet its acceptance criteria, update `docs/PROGRESS.md`, stop.
2. **No vendor SDK outside `bookdrill/llm/adapters/`.** Pipeline, scheduler and API code ask the router for a role (`generate`, `verify`, `grade`); config picks provider and model. Switching provider is a config change, never a code change.
3. **Prompts are provider-neutral.** Plain system + user messages in versioned `prompts/*.md`. A provider-specific tweak goes in `prompt_overrides` in config, never in code.
4. **Every item is grounded.** Each generated item keeps `chunk_id`, character offsets and a `source_quote` (≤ 25 words), and is stored only after the `verify` role passes it. Never show an item that has no source link.
5. **One schema, every provider.** Item and spec shapes are Pydantic v2 models in `bookdrill/core/schemas/`. The same model drives the prompt's JSON schema and the parse. A bad response marks one item failed; it never crashes a job.
6. **Cache by content.** Cache key = hash(chunk_text + prompt_version + model). Same key, no LLM call. Changing a prompt means bumping its `prompt_version`.
7. **Cost is visible before it is spent.** Every generation job shows an estimate first and respects the per-job spend cap in config. Every LLM call is logged to `llm_calls`.
8. **Tests never call a live LLM.** Use recorded fixtures; live smoke tests are opt-in (`LIVE_LLM=1`). No API key is needed for `uv run pytest` or CI.
9. **Secrets only from env vars.** Never put keys in `config.yaml`, code, fixtures or logs.
10. **No book content in git.** Book files, extracted text and generated items live under `data/` (git-ignored). Test fixtures use public-domain or self-written text only.
11. **Mobile first.** Check every UI change in a phone viewport with touch. The daily session must load in < 2 s on a phone.
12. **No new runtime dependency without an ADR** in `docs/adr/`. Pin exact versions (`uv.lock`, `pnpm-lock.yaml` with `save-exact`).
13. **Never weaken a test to make it pass.** Fix the code, or explain in the PR why the test was wrong.
14. **Ambiguity:** pick the simplest option consistent with the docs, log it under "Decisions made by agents" in `docs/OPEN-QUESTIONS.md`, keep going. Stop and ask the human only when a choice is expensive to reverse (database schema shape, data loss, a new service or paid account).

## Commands (created in M0 — keep them working)
| Command | Does |
|---|---|
| `uv sync` | Install Python deps |
| `pnpm --dir web install` | Install frontend deps |
| `make dev` | API (uvicorn, reload) + web (Vite) on `0.0.0.0`; prints a LAN URL for the phone |
| `make test` | `uv run pytest` + `pnpm --dir web test` |
| `make lint` / `make typecheck` | ruff check + format check, ESLint + Prettier / mypy + `tsc -b` |
| `make e2e` | Playwright, phone viewport, against a seeded sample book |
| `docker compose up` | api + web, production build |
| `uv run bookdrill providers health` | Ping every configured provider |
| `uv run bookdrill ingest <file>` | Parse a book and print the detected TOC (no LLM calls) |

## Definition of done (every task)
- [ ] `make lint && make typecheck && make test` pass.
- [ ] New logic has tests; a pipeline or adapter change has a fixture-based test (`docs/09-testing.md`).
- [ ] No errors in the browser console or API log during a manual run.
- [ ] Docs updated in the same change if behavior, config keys, schema, API or commands changed.
- [ ] `docs/PROGRESS.md` updated (status, notes, which device/browser you checked).

## Repo map
```
bookdrill/api       FastAPI routes
bookdrill/core      parsing, chunking, pipeline, scheduler, schemas
bookdrill/llm       base.py, router.py, adapters/
bookdrill/db        SQLModel models, Alembic migrations
prompts/            generate.md, verify.md, grade.md (versioned)
web/                React + Vite + Tailwind PWA
tests/              pytest, recorded LLM fixtures
docs/               specs
```

## When stuck
- Reproduce with a failing test against a recorded fixture first.
- Use `LOG_LEVEL=debug` on the API and `?debug=1` on the web app.
- Look at `llm_calls` for the exact prompt hash, model, tokens and latency of a bad call.
- If two docs disagree: `03-llm-layer.md` wins on provider behavior, `05-data-api.md` on schema and API shapes, `08-milestones.md` on scope. Log the conflict in `docs/OPEN-QUESTIONS.md`.

## Commits and PRs
Conventional Commits (`feat(llm): add gemini adapter`). Small, focused PRs. PR description: what, why, how tested (devices), docs touched, risks. Details: `docs/10-conventions.md`.
