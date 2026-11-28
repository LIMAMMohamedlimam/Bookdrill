# Open questions

## For the human (from the PRD)
A filled-in answer overrides the default; the agent then updates the matching doc.

| # | Question | Our default | Answer (date) |
|---|---|---|---|
| Q1 | Run on your laptop only, or on a small VPS so the phone works away from home? | Laptop, reached from the phone over Tailscale | Local (laptop) first; a VPS may come later (2026-11-28) |
| Q2 | Which providers do you already have keys for, and do you want a fully local default? | `config.example.yaml` uses a local Ollama model for every role, so it runs with no keys | Keys for OpenAI, Anthropic and DeepSeek. Example config: `generate` → DeepSeek, `verify` → Anthropic, `grade` → OpenAI; Ollama stays defined for offline use and the 3-provider test (2026-11-28) |
| Q3 | Should lessons follow strict book order, or let you pick chapters freely? | Book order (the PRD's session logic); placement quiz lets you skip | Book order for the roadmap and the daily new lesson; any lesson can also be opened directly from the Book screen (2026-11-28) |
| Q4 | (v2) Which 5–6 DDIA concepts should get templates first? | — | Agent's recommendation accepted: see the template order in 11 (2026-11-28) |
| Q5 | (v2) Should cost be realistic cloud prices or abstract units? | — | Simulated cost in abstract units, not real cloud prices (2026-11-28) |

## Decisions made by agents
Append one row per decision; humans review these at each milestone.

| Date | Question | Decision | Milestone / PR |
|---|---|---|---|
| 2026-11-28 | The PRD's weeks start with ingestion; where do tooling and CI go? | Added M0 Bootstrap before PRD week 1; M1–M5 map to weeks 1–5. | docs |
| 2026-11-28 | Lint, type-check and frontend package manager are not named in the PRD | ruff + mypy for Python, ESLint + Prettier for web, pnpm for `web/` (dev tools, not runtime deps). | docs |
| 2026-11-28 | Phone UI budgets beyond "< 2 s session load" | 44 px tap targets, no horizontal scroll at 360 px, reduced-motion respected (06). | docs |
| 2026-11-28 | What happens when you open a lesson out of book order (Q3)? | Its questions get cards and enter FSRS like any other; the daily new lesson skips lessons already opened. | docs |
| 2026-11-28 | Which v2 templates first (Q4)? | Replication and failover, partitioning and hot keys, transactions and isolation, queues and backpressure, caching; rate limiting deferred (DDIA barely covers it). | docs |
| 2026-11-28 | Path prefix for the REST API | Every route lives under `/api`; Vite proxies `/api` in dev, nginx in Docker. Doc 05 updated. | M0 |
| 2026-11-28 | `order` is an SQL keyword | Columns are named `position`. Extra columns needed by later milestones (offsets, parent item, cache key, offline client id) are in the first migration. Doc 05 updated. | M0 |
| 2026-11-28 | Missing API key at startup | Not fatal: reported by provider health and refused at estimate/job time, so `make dev` runs with no keys. Doc 03 updated. | M0 |
| 2026-11-28 | TypeScript version | 6.0.3: typescript-eslint 8.72 does not support 7.x yet. | M0 |
| 2026-11-28 | How to keep pins at least two weeks old | `[tool.uv] exclude-newer` in pyproject and `minimumReleaseAge` in `web/pnpm-workspace.yaml`. | M0 |
| 2026-11-28 | Client routing | A 20-line hash router (`#/book/3`) instead of a router dependency; works from any static host. | M0 |
| 2026-11-28 | e2e backend | `tests/e2e_server.py` starts the API on a temp dir with the fake provider; Playwright starts it and Vite. | M0 |
| 2026-11-28 | Which sections count as front matter? | Cover, title page, copyright, dedication, contents, preface, foreword, acknowledgments, about the author, index, references, bibliography, glossary, notes, and everything nested under them; all can be turned back on. | M1 |
| 2026-11-28 | Same file uploaded twice | Matched by SHA-256: the existing book is returned (`created: false`), nothing is parsed again. | M1 |
| 2026-11-28 | How to split a section in the UI | Pick a paragraph boundary ("Split here") instead of a free character offset; the API still takes `split_at`. | M1 |
| 2026-11-28 | PDF headings without an outline | Up to 3 font sizes ≥ 1.15× the body size become levels 0–2; a whole-bold short line becomes the next level. Lines repeated on ≥ 30% of pages and bare page numbers are dropped. | M1 |
| 2026-11-28 | Fallback model | A fallback provider uses its `default_model`; providers without one are skipped as fallbacks. | M2 |
| 2026-11-28 | How Anthropic returns JSON | Forced tool call with the Pydantic schema as `input_schema` (works on every Claude model). | M2 |
| 2026-11-28 | What happens to items that fail verification | Stored with status `rejected` (hidden) so the first-pass rate can be measured; only `active` items are ever shown. | M2 |
| 2026-11-28 | Lesson fails verification | The whole chunk fails and nothing is stored; questions without their lesson would make no sense in a session. | M2 |
| 2026-11-28 | Example config model ids and prices | deepseek-chat, claude-sonnet-5-5, gpt-5-mini with approximate prices; the owner should check them against each provider's pricing page. | M2 |
| 2026-11-28 | Expected output tokens per chunk for estimates | generate 2,200, verify 900, fix on 15% of chunks (config `estimate`); chosen to match the PRD's full-book token budget. | M2 |
| 2026-11-28 | Markdown rendering | A ~100-line renderer that builds React elements instead of a Markdown dependency: no new runtime dep, and model output can never inject HTML. | M3 |
| 2026-11-28 | When do a lesson's questions become cards? | When the lesson is opened, all due immediately. Unopened lessons create no due cards. | M3 |
| 2026-11-28 | Which day counts as today? | The client's local midnight, sent as `day_start` (UTC midnight if absent). | M3 |
| 2026-11-28 | Re-showing missed cards in a session | Only cards answered Again come back, once, at the end. FSRS's 10-minute learning step after Good does not re-queue. | M3 |
| 2026-11-28 | Diagram layout library | A built-in layered SVG layout (~150 lines) instead of Mermaid or React Flow: no runtime dependency, small bundle, readable at phone width. | M4 |
| 2026-11-28 | Distractors for "what goes here?" | The model names 1–2 key nodes and 3 wrong labels for each in the diagram spec; verify checks them with the diagram. | M4 |
| 2026-11-28 | When an incident becomes a card | When every lesson of its chapter has been opened; the roadmap can play it earlier. | M4 |
| 2026-11-28 | Incident recovery | A wrong choice can lead to a recovery step, or end badly and offer Try again; both count as Hard if the player finishes on a best ending. | M4 |
| 2026-11-28 | Placement quiz content | Reuses the generated MCQs (one per unopened lesson, max 8): no extra LLM cost. Skipped lessons get no cards; opening one from the roadmap brings it back. | M5 |
| 2026-11-28 | Regenerating a flagged item | A background job (kind `regenerate`). A question gets one fix + verify from its chunk text and the replacement becomes a card at once if its lesson was opened. A flagged lesson regenerates its whole chunk (flagged items are not cache hits); a flagged incident its chapter. | M5 |
| 2026-11-28 | Explain-why grading flow | Separate `POST /items/{id}/grade` before the review, so you see the feedback and can override the suggested rating; offline or without a key you rate yourself. | M5 |
| 2026-11-28 | Offline scope | Due reviews work offline; new lessons need a connection. | M5 |
| 2026-11-28 | e2e isolation | The e2e server (tests only) exposes `POST /api/_test/reset`; every e2e test starts from an empty database. | M5 |
| 2026-11-28 | Docker images | `deploy/api.Dockerfile` (python:3.12-slim + uv, data in /data) and `deploy/web.Dockerfile` (Vite build served by nginx 1.27, which proxies /api). Ollama on the host is reached at `http://host.docker.internal:11434/v1`. | M5 |
