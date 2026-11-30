# Progress

Current milestone: **v1 built** — waiting on the human checks below

Status values: Not started, In progress, Done, Blocked (say why).

| Milestone | Status | PR / commit | Notes |
|---|---|---|---|
| M0 Bootstrap | Done | branch `m0-m5-v1` | Real-phone check of the LAN URL still to do by a human |
| M1 Ingest | Done | branch `m0-m5-v1` | DDIA TOC accuracy (≥ 95%) must be checked by a human on the real book |
| M2 LLM layer + generation | Done | branch `m0-m5-v1` | Real providers untested (no keys here): chapter 5 on 2 providers and the ≥ 85% pass rate need a human run |
| M3 Learning loop | Done | branch `m0-m5-v1` | Load time < 2 s on a real Android phone still to check by a human |
| M4 Diagrams + incidents | Done | branch `m0-m5-v1` | A DDIA chapter with a real model still to check by a human |
| M5 Harden | Done | branch `m0-m5-v1` | See "v1 acceptance" for what still needs real keys, the real book or a real phone |

## v1 acceptance (from 01-product-brief.md)
Everything below passes with the fake provider in tests; the human column is what the agent could not do here (no API keys, no DDIA copy, no phone, no Ollama).

| Criterion | Automated | Still to do by a human |
|---|---|---|
| Upload EPUB → TOC → generate chapter 5 → lesson and quiz playable on phone | Fixture book, e2e on Pixel 7 emulation | Run on DDIA with real keys; play on a real Android phone |
| Same pipeline on OpenAI, Anthropic and local Ollama, config only | Adapter contract suite (30 cases) on recorded responses; real DeepSeek run on the fixture book (2026-11-30) | Real calls to OpenAI, Anthropic, Ollama: `uv run bookdrill providers health`, then generate one chapter per provider |
| Every question has a source link to the exact passage | `test_source_points_at_the_exact_passage`, e2e | — |
| Re-running an unchanged section makes zero LLM calls | `test_second_run_makes_zero_calls`, `test_generate_job_runs_and_rerun_makes_zero_calls` | — |
| Wrong answer back within 1 day; "Easy" pushes it out several days | `test_wrong_answer_soon_easy_answer_later` | — |
| Chapter detection ≥ 95% on DDIA | Parser tests on fixture EPUB/PDF | Compare the DDIA TOC by eye |
| ≥ 85% items pass the check first time; < 5% flagged | Measured on the Stats screen | Read the numbers after real generation and two weeks of use |
| Full book < $7; session load < 2 s on phone; 14/14 days | Estimate before every job; spend in Settings/Stats | Real run and real use |

## Pinned versions (fill in at M0, update on upgrades)
| Package | Version |
|---|---|
| python | 3.12 (`.python-version`) |
| uv | 0.11.32 |
| fastapi / uvicorn | 0.162.7 / 0.54.0 |
| sqlmodel / alembic | 0.0.50 / 1.20.1 |
| pydantic | 2.14.3 |
| httpx | 0.28.1 |
| pymupdf / ebooklib / beautifulsoup4 | 2.1 / 0.21 / 4.15.0 |
| fsrs | 6.3.3 |
| pytest / ruff / mypy | 9.2.0 / 0.17.5 / 2.4.1 |
| node / pnpm | 22 / 10.28.0 |
| react | 19.3.1 |
| vite / vite-plugin-pwa | 8.3.8 / 2.0.0 |
| tailwindcss | 4.3.5 |
| typescript / typescript-eslint | 6.0.3 / 8.72.2 |
| vitest / @playwright/test | 5.1.0 / 1.63.0 |

## Quality log (real book, by the human)
| Date | Book | Check | Result | Notes |
|---|---|---|---|---|

## Device log
| Date | Device | Browser / mode | Build | Session load | Notes |
|---|---|---|---|---|---|
| 2026-11-28 | Playwright Pixel 7 emulation | Chromium headless | M5 dev | n/a | Offline answer → banner → back online → synced; flag; placement; stats (e2e). Checked at 412 px, no console errors. |
| 2026-11-28 | Docker 29.9 (sandbox) | nginx + api containers | M5 compose | n/a | `docker compose up`: app, `/api/healthz`, upload into `./data`, provider health OK. Built with the sandbox CA added in throwaway copies of the Dockerfiles. |
| 2026-11-28 | Playwright Pixel 7 emulation | Chromium headless | M4 dev | n/a | Diagram tap-to-explain; incident wrong turn → try again → finish → saved (e2e). Checked at 412 px, no console errors. |
| 2026-11-28 | Playwright Pixel 7 emulation | Chromium headless | M3 dev | n/a | Today → lesson → questions → source sheet; roadmap → later lesson (e2e). Screens checked at 412 px, no console errors. |
| 2026-11-28 | Playwright Pixel 7 emulation | Chromium headless | M1 dev | n/a | Upload EPUB → TOC → rename via sheet (e2e). Screens checked at 412 px: no overflow, no console errors. |
| 2026-11-28 | Playwright Pixel 7 emulation | Chromium headless | M0 dev | n/a | Health shown through the Vite proxy. No real phone yet. |

## Changelog (newest first)
- 2026-11-30 — Fix: a `fix` verdict on a diagram crashed its chunk (`KeyError: 'diagram'`: the fix step's type tables were missing `diagram`), and the job runner let that one crash fail the whole job ("unhandled errors in a TaskGroup"). The fix step now handles diagrams; a chunk, incident or regeneration that raises is recorded as one failed step with a readable error and the job carries on. First real-provider run: DeepSeek (`deepseek-chat` for all roles) on the fixture book, 3 jobs, all done, ~$0.02 each, 97% first-pass. Added `config.deepseek.yaml`.
- 2026-11-28 — Fix: creating a review card is now atomic (`INSERT … ON CONFLICT DO NOTHING`). Two simultaneous `POST /api/incidents/{id}/play` calls (React StrictMode runs effects twice in dev) raced and one failed with a 500, which broke the incident e2e test in CI. Regression test: `tests/test_concurrency.py`.
- 2026-11-28 — M5 Harden. Flag any item (hidden at once) with optional background regeneration (question: fix + verify from its chunk; lesson: whole chunk; incident: whole chapter). Placement quiz per chapter from existing MCQs; aced lessons skipped, un-skip from the roadmap. LLM grading of explain-why answers (`prompts/grade.md`) with feedback and a suggested rating. Stats endpoint and screen (streak, due, retention, lessons, flag rate, first-pass rate, spend). Offline: Today kept in localStorage and served network-first by the service worker; answers queue offline and sync on reconnect. Docker Compose (api + nginx web), `.env.example`, CI job that builds and smoke-tests the images. e2e tests now reset the server per test.
  - Demo note: `cp config.example.yaml config.yaml`, put keys in `.env`, `docker compose up -d`, open http://<host>:8080 on the phone. Try airplane mode during reviews: answers sync when you reconnect.
- 2026-11-28 — M4 Diagrams + incidents. Diagram spec (≤ 12 nodes, validated edges, 1–2 quiz nodes with distractors) in the generate call (prompt v2), verified with the other items, turned into `diagram_q` cards. Incident scenario schema with structural validation (depth ≤ 4, no loops, all steps reachable, one best choice per step), per-chapter generation after chunks with verify and one fix, cached by chapter text. Incidents unlock when a chapter's lessons are all opened, or can be played early; server-side scoring Good / Hard / Again. Estimates include incident calls. Web: SVG diagram view with tap-to-explain, hidden-box diagram cards, incident player with try-again and give-up, incidents placed after their chapter in the roadmap.
  - Demo note: generate a chapter, open its first lesson (diagram under the text, tap a box), then from the roadmap play "Incident: …" and take a wrong turn first.
- 2026-11-28 — M3 Learning loop. FSRS (`fsrs` 6, default parameters, no fuzzing) behind `core/scheduler.py`. Cards created when a lesson is opened. `GET /api/session/today` (due first, capped, oldest first; then the next unopened lesson in book order; local `day_start`; `extra` for one more), `POST /api/reviews` (server-graded MCQs, wrong = Again, `client_id` dedupe, backdating up to 7 days), lesson, open, source and roadmap endpoints. Web: Today (reviews → lesson → its questions → done), Lesson screen for out-of-order lessons, card views for MCQ / flashcard / open question with rating buttons and a Source sheet that highlights the quote, Roadmap on the Book screen, Settings (provider health, spending, access token). Built-in Markdown renderer.
  - Demo note: generate one chapter, open Today → Start. Answer one MCQ wrong (it comes back at the end) and one right with Easy; Settings shows the spend.
- 2026-11-28 — M2 LLM layer + generation. `LLMProvider` protocol; adapters `openai_compat`, `anthropic` (forced tool for JSON), `gemini`, optional `litellm`, and a deterministic `fake`. Shared structured-output strategy (native schema → schema in prompt → repair → one retry with the validation error → fail the item). Router: role → provider/model, per-provider semaphores, exponential backoff honouring Retry-After, fallback chain via `default_model`, prompt overrides, cost per call. Versioned prompts (`generate`, `verify`, `fix`). Pipeline: cache by hash(text + prompt version + model), generate, local quote check, verify, one fix round, store per chunk in one transaction with exact source offsets. Estimate (tokens and $ per role, warnings), spend cap, `llm_calls` log, `/api/costs`. asyncio job runner on the `jobs` table, resumes after a crash without duplicates, stop endpoint. `uv run bookdrill providers health`. Contract suite (30 cases) across the three adapters on recorded responses; opt-in live smoke test. Web: estimate → start → progress → result on the Book screen.
  - Demo note: with no keys, set every role to a `fake` provider in config.yaml to click through. With keys: `uv run bookdrill providers health`, then Book → Estimate cost → Start generating on one chapter.
- 2026-11-28 — M1 Ingest. EPUB parser (ebooklib + BeautifulSoup; book TOC with anchor offsets, h1/h2 fallback) and PDF parser (PyMuPDF outline, or font-size/bold heading detection; drops running headers and page numbers; re-flows paragraphs and joins hyphenated words). Sections stored as non-overlapping spans with levels, parents, refs; front matter/index/references off by default. Chunker (1,500–4,000 tokens, sub-heading then paragraph then sentence splits, 10% overlap snapped to sentence starts, offsets kept). `POST/GET/DELETE /api/books`, `GET/PATCH /api/sections/{id}` (rename, on/off, merge with next, split) with re-chunking. `uv run bookdrill ingest <file>`. Web: bottom nav, Library (upload), Book screen with TOC editor and section sheet. Fixture books are built from self-written text in `tests/fixtures/books.py`.
  - Demo note: `uv run bookdrill ingest ~/Books/ddia.epub` prints the TOC; then upload it in Library and compare with the book's contents page.
- 2026-11-28 — M0 Bootstrap. uv project (Python 3.12, exact pins), ruff, mypy (strict on llm/core), pytest. FastAPI app factory under `/api` with `/api/healthz`, optional shared token. Pydantic config schema with every tunable, `config.example.yaml` (DeepSeek / Claude / OpenAI, Ollama for offline). SQLModel tables for all of doc 05, first Alembic migration, auto-migrate at startup, test that models and migrations match. `web/`: React 19 + Vite + Tailwind 4 + vite-plugin-pwa (manifest, icons, service worker), strict TS, ESLint + Prettier, Vitest, Playwright Pixel 7. `make dev | test | lint | typecheck | e2e | build`. GitHub Actions CI. PR template.
  - Demo note: `uv sync && pnpm --dir web install && make dev`, open the "Network" URL Vite prints on your phone (same Wi-Fi or Tailscale): it shows "API ok".
- 2026-11-28 — Owner answered Q1–Q5: local first; OpenAI, Anthropic and DeepSeek keys; book-order roadmap with any lesson opened directly; v2 template order; simulated cost units.
- 2026-11-28 — Docs split from the "BookDrill v1 — PRD & Technical Design" doc; agent rules added.
