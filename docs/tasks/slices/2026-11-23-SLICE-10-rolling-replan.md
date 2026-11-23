---
title: "SLICE-10 — Rolling replanning with a progress ledger"
summary: "Future-only, stale-safe, idempotent reconciliation of consumed capacity with policy-aware remaining-horizon results."
status: "Complete"
date: "2026-11-23"
---

# SLICE-10 — Rolling replanning with a progress ledger

- **Date:** 2026-11-23
- **Objective:** Replan only the remaining horizon from a refreshed snapshot and the
  application's actual progress, without replaying history or double-charging attempts.
- **Requirement IDs / ADRs:** REQ-API-005, ADR-0008, ADR-0029, ADR-0030.
- **Workstream / owned paths:** `contracts/orchestration.py`, `orchestration/replanning.py`,
  `api.py`, package exports, tests, docs.
- **Out of scope:** time-budget admission (ADR-0015), new-card allocation (ADR-0016), real-data
  calibration, and the application adapter.

## Implementation

- `ProgressLedger` (public DTO):
  - `current_snapshot_fingerprint`, `completed_review_ids`, `attempts_used_by_study_day`,
    `seconds_used_by_study_day`, `committed_new_cards_by_day`, `last_real_review_at`,
    `existing_plan_id`;
  - canonicalizes and de-duplicates review IDs, rejects negative/NaN capacity, non-date keys, and
    naive timestamps;
  - exposes a stable `fingerprint()` and JSON `to_dict()`.
- `reconcile_scenario`:
  - raises `StaleSnapshot` when the ledger fingerprint does not match the supplied snapshot;
  - rejects usage on non-effective study days, reviews at/after the exam, and time budgets;
  - advances `plan_start_at` to the later of the scenario start and `last_real_review_at`;
  - removes elapsed days and subtracts consumed attempts from remaining daily and total caps,
    clamping at zero;
  - emits warnings for ignored seconds, committed new cards, completed IDs, and plan replacement.
- `rolling_replan`:
  - builds the same policy evaluator registry as `compare_policies`;
  - evaluates the requested policies on the reconciled scenario;
  - returns a `PolicyComparison` with `replan-<hash>` run IDs and a shared-conditions
    fingerprint that includes the ledger fingerprint (ADR-0030);
  - never mutates the snapshot or ledger.
- The simulator continues to count every attempted submission, including learning/relearning.

## Tests

- Unit: ledger canonicalization, fingerprint stability, JSON, and seven rejected invalid shapes.
- Contract: `ProgressLedger` and `rolling_replan` exported.
- Integration: start/cap reconciliation, explicit daily-cap maps, stale rejection, blackout
  usage, review-after-exam, committed/seconds warnings, time-budget refusal, idempotence,
  future-only day bounds, ledger-dependent run IDs, and snapshot immutability.
- Property: for randomized consumed attempts, every remaining cap equals
  `max(0, original − used)` and never exceeds the original cap.

## Commands executed and actual results

```powershell
uv run ruff check .
# All checks passed!

uv run mypy src
# Success: no issues found in 48 source files

uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
# 464 passed

uv run pytest tests/performance -m slow
# 5 passed

uv run pytest tests/performance/test_four_policy_benchmark.py -m gate1b
# 2 passed
```

Per layer: unit 158, contract 34, parity 223, architecture 3, integration 28, property 6,
statistical 12; performance 5; GATE-1B 2.

## Known limitations

- `last_real_review_at` is the only explicit replan instant. A caller replaying at a later wall
  clock time should set it to that instant so no action is placed in the past.
- The ledger is authoritative for consumed capacity, but memory must already be updated in the
  refreshed snapshot; the library does not replay review logs into card state.
- Review-ID duplication is detected within one ledger. Across calls, consumed caps are the
  authoritative guard; no persisted prior-ledger store exists in v0.
- Seconds are recorded but do not constrain plans; time budgets fail closed until ADR-0015.
- Committed new cards are recorded with an unsupported warning; no allocation or first-learning
  model exists.
- The returned `PolicyComparison` has no top-level daily plan; the caller selects a policy and
  reads that policy's `daily_schedule`.
- Results remain synthetic/uncalibrated; no policy-superiority claim follows from this slice.

## Status

**Complete.** Next: APP-PIN-01 application re-verification before any adapter work; SLICE-11 is
optional and requires an explicit live-mode decision.
