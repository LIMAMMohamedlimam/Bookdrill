# 02 — Architecture

v1 is one FastAPI process plus a React PWA, with every LLM call going through a router that maps roles to providers.

## Components and data flow
```
Phone / laptop browser
  └─ React PWA (web/) ── REST/JSON ──► FastAPI (bookdrill/api)
                                          ├─ core/parse      EPUB, PDF → Book → Chapter → Section
                                          ├─ core/pipeline   chunk → estimate → generate → verify → store
                                          ├─ core/scheduler  FSRS, daily session
                                          ├─ jobs worker     asyncio task reading the jobs table
                                          ├─ db (SQLite)     data/bookdrill.sqlite + data/books/
                                          └─ llm/router ──► adapters/ ──► OpenAI-compatible | Anthropic | Gemini | (LiteLLM)
```
The pipeline, scheduler and API never import a vendor SDK: they ask the router for a role, and the router picks the adapter and model from config. Swapping OpenAI for Claude or a local Ollama model is a one-line config change.

## Stack
| Layer | Choice | Why |
|---|---|---|
| Backend | Python 3.12, FastAPI, SQLModel, SQLite | One process, one file, easy backup |
| Parsing | PyMuPDF, ebooklib, BeautifulSoup | Mature, fast, handles TOC/outline |
| LLM | Own adapter layer + httpx; optional LiteLLM | No lock-in, small surface |
| Validation | Pydantic v2 | Same schemas drive prompts and parsing |
| Scheduling | fsrs | Better than SM-2, maintained |
| Frontend | React, Vite, Tailwind, vite-plugin-pwa | Fast to build, installable |
| Packaging | Docker Compose (api + web), uv for Python deps | Runs on laptop or a small VPS |
| Tests | pytest, recorded LLM fixtures | Deterministic CI without API keys |

Anything in this table counts as decided; a runtime dependency outside it needs an ADR.

## Repo layout
```
bookdrill/
  api/            # FastAPI routes
  core/           # parsing, chunking, pipeline, scheduler, schemas
  llm/            # base.py, router.py, adapters/
  db/             # models, migrations
prompts/          # generate.md, verify.md, grade.md (versioned)
web/              # React PWA
tests/            # pytest, fixtures/llm/ (recorded responses), fixtures/books/ (public-domain samples)
data/             # git-ignored: SQLite file, uploaded books
config.yaml       # providers, roles, pricing, caps (no secrets)
docker-compose.yml
```

## Module boundaries
- `llm/adapters/*` is the only place that knows a vendor's wire format or SDK.
- `core/` imports `llm.router` and `llm.base` types only; it never imports an adapter.
- `api/` calls `core/` and `db/`; it holds no business logic beyond request validation.
- v2 adds a `sim/` package; it must be pure and seeded (see 11).
