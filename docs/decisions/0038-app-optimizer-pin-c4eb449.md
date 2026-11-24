---
title: "ADR-0038 — App optimizer pin moved to c4eb449"
status: "Accepted"
date: "2026-11-23"
---

# ADR-0038 — App optimizer pin moved to `c4eb449`

- **Status:** Accepted (2026-11-23)
- **Context:** ADR-0035 (app pin `7673faf`, optimizer pin `7373c40`), SLICE-07B, ANKI-03,
  REAL-SENSITIVITY-01.
- **Decision owner:** user; the re-pin was explicitly approved on 2026-11-23.

## Decision

Move the application's `FSRS_EXAM_OPTIMIZER_REF` from
`7373c404de43b84b60484a94e685bc254c3586be` to
`c4eb4493312e3f47eded6f503da80711d5c9be62`, the library `master` merge containing:

- SLICE-07B real per-user calibration (`source="real"`, `personalized_calibration`);
- ANKI-03 exploratory duration model (no time admission);
- REAL-SENSITIVITY-01 labelled fallback-vs-fitted comparison;
- grade-model identity in `PolicyComparison.run_id`.

The app's governance table now records the new SHA, and the GitHub repository variable
`FSRS_EXAM_OPTIMIZER_REF` was set to it.

## Verification

- App compatibility tests against the new library: 37 passed
  (`tests/unit/exam_optimizer`, `tests/integration/exam_optimizer`, and
  `tests/integration/exam_planning/test_exam_planning_controls.py`).
- The app's editable path dependency already resolved to the library working tree, so the
  targeted tests exercised the new code before the variable moved.
- App commit `6466cd1` records the pin in `docs/SDLC-GOVERNANCE.md` and was pushed to
  `origin/master`.

## Consequences and limits

- The app CI now checks out the new library. The app still passes no `grade_model` to
  `compare_policies`, so **its advisory plans continue to use `ProfileGradeModel` (the generic
  preset), not the real fitted model**. Re-pinning enables the capability; it does not wire it
  into the default path.
- Using the fitted model in the app requires a separate app-side change to persist/load the
  model, pass it into the optimizer, handle staleness, and label plans accordingly. That
  behavior is not authorized by this pin and remains future work.
- The library run IDs for policy comparisons change on the new pin because the grade model is
  now part of the provenance. Stored IDs from the old pin are historical.
- `7673faf` remains the app source pin recorded by ADR-0035; this ADR supersedes only the
  optimizer-ref clause. Do not silently re-pin either side again.

## Correction (2026-11-24)

The app later consumed the opt-in API and moved the optimizer ref to `c6ada86`; see
[ADR-0040](0040-app-consumption-pin-c6ada86.md). This record's `c4eb449` pin is historical.
