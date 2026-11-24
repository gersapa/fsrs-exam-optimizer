---
title: "PERSONALIZATION-OPTIN-01 — fallback default and sufficiency guardrail"
summary: "Explicit personalization opt-in, fallback registration, and a conservative sufficiency assessment."
status: "Complete (library); app wiring pending"
date: "2026-11-23"
---

# PERSONALIZATION-OPTIN-01 — fallback default and sufficiency guardrail

- **Date:** 2026-11-23
- **Objective:** Make the generic grade model the explicit default, require an explicit opt-in
  for the real per-user model, and disclose when the sample is below a conservative
  sufficiency guardrail.
- **Requirement IDs / ADRs:** REQ-BEH-001, ADR-0037, ADR-0039.
- **Out of scope:** cross-user pooling, FSRS transition fitting, and any change to the
  primary policy comparison.

## What the generic preset is

`ProfileGradeModel` reproduces the `fsrs 6.6.2` `SimulatorConfig` defaults copied into
`fsrs-full` (`fsrs_core/domain/simulation.py`): first-rating probabilities
`(0.24, 0.094, 0.495, 0.171)`, review-rating split `(0.224, 0.631, 0.145)`, and the
learning/relearning transition matrices. It is described upstream as a typical Anki learner
profile, not this user's data.

It is registered as `model_id="fsrs_profile_defaults"`, version
`fsrs-6.6.2 defaults via fsrs-full <version>`, and now also exposes
`label=CalibrationLabel.FALLBACK`, `personalized=False`, `calibrated=False`. Policy B/C/D
result provenance already carried the id/version.

## Library changes

- `behavior/selection.py`:
  - `assess_calibration_sufficiency(...)` returns eligible/test/rating/state counts and
    concrete reasons.
  - `select_grade_model(observations, personalized_opt_in=False, ...)`:
    - defaults to `ProfileGradeModel` with `personalized_model_not_opted_in`;
    - with opt-in, fits the real model and returns it;
    - below the guardrail, still returns it with `small_sample_opt_in` and every failed
      count;
    - if the fit is impossible, returns the fallback with
      `personalized_model_unavailable`.
- `adapters/grade_model.py`: fallback label/personalized/calibrated attributes.
- Exports and tests.

## Guardrail

Defaults: 300 eligible observations, 60 test observations, 30 per rating, 50 per state,
after reset-episode exclusion. These are product-safety thresholds, not statistical proof.

The current profile (195 observations, 39 test, Hard 2, NEW 43 / LEARNING 66 / REVIEW 80 /
RELEARNING 6) is below the guardrail. Personalization is therefore an experimental opt-in,
never the default.

## Verification

```powershell
uv run pytest tests/unit/test_grade_model_selection.py -o addopts="" -q
# 5 passed in 0.18s
uv run ruff check .
# All checks passed!
uv run mypy src
# Success: no issues found in 53 source files
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
# 599 passed
```

## App wiring status

The app-side opt-in was **not** implemented. The app repository is read-only for this
workspace, and the write classifier denied the app `result.py` edit; the partial change was
reverted and the new app file removed. The app workstream needs to:

1. Add `personalized_model: bool = False` to the comparison and plan-request schemas.
2. Call `select_grade_model(readiness.observations, personalized_opt_in=flag)` (or
   `select_model_for_user`) in the adapter.
3. Pass `grade_model=selection.model` to `compare_policies`/`optimize_schedule`.
4. Return `selection.to_dict()` in the comparison/plan payload and surface its warnings.
5. Add the UI checkbox and a notice that the generic preset is active by default, or that the
   experimental personalized model is active and why the sample is considered small.

Until that wiring lands, the app continues to use the generic preset.

## Status

**Library complete; app wiring pending.**
