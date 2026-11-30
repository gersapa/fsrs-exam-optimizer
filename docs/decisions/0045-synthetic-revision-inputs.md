---
title: "ADR-0045 — Synthetic revision inputs are a supported in-library source"
status: "Accepted"
date: "2026-11-29"
---

# ADR-0045 — Synthetic revision inputs are a supported in-library source

- **Status:** Accepted (2026-11-29)
- **Companions:** ADR-0044 (revision engine), ADR-0023 (integration targets), ADR-0016 (no new
  cards), ADR-0037 (real per-user calibration).

## Context

Every other public capability expects an application-built `MemorySnapshot` and an
`ExamScenario`. The Revision Simulator must run without the `fsrs_cards` database: the user
edits tier counts, stability and difficulty, the FSRS preset, and mock deck weights, and gets
a plan for a synthetic collection.

The prototype generated that collection from a seeded `random.Random`, sampling studied
stability as `uniform(0.55, 1.45) × tier stability`, difficulty within ±1, and a last review
uniformly inside the scheduling interval. Those draws are not incidental: they fix every
number the published experiments report.

## Decision

1. `SyntheticRevisionCollection` and `RevisionTierSpec` are public input contracts.
   `build_synthetic_snapshot(collection, scenario, seed=...)` is the only builder, and its
   sampling order, ranges, card IDs (`UUID(int=1000+n)`), and alternating mock deck IDs
   (`UUID(int=200+n%2)`) are contract.
2. The FSRS-6 default parameter vector comes from `adapters.fsrs.default_fsrs6_preset`.
   `fsrs_core` stays confined to `adapters/`; no other module imports engine defaults.
3. Synthetic inputs are marked on the snapshot (`source_fingerprint` hashes the collection)
   and never stand in for an application snapshot in any app-facing path. A result built from
   them carries the standard "synthetic inputs" warning.
4. Specifics that differ from the application contract, recorded so they are not mistaken for
   product behaviour:
   - new-card candidates are the synthetic `NEW` cards of the same collection, not a pool;
   - there is no real grade model fitted to the user unless one is injected;
   - tier A/B/C come from `user_priority` 1/2/3, which the application does not currently set.

## Alternatives considered

- **Require an application export for every simulation.** Rejected: it would make the page
  unusable before the app workstream lands, and the whole evidence base is synthetic.
- **Copy the prototype's `GoodGrades` fixture into `src/`.** Rejected: `src/` must never
  import test modules. The fixture moved to `tests/support.py`.

## Consequences

- The library can now produce a planning result with no external data, which is new for this
  package and must be labelled as such in docs and results.
- Applications that later want a real collection supply their own snapshot and reuse
  `plan_revision` / `run_revision_simulation` with the same request shape.

## Files and tests

- `src/fsrs_exam_optimizer/revision/synthetic.py`,
  `src/fsrs_exam_optimizer/adapters/fsrs.py` (`default_fsrs6_preset`).
- `tests/unit/test_revision_synthetic.py` fixes sizes, tiers, sampling bands, and
  determinism.
