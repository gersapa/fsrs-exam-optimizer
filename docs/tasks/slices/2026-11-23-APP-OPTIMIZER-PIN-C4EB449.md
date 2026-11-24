---
title: "APP-OPTIMIZER-PIN-C4EB449 — move the app CI ref"
summary: "Move the app's optimizer checkout pin to c4eb449 after SLICE-07B, ANKI-03, and REAL-SENSITIVITY-01."
status: "Complete"
date: "2026-11-23"
---

# APP-OPTIMIZER-PIN-C4EB449 — move the app CI ref

- **Date:** 2026-11-23
- **Objective:** Move `FSRS_EXAM_OPTIMIZER_REF` to the library commit carrying SLICE-07B,
  ANKI-03, REAL-SENSITIVITY-01, and the grade-model run-ID fix.
- **Requirement IDs / ADRs:** ADR-0035 (superseded optimizer-ref clause), ADR-0037,
  ADR-0038.
- **Workstream / owned paths:** app CI repository variable and `docs/SDLC-GOVERNANCE.md`;
  this record and library indexes.

## Changes

| Item | Old | New |
|---|---|---|
| `FSRS_EXAM_OPTIMIZER_REF` | `7373c404de43b84b60484a94e685bc254c3586be` | `c4eb4493312e3f47eded6f503da80711d5c9be62` |
| App pin record | `7373c40` | `c4eb449` |

The app source pin `7673faf` (ADR-0035) is unchanged; this stage moves only the optimizer
checkout ref.

## Verification

```powershell
# in D:\_Projects\fsrs_cards\apps\api
uv run pytest tests/unit/exam_optimizer tests/integration/exam_optimizer \
  tests/integration/exam_planning/test_exam_planning_controls.py -o addopts="" -q
# 37 passed in 18.07s

gh variable list --repo gersapa/fsrs_cards
# FSRS_EXAM_OPTIMIZER_REF  c4eb4493312e3f47eded6f503da80711d5c9be62
```

The app docs change is commit `6466cd1` on `gersapa/fsrs_cards` `master` and was pushed.
The app worktree's unrelated in-progress edits were not staged or committed.

## Boundary

The app still calls `compare_policies` without a `grade_model`, so advisory plans continue to
use the generic `ProfileGradeModel` preset. The new pin makes real calibration and the
sensitivity tooling available, but wiring the fitted model into the app is a separate,
behavior-changing slice. No app plan or review path was changed here.

## Status

**Complete.** The app CI ref and its governance record point at `c4eb449`.
