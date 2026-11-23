---
title: "ADR-0030 — Rolling replanning returns the policy-aware comparison"
status: "Accepted"
date: "2026-11-23"
---

# ADR-0030 — Rolling replanning returns the policy-aware comparison

- **Status:** Accepted (implementation decision under ADR-0029, 2026-11-23)
- **Date:** 2026-11-23
- **Relates to:** ADR-0008 (future-only rolling replanning), ADR-0029 (four-policy
  evaluation), REQ-API-005.

## Context

ADR-0008 requires rolling replanning after real reviews: the immutable history is never
recomputed, the refreshed snapshot supplies memory state, and the application's progress ledger
supplies consumed capacity. The illustrative contract in `02_CONTRACTS.md` and
`PROJECT_BRIEF.md` named `ScheduleResult` as the return type, written before FE DE ERRATAS 001
made the four policies and five comparisons first-class.

A `ScheduleResult` can carry only one selected plan. After a real review, the application needs
the same decision evidence as the initial plan: the remaining-horizon recall of
`NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, and `FULLY_OPTIMIZED`, the five
differences including the primary `E_D − E_B`, and per-policy daily schedules. Returning only a
single plan would hide the comparison and invite the caller to assume which policy produced it.

## Decision

`rolling_replan` returns `PolicyComparison`:

```python
rolling_replan(
    snapshot,
    scenario,
    progress,
    *,
    policies=ALL_POLICIES,
    options=None,
    replan_at=None,
    memory_model=None,
    calendar=None,
    grade_model=None,
) -> PolicyComparison
```

- The ledger is authoritative only for consumed capacity and completed log IDs. Memory always
  comes from the freshly supplied snapshot; completed reviews are never replayed.
- The function validates `progress.current_snapshot_fingerprint == snapshot.fingerprint()` and
  raises `StaleSnapshot` on mismatch.
- It advances `plan_start_at` to the latest of the scenario start, `last_real_review_at`, and
  the optional caller-supplied `replan_at`, removes elapsed study days, subtracts
  `attempts_used_by_study_day` from each remaining daily cap and from the total cap, and clamps
  at zero. Time budgets remain unsupported.
- It evaluates the requested policies on that remaining horizon, so the application can read
  each policy's `daily_schedule` and select one. `FULLY_OPTIMIZED` remains the default advisory
  policy when the caller requests all four.
- The returned `run_id` is `replan-<hash>` and its `shared_conditions_fingerprint` includes the
  ledger fingerprint, so different ledgers cannot share provenance.
- Duplicate completed log IDs, usage on a non-effective study day, a review at/after the exam,
  and time caps are rejected with typed errors, never ignored.

This supersedes the illustrative `-> ScheduleResult` signature in ADR-adjacent contract prose.
ADR-0008's behavior is unchanged.

## Alternatives

1. **Return `ScheduleResult` only.** Rejected: it hides four-policy evidence and contradicts
   ADR-0029's decision metric at the replanning boundary.
2. **Return a new `RollingReplanResult` wrapper containing both.** Deferred: it adds a second
   public result shape and duplicates fields in `PolicyComparison`. It can be added additively
   later if the application needs ledger diagnostics in the returned DTO.
3. **Return `ScheduleResult` and expose a separate policy comparison call.** Rejected for v0:
   two calls could observe different snapshots or seeds, weakening the paired comparison.

## Consequences

- `ProgressLedger` is now a public DTO with `completed_review_ids`,
  `attempts_used_by_study_day`, `seconds_used_by_study_day`, `committed_new_cards_by_day`,
  `last_real_review_at`, `current_snapshot_fingerprint`, and `existing_plan_id`.
- Application integration maps the chosen policy's `daily_schedule` into its plan view; it does
  not expect a top-level `daily_plan`.
- The result remains JSON-serializable and carries reconciliation warnings.
- The contract tests cover stale rejection, idempotence, future-only caps, and ledger-stamped
  provenance.

## Files and tests impacted

- `src/fsrs_exam_optimizer/contracts/orchestration.py` (`ProgressLedger`)
- `src/fsrs_exam_optimizer/orchestration/replanning.py`
- `src/fsrs_exam_optimizer/api.py` (`rolling_replan`)
- `tests/unit/test_progress_ledger.py`
- `tests/integration/test_replanning.py`
- `tests/property/test_replanning_invariants.py`
- `tests/contract/test_orchestration_contract.py`
- `docs/architecture/02_CONTRACTS.md`, `docs/product/PROJECT_BRIEF.md`,
  `docs/architecture/00_INVARIANTS.md`
