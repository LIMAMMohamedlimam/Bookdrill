# ADR-0004 — FSRS for scheduling

- Status: Accepted
- Date: 2026-11-28

## Context
Missed questions should come back sooner and known ones later, with a maintained algorithm.

## Decision
Use the `fsrs` Python package with default parameters. Ratings Again / Hard / Good / Easy (1–4); a wrong MCQ answer is forced to Again. Per-user parameter optimisation waits for v2 (~500 reviews).

## Consequences
- Card state stored as stability, difficulty, due, reps, lapses, state.
- Incidents and diagram questions reuse the same card model.

## Alternatives considered
- SM-2: simpler, but less accurate and the PRD prefers FSRS.
