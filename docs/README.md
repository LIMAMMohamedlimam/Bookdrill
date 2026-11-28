# BookDrill — design and build docs

BookDrill turns a technical book you own (PDF or EPUB) into daily 5–10 minute lessons, quizzes and flashcards, scheduled by spaced repetition, using whichever LLM provider you configure. These docs are split from the "BookDrill v1 — PRD & Technical Design" doc (2026-11-28).

## Reading order
Humans: this file → 01 → 08.
Coding agents: `../AGENTS.md`, then 01 → 10 in order, then PROGRESS and OPEN-QUESTIONS. Read 11 only when working on v2.

| File | Answers |
|---|---|
| [01-product-brief.md](01-product-brief.md) | Problem, goals, non-goals, user stories, v1 scope, success metrics |
| [02-architecture.md](02-architecture.md) | Components, data flow, stack, repo layout, module boundaries |
| [03-llm-layer.md](03-llm-layer.md) | Provider interface, adapters, config and routing, structured output, reliability |
| [04-pipeline.md](04-pipeline.md) | Parse → TOC review → chunk → estimate → generate → verify → store; diagrams and incidents; job runner |
| [05-data-api.md](05-data-api.md) | SQLite tables, REST endpoints, auth |
| [06-learning-loop.md](06-learning-loop.md) | Daily session, FSRS, frontend screens, PWA and offline |
| [07-cost-privacy-risks.md](07-cost-privacy-risks.md) | Cost model, privacy and copyright, risks and mitigations |
| [08-milestones.md](08-milestones.md) | M0–M5 with acceptance criteria |
| [09-testing.md](09-testing.md) | Test layers, recorded LLM fixtures, adapter contract tests, phone checks |
| [10-conventions.md](10-conventions.md) | Code style, git, docs as code |
| [11-v2-design-challenges.md](11-v2-design-challenges.md) | v2: playable design challenges on deterministic simulators |
| [PROGRESS.md](PROGRESS.md) | Live status, pinned versions, device log |
| [OPEN-QUESTIONS.md](OPEN-QUESTIONS.md) | Questions for the human, decisions log |
| [adr/](adr/) | Architecture decision records |

## At a glance
- **Stack:** Python 3.12, FastAPI, SQLModel + SQLite, Pydantic v2, PyMuPDF / ebooklib / BeautifulSoup, httpx, fsrs; React + Vite + Tailwind + vite-plugin-pwa; uv; Docker Compose.
- **LLM:** own adapter layer (`openai_compat`, `anthropic`, `gemini`, optional `litellm`) behind one interface; roles `generate`, `verify`, `grade` routed by `config.yaml`.
- **Done when:** *Designing Data-Intensive Applications* (DDIA) is fully ingested and used daily for two weeks without editing code.

## Using these docs with a coding agent
1. Prompt: *"Read AGENTS.md and docs/. Implement milestone M0 only. Stop when its acceptance criteria pass and docs/PROGRESS.md is updated."*
2. Review, merge, then ask for the next milestone. One milestone per session keeps context small and reviews easy.
3. Answer the questions at the top of `OPEN-QUESTIONS.md` before M2; answers there override defaults in these docs.
