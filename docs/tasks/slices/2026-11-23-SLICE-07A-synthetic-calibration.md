---
title: "SLICE-07A — Synthetic calibration pipeline validation"
summary: "Chronological observation splits, smoothed state/step grade fit, held-out calibration metrics, and an explicitly synthetic artifact."
status: "Complete"
date: "2026-11-23"
---

# SLICE-07A — Synthetic calibration pipeline validation

- **Date:** 2026-11-23
- **Objective:** Validate the calibration pipeline without fitting the user: build observations,
  split chronologically, fit a smoothed state/step grade model, evaluate held-out calibration,
  and serialize an artifact. Real-history fitting remains gated.
- **Requirement IDs / ADRs:** REQ-BEH-001; ADR-0019, ADR-0020.
- **Workstream / owned paths:** `contracts/behavior.py`, new `behavior/`,
  `contracts/__init__.py`, package exports, tests, docs.
- **Out of scope:** real-history fit (SLICE-07B), conditional grade features, duration model,
  model pooling, predicted-causal claims.

## Implementation

- `ReviewObservation`: neutral historical observation with state/step before/after, rating,
  elapsed days, optional S/D, schedule/duration/preset provenance. Validates timestamps and
  ranges.
- `chronological_split`: sorts by `(review_time, card_id, rating, study_day)` and produces
  train/validation/test without future leakage; refuses tiny or empty splits.
- `fit_grade_model`:
  - counts ratings by state/step key (`REVIEW`, `LEARNING:{0,1,2}`, `RELEARNING:{0,1,2}`,
    `NEW`);
  - additive smoothing toward generic state priors;
  - refuses `source="real"` with `UnsupportedCapability` until SLICE-07B;
  - requires a minimum sample.
- `FittedGradeModel`: conforms to the `GradeModel` port; exact state/step key, state fallback,
  then global fallback; JSON round-trip and stable artifact hash.
- `calibrate_grade_model`:
  - fits on train, reports validation and test log loss/Brier;
  - builds ten reliability bins for the binary Again probability;
  - reports state coverage, split counts, artifact hash, and warnings;
  - always labels the output `synthetic_calibration`, `personalized=False`, with a warning that
    the label/source are caller-declared.
- The fitted model can be injected into `compare_policies(..., grade_model=model)` without any
  API change.

## Tests

- Unit: observation validation; chronological split/no future leakage; split-size refusal;
  real-source refusal; small-sample refusal; artifact hash round-trip; unseen-step fallback;
  report shape/serialization; synthetic label and warnings.
- Statistical: synthetic recovery of known state/step probabilities within 0.05; finite
  held-out log loss/Brier; bin counts sum to the test split; pass/fail coverage; positive
  smoothed probabilities normalized; fitted-model injection into a four-policy comparison with
  `grade_model_id` provenance.

No test asserts real-world calibration or policy superiority.

## Commands executed and actual results

```powershell
uv run ruff check .
# All checks passed!

uv run mypy src
# Success: no issues found in 42 source files

uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
# 428 passed in 2.04s

uv run pytest tests/performance -m slow
# 5 passed, 2 deselected in 51.05s
```

Per layer: unit 143, contract 30, parity 223, architecture 3, integration 13, property 4,
statistical 12; performance 5; GATE-1B 2.

## Known limitations

- Synthetic only. The model is a smoothed state/step frequency table, not a conditional
  `P(grade | S,D,R,step,history)` model.
- No real observations; the app database remains empty and F-01 blocks real-history fitting.
- No duration model; no model pooling/calibration comparison beyond the synthetic recovery.
- Reliability bins describe the binary Again probability; they are not a confidence interval.
- `source`/`label` are declared by the caller; the library refuses only the explicit
  `source="real"` path in this slice.

## Status

**Complete.** Next: SLICE-09 policy-aware orchestration; SLICE-07B real fitting waits for
F-01, a populated read-only database, and ADR-0019/0020.
