# 11 — v2: Design challenges

Not in v1 scope. Don't start before every v1 milestone is Done.

v2 adds playable design challenges: you pick a design from a few options, replay a traffic scenario against it, and read live graphs against stated goals, then change one thing and replay. The format follows Devmaxx's Advent of System Design, but every challenge is built from the book you uploaded (see Originality rules in 01).

## How a challenge plays
1. **Brief.** A short scenario tied to a chapter, e.g. "Leader fails during the lunch rush" for DDIA chapter 5 (replication).
2. **Choose.** 2–4 decision panels, each with 2–4 options and their trade-offs shown, e.g. sync vs async replication, number of followers, failover policy, read-from-follower on or off. A cost readout updates as you choose.
3. **Replay.** A 10-minute simulated timeline with traffic and scripted events (spike, node down, network partition) plays out in a few seconds.
4. **Read the graphs.** 2–4 time-series charts (e.g. replication lag, stale reads %, write latency) with the goal line drawn, events marked, and the out-of-goal region shaded.
5. **Check goals.** A scorecard lists each goal ("no read older than 1 s", "99.9% of writes succeed", "costs under 100 units") with the value you got, pass or fail.
6. **Change one thing and replay.** The previous run stays as a faint overlay, so you see exactly what your change did.
7. **Debrief.** An explanation of the best design and why, with links to the book passages. The challenge becomes a card in FSRS.

## The key technical decision: the LLM writes the scenario, code runs the numbers
The graphs must be deterministic and correct, so no LLM computes metrics.
- **Model templates (hand-built, in code).** A small library of discrete-time simulators, one per concept family: replication and failover, partitioning and hot keys, caching (hit rate, stampede), rate limiting (fixed window, sliding log, token bucket, leaky bucket), queues and backpressure, transactions and isolation anomalies. Each exposes typed knobs, an event API and metric outputs. Start with 5 templates that map to DDIA's core chapters, built in this order:
  1. Replication and failover (DDIA ch. 5): sync vs async, follower count, failover policy, read-from-follower.
  2. Partitioning and hot keys (ch. 6): key-range vs hash, partition count, rebalancing.
  3. Transactions and isolation anomalies (ch. 7): read committed, snapshot, serializable; lost updates and write skew.
  4. Queues and backpressure (ch. 11): broker vs log, consumer count, buffer size, drop vs block.
  5. Caching, hit rate and stampede (derived data, ch. 11–12): TTL, size, request coalescing.

  Rate limiting is deferred: DDIA barely covers it.
- **Scenario spec (LLM-generated, validated).** For a chapter, the LLM picks a template and writes a JSON spec: brief, decision panels with options mapped to template knobs, traffic profile, timed events, goals with thresholds, cost per option, and debrief text. Pydantic validates it; the simulator dry-runs every option combination.
- **Verification.** A spec is kept only if (a) it is grounded in the chapter (`verify` role), (b) at least one combination passes all goals, (c) no single option passes everything trivially, and (d) different choices produce visibly different graphs.
- **Determinism.** Seeded randomness, so a replay with the same choices always gives the same graphs; results are cached per combination.

## Cost is simulated
Costs are abstract units computed by the simulator from the resources a choice uses (nodes, replicas, partitions, cache size, consumers), never real cloud prices. Each template defines its unit costs in code; the LLM only picks goal thresholds in those units. The cost readout and the scorecard show units.

## Additions to v1
| Area | Change |
|---|---|
| Backend | `sim/` package: template base class, 5–6 templates, runner, combination cache |
| Data | `challenges` (spec JSON, template, chapter), `runs` (choices, metrics, goals passed) |
| API | `GET /challenges/{id}`, `POST /challenges/{id}/run` returns time series + scorecard |
| Frontend | Challenge screen: option panels, cost readout, Recharts with goal lines and event markers, run overlay, scorecard |
| Session | A "challenge of the day" slot, optionally an advent-style track (one per day across a book) |

Later (v3 candidates): a free-form "Build" mode where you wire components on a canvas instead of picking options, and authoring your own templates.

## v2 open questions
- None yet. Template order and simulated cost were decided on 2026-11-28 (OPEN-QUESTIONS Q4, Q5).
