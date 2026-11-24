---
title: "ADR-0040 — App consumes the personalized opt-in at c6ada86"
status: "Accepted"
date: "2026-11-24"
---

# ADR-0040 — App consumes the personalized opt-in at `c6ada86`

- **Status:** Accepted (2026-11-24)
- **Context:** ADR-0037/0039 (real calibration and explicit opt-in), ADR-0038 (app pin
  `c4eb449`), app ADRs 0188/0190.
- **Decision owner:** user; the app consumption and pin move were requested and committed on
  2026-11-24.

## Decision

The application consumes the library's opt-in selection API and moves its
`FSRS_EXAM_OPTIMIZER_REF` to
`c6ada8616b935ba73f5a723779e8dab36d280139` (library `master` at the time). The app changes are
commit `1ef0ee8`, merge `9162b87`:

- `personalized_model` is an explicit, default-off request flag for comparison and plans.
- The adapter calls `select_grade_model(...)`; the generic `ProfileGradeModel` remains the
  default.
- Comparison and plan responses carry the selection disclosure.
- Migration `0053_exam_plan_grade_model_provenance` persists model id/version, source,
  artifact hash, label, and the personalized flag on activated plans.
- The comparison UI has a default-off checkbox and shows generic, personalized, or
  experimental-small-sample notices.
- Greedy plans warn that a personalized selection has no effect; Monte Carlo uses it.

## Consequences

- Saved plans are auditable from columns; no model artifact is stored or reloaded, and fitting
  stays in memory per request.
- The app still reads `review_logs` directly; it does not yet load the exported
  `exam_calibration_observations/1` artifact. The loader remains available for the next step.
- The library default and sufficiency guardrail are unchanged.
- ADR-0038's `c4eb449` ref is historical; the current app pin is `c6ada86`, and app `master`
  is `9162b87`.

## Verification

- App backend: 1321 passed, 7 skipped.
- Workbench Vitest: 1203 passed; client/workbench typechecks pass.
- App `ruff` and `mypy` pass.
- The GitHub variable `FSRS_EXAM_OPTIMIZER_REF` is `c6ada86`.
