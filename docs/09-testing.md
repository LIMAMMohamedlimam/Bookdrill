# 09 — Testing

CI must be deterministic and run without API keys.

## Layers
| Layer | Tool | What |
|---|---|---|
| Unit | pytest | Parsers, chunker, cache keys, cost estimate, FSRS session building, schema validation (diagram ≤ 12 nodes, incident depth ≤ 4, one best path) |
| Adapter contract | pytest + recorded fixtures | One shared suite run against every adapter: `complete`, `structured` (native and schema-in-prompt), repair + retry, 429/5xx backoff, timeouts, token counts |
| Pipeline | pytest + recorded fixtures | A fixture chunk through generate → verify → store; `fix` regenerates once, `reject` drops; second run = zero calls; resume after a simulated crash |
| API | pytest + FastAPI test client | Every endpoint in 05, on a temp SQLite file |
| Web unit | Vitest | Session flow state, offline queue, diagram and incident components |
| E2E | Playwright, phone viewport | Seeded sample book: Today → lesson → quiz → rate → next due date shown |
| Live smoke (opt-in) | `LIVE_LLM=1 uv run pytest -m live` | One small structured call per configured provider |

## Recorded LLM fixtures
- Stored in `tests/fixtures/llm/<adapter>/<case>.json` as request hash → raw response.
- Record with `RECORD_LLM=1` against a real provider; commit only responses generated from fixture text.
- The first set was written by hand to each provider's documented response format (no keys in the build sandbox); re-record when keys are available.
- A test that finds no recording fails loudly; it never falls through to the network.

## Fixture books
Public-domain or self-written only (e.g. a short EPUB and a text-layer PDF built for tests). Never commit DDIA or any copyrighted book text.

## Human checks
- DDIA TOC accuracy (M1) and grounding pass rate (M2) on the real book, logged in `PROGRESS.md`.
- Each milestone with UI: one real Android phone in Chrome, logged in the device log.
