# 05 — Data model and API

One SQLite file holds everything (SQLModel, Alembic migrations); the uploaded book file sits next to it in `data/books/`.

## Tables
| Table | Key columns |
|---|---|
| `books` | id, title, author, format, file_path, file_hash, created_at |
| `sections` | id, book_id, parent_id, position, level, title, text, char_start, char_end, ref (page or href), enabled |
| `chunks` | id, section_id, position, text, char_start, char_end (in the section text), token_count, chunk_hash |
| `items` | id, section_id, chunk_id (null for chapter-level items), parent_id (e.g. MCQ → lesson), type (lesson / mcq / flashcard / open / diagram / diagram_q / incident / placement), payload JSON, source_quote, status (active / flagged / rejected / failed), verify_reason, prompt_version, model, cache_key, opened_at |
| `cards` | id, item_id, FSRS state (state, step, stability, difficulty, due), reps, lapses, last_review |
| `reviews` | id, card_id, rating (1–4), answer, correct, duration_ms, client_id (offline sync dedupe), reviewed_at |
| `jobs` | id, book_id, kind, status, progress, total, params JSON, spent_usd, error, created_at, finished_at |
| `llm_calls` | id, job_id, role, provider, model, input_tokens, output_tokens, cost_usd, latency_ms, cache_hit, prompt_hash, error, created_at |

The app runs `alembic upgrade head` at startup (`uv run bookdrill migrate` does it by hand).

Every schema change is an Alembic migration; never edit a released migration.

## REST API (FastAPI, JSON)
Every path below is under `/api` (e.g. `POST /api/books`), so one proxy rule serves the web app. `GET /api/healthz` is always open.

| Method | Path | Purpose |
|---|---|---|
| POST | `/books` | Upload file, parse, return detected TOC |
| GET | `/books/{id}` | Book with sections and generation status |
| PATCH | `/sections/{id}` | Rename, enable/disable, merge or split |
| POST | `/books/{id}/estimate` | Token and cost estimate for selected sections |
| POST | `/books/{id}/generate` | Start a generation job |
| GET | `/jobs/{id}` | Job progress |
| GET | `/session/today` | Due reviews + next new lesson (`day_start`, `extra`) |
| GET | `/lessons/{id}` | Lesson text and its questions |
| POST | `/lessons/{id}/open` | Mark opened, create its cards, return them as a queue |
| GET | `/items/{id}/source` | Section text with the item's source span |
| GET | `/books/{id}/roadmap` | Lessons in book order with status (new / seen / skipped) and due counts; incidents per chapter (locked / ready / played) |
| GET | `/items/{id}` | One active item with its card |
| POST | `/incidents/{id}/play` | Make an incident a card now and return it |
| POST | `/reviews` | Submit answer and rating, returns next due date |
| POST | `/items/{id}/flag` | Flag (hidden at once); optional `reason`, `regenerate: true` starts a background job |
| POST | `/items/{id}/grade` | Grade an explain-why answer with the `grade` role; returns verdict, feedback, suggested rating |
| GET | `/books/{id}/placement` | Chapters with unopened lessons to test out of |
| GET / POST | `/chapters/{id}/placement` | The quiz (existing MCQs, no LLM call) / submit answers; aced lessons are marked skipped |
| POST | `/lessons/{id}/unskip` | Bring a skipped lesson back into the daily order |
| GET | `/stats` | Streak, due count, retention, flag rate, first-pass verify rate, spend (`tz_offset_min`) |
| GET | `/providers/health` | Ping each configured provider |
| POST | `/jobs/{id}/stop` | Stop a job after the chunks in flight |
| GET | `/costs` | Spend total, last 30 days, by role and model, cache hits |
| DELETE | `/books/{id}` | Delete a book, its file and everything generated |
| GET | `/sections/{id}` | Section with its text (TOC editor, source passages) |

Request and response bodies are Pydantic models, validated on every request.

## Auth
None beyond binding to localhost or your Tailscale network; an optional single shared token in an env var if exposed.
