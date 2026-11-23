---
title: "POLICY-02 — Regular FSRS adapter and policy view"
summary: "Due-first, learning-first regular FSRS policy over an indexed simulator view, with multi-rollout aggregation."
status: "Complete"
date: "2026-11-22"
---

# POLICY-02 — Regular FSRS adapter and policy view

- **Date:** 2026-11-22
- **Objective:** Implement `REGULAR_FSRS` as a learning-first, due-first, backlog-draining
  policy over the shared simulator; make 25k selection tractable; document deviations from the
  application.
- **Requirement IDs / ADRs:** REQ-POL-002, REQ-SIM-001, REQ-CAL-001; ADR-0029, D1-A.
- **Workstream / owned paths:** `ports/policy.py`, `simulation/index.py`,
  `simulation/events.py`, `policies/regular_fsrs.py`, `evaluation/policy_runners.py`,
  `evaluation/policy_comparison.py`, tests, docs.
- **Out of scope:** per-preset limits, application session modes/randomization, pre-due or NEW
  selection, Policies C/D, Monte Carlo.

## D1-A contract and documented deviations

`REGULAR_FSRS` is the documented v0 reference, not a byte-exact application replica:

- learning/relearning obligations are submitted first by the simulator;
- the policy selects cards whose **due study day is today or earlier**;
- no pre-due reviews, no NEW cards, no randomization, no per-preset new/review limits;
- global scenario daily/total caps apply;
- order is learning/relearning first, then earliest due, then card id, matching
  `fsrs_core.application.queue_policy.DueFirstPolicy` for the comparable due queue;
- same-day due instants are treated as due at the study-day start.

The app's category/session order, randomization/exploration, per-preset limits, and
ahead/filtered modes are **not** reproduced; D1-B remains the documented future option.

## Implementation

- `PolicyCandidate` and `PolicyView` expose card state, due, last review, step, weight,
  user priority, and ordered due/all candidate tuples; `PolicyContext.eligible_card_ids` is a
  live set.
- `CandidateIndex` rebuilds once per study day, excludes NEW, pending obligations, and
  already-reviewed-today cards, and maintains the live eligibility set without rescanning all
  cards on every decision.
- `RegularFsrsPolicy` keeps a per-day queue; it consumes the due list once and skips cards the
  simulator has removed.
- `SimulationResult.actions_by_day` records attempted card ids.
- `total_attempt_capacity` centralizes the scenario capacity calculation.
- `SimulatedPolicyEvaluator` runs paired-by-index rollouts, aggregates recall/workload,
  computes SE/CI, carries provenance, and builds a representative daily schedule from the first
  rollout.
- The default registry now registers `NO_REVIEWS` and `REGULAR_FSRS`; the default four-policy
  call still fails closed naming `FSRS_PLUS_OPTIMIZED` and `FULLY_OPTIMIZED`.
- `card_after` now preserves `user_priority`.

## Tests

- Unit: due/learning ordering, no pre-due selection, queue reset across days, index filtering
  and removal, policy/registry shape.
- Parity: due order matches `DueFirstPolicy` for mixed learning/review cards.
- Integration: A vs B comparison with 3 rollouts; correct delta, schedule, rollout values,
  reproducibility, unchanged fingerprint, cap enforcement.
- Property: 15 random cap/blackout/seed cases with `RegularFsrsPolicy` preserve caps, calendar
  boundaries, attempt accounting, and same-seed replay.
- Performance: 25k-card index build and due listing under a generous bound.

## Commands executed and actual results

```powershell
uv run ruff check .
# All checks passed!

uv run mypy src
# Success: no issues found in 33 source files

uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property
# 381 passed in 1.06s

uv run pytest tests/performance -m slow
# 3 passed in 42.61s
```

Per layer: unit 118, contract 29, parity 223, architecture 3, integration 6, property 2,
performance 3.

## Known limitations

- B is the documented D1-A subset; it is not the application's full session scheduler.
- Per-preset limits and ahead/filtered/randomized modes are absent (D1-B pending).
- Same-day due times are collapsed to the study-day start.
- `attempts_used`/`attempts_by_day` are rounded means across rollouts; the daily schedule is a
  representative rollout, not an expected plan.
- Policies C/D remain unimplemented; no four-policy benchmark or cross-policy claim.

## Status

**Complete.** Next: POLICY-03 (`FSRS_PLUS_OPTIMIZED` residual-capacity composition).
