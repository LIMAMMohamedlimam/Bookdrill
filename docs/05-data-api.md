# 05 — Data model and API

One SQLite file holds everything (SQLModel, Alembic migrations); the uploaded book file sits next to it in `data/books/`.

## Tables
| Table | Key columns |
|---|---|
| `books` | id, title, author, format, file_path, file_hash, created_at |
| `sections` | id, book_id, parent_id, order, title, text, char_start, char_end, enabled |
| `chunks` | id, section_id, order, text, token_count, chunk_hash |
| `items` | id, chunk_id, type (lesson / mcq / flashcard / open / diagram / incident), payload JSON, source_quote, status (active / flagged / rejected), prompt_version, model |
| `cards` | id, item_id, FSRS state (stability, difficulty, due, reps, lapses, state), last_review |
| `reviews` | id, card_id, rating (1–4), answer, correct, duration_ms, reviewed_at |
| `jobs` | id, book_id, kind, status, progress, total, error, created_at |
| `llm_calls` | id, job_id, role, provider, model, input_tokens, output_tokens, cost_usd, latency_ms, cache_hit, created_at |

Every schema change is an Alembic migration; never edit a released migration.

## REST API (FastAPI, JSON)
| Method | Path | Purpose |
|---|---|---|
| POST | `/books` | Upload file, parse, return detected TOC |
| GET | `/books/{id}` | Book with sections and generation status |
| PATCH | `/sections/{id}` | Rename, enable/disable, merge or split |
| POST | `/books/{id}/estimate` | Token and cost estimate for selected sections |
| POST | `/books/{id}/generate` | Start a generation job |
| GET | `/jobs/{id}` | Job progress |
| GET | `/session/today` | Due reviews + next new lesson |
| POST | `/reviews` | Submit answer and rating, returns next due date |
| POST | `/items/{id}/flag` | Flag; optional `regenerate: true` |
| GET | `/stats` | Streak, due count, retention |
| GET | `/providers/health` | Ping each configured provider |

Request and response bodies are Pydantic models, validated on every request.

## Auth
None beyond binding to localhost or your Tailscale network; an optional single shared token in an env var if exposed.
