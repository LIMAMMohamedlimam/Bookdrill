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
