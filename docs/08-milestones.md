# 08 — Milestones

Work strictly in order. Each milestone ends with every acceptance box checked, `PROGRESS.md` updated, and a short demo note (what a human should try). The PRD plans ~5 weeks of evenings and weekends: M1–M5 are its weeks 1–5; M0 is added so every later session starts from working commands and CI.

---

## M0 — Bootstrap (S)
**Goal:** an empty but working repo with CI.

Deliverables
- `pyproject.toml` (Python 3.12, uv, exact pins in `uv.lock`), ruff, mypy (strict on `bookdrill/llm` and `bookdrill/core`), pytest.
- `web/`: React + Vite + Tailwind + vite-plugin-pwa skeleton, TypeScript strict, ESLint + Prettier, Vitest, Playwright with a phone viewport.
- `Makefile` with every command in `AGENTS.md`; `make dev` prints the LAN URL.
- FastAPI app with `GET /healthz`; web shows "BookDrill" and the API health.
- `config.yaml` schema (Pydantic) loading with a clear error for bad keys; `config.example.yaml` committed.
- SQLModel + Alembic wired to `data/bookdrill.sqlite`; first migration with all tables from 05.
- GitHub Actions: lint, typecheck, test on every push (no API keys).
- `.github/pull_request_template.md`.

Acceptance
- [ ] Fresh clone: `uv sync && pnpm --dir web install && make dev` works; a phone on the same network opens the LAN URL and sees the API health.
- [ ] CI is green.
- [ ] Pinned versions recorded in `PROGRESS.md`.

## M1 — Ingest (M) · PRD week 1
**Goal:** a correct, editable TOC for DDIA with no LLM calls.

Deliverables
- EPUB parser (ebooklib + BeautifulSoup, uses nav/TOC) and PDF parser (PyMuPDF outline; heading detection from font size and bold runs as fallback).
- Book → Chapter → Section with clean text, char offsets and page/anchor refs, stored in SQLite.
- Front matter, index and references disabled by default.
- `POST /books`, `GET /books/{id}`, `PATCH /sections/{id}` (rename, enable/disable, merge, split).
- Book screen with TOC editor; `uv run bookdrill ingest <file>` CLI.
- Chunker (1,500–4,000 tokens, split on sub-headings then paragraphs, 10% overlap, offsets kept).

Acceptance
- [ ] DDIA TOC correct: ≥ 95% of sections right before manual edits (checked by the human against the book; the agent tests on public-domain fixtures).
- [ ] Merge / split / rename in the UI persist and re-chunk.
- [ ] Parser and chunker unit tests on fixture books (EPUB and PDF).

## M2 — LLM layer + generation (L) · PRD week 2
**Goal:** chapter 5 generated, verified and stored on two providers.

Deliverables
- `llm/base.py` interface, router, `openai_compat`, `anthropic` and `gemini` adapters; retries, backoff, per-provider concurrency, fallback chain.
- Structured output strategy (native schema → schema-in-prompt → repair → one retry → mark failed).
- Item schemas (lesson, mcq, flashcard, open, diagram spec) in `core/schemas/`.
- `prompts/generate.md`, `prompts/verify.md` with `prompt_version`.
- Pipeline: estimate → generate → verify (`pass | fix | reject`) → store; content-hash cache; `llm_calls` log with cost.
- asyncio job runner on the `jobs` table, resumes `pending` chunks after restart; `POST /books/{id}/estimate`, `POST /books/{id}/generate`, `GET /jobs/{id}`, `GET /providers/health`.
- Adapter contract test suite with recorded fixtures; opt-in live smoke test.

Acceptance
- [ ] Chapter 5 generated on 2 providers with config changes only.
- [ ] ≥ 85% of items pass the grounding check on first generation.
- [ ] Re-running generation on an unchanged section makes zero LLM calls.
- [ ] Killing the process mid-job and restarting resumes without duplicate items.
- [ ] Estimate is shown before the job starts; the per-job spend cap stops a job that would exceed it.

## M3 — Learning loop (M) · PRD week 3
**Goal:** a daily session playable on the phone.

Deliverables
- Cards for every active item; FSRS via `fsrs` with default parameters.
- `GET /session/today` (due first, capped at 20, oldest first; then one new lesson in book order), `POST /reviews`.
- Screens: Library, Book roadmap (book order, any lesson opens directly), Today, Lesson (Markdown), Quiz card, Settings (provider health, costs). "Source" button on every item opening the exact passage.
- Wrong MCQ answer forced to Again.

Acceptance
- [ ] Session playable on a real Android phone (Chrome), loads in < 2 s.
- [ ] A wrong answer reschedules the card within 1 day; a correct "easy" answer pushes it out several days (unit test on the scheduler + manual check).
- [ ] Every question's source link opens the exact passage.
- [ ] A lesson opened out of order from the roadmap gets cards, and the daily new lesson skips it.

## M4 — Diagrams + incidents (M) · PRD week 4
**Goal:** one DDIA chapter with a working diagram and a playable incident.

Deliverables
- Diagram spec schema (≤ 12 nodes) and screen: layout from JSON, tap-to-reveal, "what goes here?" (4 options) as FSRS cards.
- Incident scenario schema (depth ≤ 4, 3–4 steps, 2–4 choices each, every path resolves) and a per-chapter generate call.
- Verify rules: nodes, edges and choices grounded in the chapter; exactly one best path; reject outside facts.
- Incident screen and scoring (best path first try = Good, recovered = Hard).

Acceptance
- [ ] One DDIA chapter has a working diagram and an incident you can play on the phone.
- [ ] Schema validation rejects trees deeper than 4, dead-end paths, or more than one best path (unit tests).

## M5 — Harden (M) · PRD week 5
**Goal:** every v1 acceptance criterion ticked.

Deliverables
- Flag / regenerate (`POST /items/{id}/flag`), flagged items hidden.
- Placement quiz per chapter; "explain why" questions graded by the `grade` role.
- Stats (streak, due today, retention %) and `GET /stats`.
- Service worker caches today's session; answers queue offline and sync when back online.
- Docker Compose (api + web) for laptop or a small VPS; optional shared token for exposed deployments.
- Third and fourth providers verified: local Ollama and DeepSeek, both via `openai_compat`.

Acceptance
- [ ] All v1 acceptance criteria in `01-product-brief.md` ticked.
- [ ] A review completed in airplane mode syncs when back online.
- [ ] `docker compose up` on a clean machine serves the app.

---

## After v1
- Two-week daily-use check (14 of 14 days), flag rate < 5%, full-book cost < $7: tracked by the human in `PROGRESS.md`.
- v2 design challenges: see `11-v2-design-challenges.md`. Not started before v1 is done.
