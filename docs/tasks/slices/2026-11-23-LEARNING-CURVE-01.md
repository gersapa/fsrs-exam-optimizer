---
title: "LEARNING-CURVE-01 — empirical learning curve for the grade model"
summary: "Growing-prefix held-out log loss/Brier curve against an empirical-prior baseline; descriptive only."
status: "Complete"
date: "2026-11-23"
---

# LEARNING-CURVE-01 — empirical learning curve for the grade model

- **Date:** 2026-11-23
- **Objective:** Answer "when is the sample sufficient?" beyond the fixed
  300/60/30/50 sufficiency guardrail by fitting the state/step grade model on growing
  chronological prefixes and scoring each fit on the contiguous block immediately after it.
- **Requirement IDs / ADRs:** REQ-BEH-001, ADR-0019, ADR-0037, ADR-0039.
- **Out of scope:** any change to scheduling, selection, the calibration pipeline, or the public
  result contracts; any statistical-significance or population claim; the primary policy
  comparison.

## Method

1. Read `review_logs` from the active app database read-only
   (`D:/_Projects/fsrs_cards/apps/api/data/library.sqlite`) through
   `scripts/app_observations_lib.py`. The repo-root `data/library.sqlite` is the empty
   script default and has no `review_logs` table (APP-DATA-01).
2. Canonically order observations (F-10 `(review_time, sequence, log_id)`), then exclude
   post-reset episodes by default with `split_reset_episodes`.
3. For each requested training size `n`: fit `fit_grade_model` on `ordered[:n]` and score the
   contiguous block `ordered[n:n+block]` (`block` = remainder, or a fixed `evaluation_block`).
   Log loss and Brier are computed locally over `FittedGradeModel.probabilities_for(state,
   step)`; `calibration.py` and `model.py` are unchanged.
4. Baseline: a transparent empirical **state/rating** frequency table fitted on the same train
   prefix, with the same uniform additive smoothing (`prior_strength * 0.25`). It is labelled
   `empirical_prior`; it is deliberately **not** `ProfileGradeModel` (which needs a memory model
   and snapshot).
5. Plateau: `plateau_reached(points, tolerance, window)` is true when the trailing `window`
   evaluated log losses have a range `max - min <= tolerance`. Deterministic; default tolerance
   `0.01`, window `3`. Points smaller than `minimum_train`/`minimum_evaluation` are marked
   `skipped_*` with `None` metrics, never fabricated.

## Files

- Added `src/fsrs_exam_optimizer/behavior/learning_curve.py` — `LearningCurvePoint`,
  `LearningCurve`, `evaluate_learning_curve`, `plateau_reached`.
- Added `scripts/learning_curve.py` — aggregate-only CLI.
- Added `tests/unit/test_learning_curve.py` — 13 deterministic tests.
- Added this record. Exports, `docs/README.md`, and the roadmap index are left to the
  orchestrator.

## Acceptance criteria

- Canonical ordering and default post-reset exclusion. Covered.
- Growing prefixes scored on the next contiguous block, no train/eval overlap. Covered.
- Local log-loss/Brier against an `empirical_prior` baseline. Covered.
- Deterministic plateau helper. Covered.
- Sparse points skipped/marked; empty history refused; short history returns skipped points.
  Covered.
- JSON-ready DTO; aggregate-only CLI. Covered.

## Commands executed

```powershell
uv run pytest tests/unit/test_learning_curve.py -o addopts="" -q
# 13 passed in 0.46s (rerun: 13 passed in 0.23s)

uv run ruff check src/fsrs_exam_optimizer/behavior/learning_curve.py scripts/learning_curve.py tests/unit/test_learning_curve.py
# All checks passed!

uv run ruff check .
# All checks passed!

uv run mypy src
# src\fsrs_exam_optimizer\contracts\behavior.py:113: error: Redundant cast to "_EnumT"  [redundant-cast]
# (pre-existing/unrelated: that file is being edited by the parallel export-loader work; the
#  new learning_curve module reports no mypy errors)

uv run python scripts/learning_curve.py --database "D:/_Projects/fsrs_cards/apps/api/data/library.sqlite" \
  --fractions 0.3,0.5,0.7,0.9 --output local/learning_curve.json
# wrote local\learning_curve.json

uv run python scripts/learning_curve.py --database "D:/_Projects/fsrs_cards/apps/api/data/library.sqlite" \
  --train-sizes 64,107,149 --evaluation-block 50 --output local/learning_curve_fixed.json
# wrote local\learning_curve_fixed.json
```

## Results (aggregate only, 2026-11-23)

Active profile: **214** eligible observations, **0** post-reset observations excluded. Default
`minimum_train=50`, `minimum_evaluation=20`, `prior_strength=5.0`, tolerance `0.01`, window `3`.

Suffix evaluation (fractions `0.3/0.5/0.7/0.9`):

| train | eval | log loss | baseline log loss | Δ log loss | Brier | baseline Brier |
|---|---|---|---|---|---|---|
| 64 | 150 | 0.9213 | 0.9400 | -0.0187 | 0.5168 | 0.5185 |
| 107 | 107 | 0.9693 | 0.9713 | -0.0020 | 0.5345 | 0.5315 |
| 149 | 65 | 1.0406 | 1.0329 | +0.0077 | 0.5679 | 0.5620 |
| 192 | 22 | 1.1115 | 1.1098 | +0.0016 | 0.6167 | 0.6257 |

Fixed-width hold-out (`--evaluation-block 50`):

| train | eval | log loss | baseline log loss | Δ log loss | Brier | baseline Brier |
|---|---|---|---|---|---|---|
| 64 | 50 | 0.8325 | 0.8869 | -0.0545 | 0.4698 | 0.4930 |
| 107 | 50 | 0.8716 | 0.8758 | -0.0042 | 0.4934 | 0.4896 |
| 149 | 50 | 1.0187 | 1.0123 | +0.0064 | 0.5695 | 0.5614 |

**Plateau: not reached** in either run within tolerance `0.01` (log-loss range across the last
three points is ~0.12 and ~0.15). With 214 observations the curve does not yet flatten; later
held-out blocks are also harder (higher log loss at every size), so the curve mixes "more
training" with a changing held-out segment.

## Interpretation and limitations

- **Single-user, sample-size limited.** 214 observations, one profile. This is not a population
  model and not FSRS transition calibration (ADR-0037).
- **Empirical-prior baseline.** The `empirical_prior` state/rating table is a transparent
  reference, not `ProfileGradeModel`. A negative Δ means the fitted model beats that table, not
  that it beats the generic profile used in production.
- **Not a statistical proof.** Each point is a single held-out estimate with no interval. The
  plateau flag is a deterministic heuristic over a pre-declared tolerance, not a convergence
  test.
- **Changing evaluation segment.** By design the evaluation block is the contiguous remainder
  after each prefix, so its size and content change with the prefix. Use `--evaluation-block`
  to fix its width; it still advances with the prefix, so a later, harder segment can move the
  metric independently of training size.
- No post-reset episodes were present in this profile at run time.
- Output stayed in git-ignored `local/`; no card IDs, timestamps, note text, tags, or deck names
  are printed or persisted.

## Status

**Complete.** The library helper, CLI, and tests exist; the active profile does not yet show a
plateau. Aggregates are descriptive evidence to accompany the guardrail and the held-out
calibration report, not a replacement for either.
