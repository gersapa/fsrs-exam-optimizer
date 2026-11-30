---
title: "REV-01..08 — Revision planner engine"
summary: "Port the validated adaptive-greedy revision planner into the library with typed contracts, schemas, and a handoff."
status: "Complete"
date: "2026-11-29"
---

# REV-01..08 — Revision planner engine

- **Version:** 0.3.0.
- **Source:** `D:\_Projects\Open AI revision - fsrs exam optimizer` (read-only workspace;
  newest bundle `revision_simulator_soo`, 3,320 lines).
- **ADRs:** 0044 (engine and composite entry), 0045 (synthetic inputs), 0046 (page handoff).

## What landed

| Area | Files |
|---|---|
| Contracts | `contracts/revision.py` — inputs, plan/forecast/search/card DTOs, provenance |
| Synthetic inputs | `revision/synthetic.py`, `adapters/fsrs.py:default_fsrs6_preset` |
| Engine | `revision/scheduler.py`, `revision/planner.py` |
| Search | `revision/search.py` — four-strategy comparison and five backward goals |
| Traces | `revision/cards.py` |
| Parallelism | `revision/scoring.py` — serial by default |
| Composite | `revision/simulation.py`, `api.py:run_revision_simulation`, `api.py:plan_revision` |
| Schemas | `docs/contracts/schemas/revision_simulation_{request,result}.schema.json` and examples |

## Defects fixed during the port

- `src/` no longer imports a shipped test module: `GoodGrades` became
  `tests/support.FixedGradeModel`, and the base fixture lives in
  `tests/unit/test_revision_planner_parity.py`.
- `fsrs_core` default parameters are reached only through `adapters.fsrs`.
- Multiprocessing is opt-in (`workers > 1`) instead of unconditional.
- Results are typed DTOs with provenance, not a loose dict.

## Evidence

- `uv run ruff check .` — clean.
- `uv run mypy src` — clean (strict).
- Fast gate (`tests/unit tests/contract tests/parity tests/architecture tests/integration
  tests/property tests/statistical`) — all pass, including 7 new integration tests, 6 synthetic
  tests, 18 contract tests, and 2 parity tests.
- **Parity anchor:** `tests/unit/test_revision_planner_parity.py` reproduces the prototype's
  24-card fixture exactly — 7 existing Tier A cards, target 5.95, expected recalls 6.0435, one
  untouched card — and the new-learning accounting test.
- Determinism: two identical runs produce byte-identical `to_dict()` payloads.

## Multicore correction

The first port entered the process pool but dispatched every card, including the 73% of
lookups the serial path resolves from the score cache. Four workers therefore ran at 0.84x
serial. `AdaptiveScheduler.score` became an introspectable `ScoreCache` and
`ParallelScoring.score` now sends only misses and writes results back. Measured: 6,000 cards /
5 days 54.7 s -> 33.0 s (4 workers, 1.66x) and 20,000 / 4 days 175.6 s -> 89.9 s (1.95x), with
identical payloads at 1, 4, and 8 workers.

## No library-invented options

`RevisionOptions`, `RevisionTierSpec`, `SyntheticRevisionCollection`, `RevisionRequest` and
`RevisionSearchRequest` carry no defaults; the only remaining defaults are explicit `None`
sentinels and inert opt-in switches. Tier C protection is derived from its target. Engine
constants (continuation bound, refinement fractions, finalists, pool threshold) stay internal
and are recorded in ADR-0044. Model injection was added to `run_revision_simulation` so the
app can pass its calibrated grade model.

## Gaps carried forward

- No performance gate was added for the revision engine; the documented 40k/30-day fully
  optimized envelope (~311 s) is a measured point, not an asserted ceiling.
- `RevisionProgress.from_committed` (live replanning) was not ported; the replay path used by
  the catch-up search is implemented.
- The app page and the Exam Planner removal are a handoff
  (`docs/tasks/REVISION-SIMULATOR-HANDOFF.md`); no application file was edited.
