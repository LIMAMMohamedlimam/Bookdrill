# Open questions

## For the human (from the PRD)
A filled-in answer overrides the default; the agent then updates the matching doc.

| # | Question | Our default | Answer (date) |
|---|---|---|---|
| Q1 | Run on your laptop only, or on a small VPS so the phone works away from home? | Laptop, reached from the phone over Tailscale | |
| Q2 | Which providers do you already have keys for, and do you want a fully local default? | `config.example.yaml` uses a local Ollama model for every role, so it runs with no keys | |
| Q3 | Should lessons follow strict book order, or let you pick chapters freely? | Book order (the PRD's session logic); placement quiz lets you skip | |
| Q4 | (v2) Which 5–6 DDIA concepts should get templates first? | — | |
| Q5 | (v2) Should cost be realistic cloud prices or abstract units? | — | |

## Decisions made by agents
Append one row per decision; humans review these at each milestone.

| Date | Question | Decision | Milestone / PR |
|---|---|---|---|
| 2026-11-28 | The PRD's weeks start with ingestion; where do tooling and CI go? | Added M0 Bootstrap before PRD week 1; M1–M5 map to weeks 1–5. | docs |
| 2026-11-28 | Lint, type-check and frontend package manager are not named in the PRD | ruff + mypy for Python, ESLint + Prettier for web, pnpm for `web/` (dev tools, not runtime deps). | docs |
| 2026-11-28 | Phone UI budgets beyond "< 2 s session load" | 44 px tap targets, no horizontal scroll at 360 px, reduced-motion respected (06). | docs |
