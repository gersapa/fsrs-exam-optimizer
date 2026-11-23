---
title: "SLICE-10D — Explicit replan instant"
summary: "Make rolling replanning future-only even when the caller replans later than the last real review."
status: "Complete"
date: "2026-11-23"
---

# SLICE-10D — Explicit replan instant

- **Date:** 2026-11-23
- **Objective:** Close the future-only gap where a replan performed after a gap with no new
  review still used the old plan start.
- **Requirement IDs / ADRs:** REQ-API-005, ADR-0008, ADR-0030.
- **Scope:** `rolling_replan`/`reconcile_scenario`, integration tests, docs.
- **Out of scope:** app adapter changes, session scheduling, or changing cap reconciliation.

## Finding

`rolling_replan` advanced `plan_start_at` only to `progress.last_real_review_at`. If the app
replanned at a later wall-clock instant without a new review, actions could still be placed at
the old plan start (in the past). The app's rolling adapter currently passes `now` only to the
snapshot, not to the scenario.

## Implementation

- Added keyword-only `replan_at: datetime | None` to `rolling_replan` and
  `reconcile_scenario`.
- The effective start is the latest of: scenario start, last real review, and `replan_at`.
- `replan_at` must be timezone-aware and strictly before the exam; invalid values raise
  `InvalidScenario`.
- The reconciliation warning now names the latest real review or replan instant.
- The app should pass `replan_at=now` from its rolling adapter; the library cannot infer the
  caller's present time from a persisted ledger.

## Tests

- Integration: explicit replan instant advances the start and drops elapsed days; naive and
  post-exam instants are rejected; a regular-policy replan has no attempts before the instant.
- Full non-performance suite: **483 passed**.
- `ruff` and `mypy` clean (48 source files).

## Limitations

- `replan_at` is a caller-supplied wall-clock value, not a trusted server timestamp; the app must
  supply its clock.
- The app adapter in `fsrs_cards` still needs the corresponding one-line call-site update.
- No change to the underlying policy evaluation or budget math.

## Status

**Complete.**
