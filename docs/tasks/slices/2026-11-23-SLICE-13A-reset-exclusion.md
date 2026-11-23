---
title: "SLICE-13A — enforce reset-exclusion in calibration"
summary: "Drop post-reset observations by default; keep an explicit exploratory opt-out."
status: "Complete"
date: "2026-11-23"
---

# SLICE-13A — enforce reset-exclusion in calibration

- **Date:** 2026-11-23
- **Objective:** Turn the F-10 reset guardrail from a warning into default behavior, so a
  calibration run cannot train across a reset.
- **ADRs / requirements:** F-10, F-01 (app-side still open), REQ-BEH-001.
- **Scope:** `calibrate_grade_model` signature and behavior, tests, and documentation.
- **Out of scope:** the app-side F-01 fix and real-history fitting (SLICE-07B).

## What changed

- `calibrate_grade_model(..., exclude_post_reset: bool = True)` now:
  - segments the observations with `split_reset_episodes`;
  - drops every observation belonging to a post-reset episode before the minimum-count check
    and the chronological split;
  - reports `reset_boundaries_detected` with the post-reset episode count and the number of
    excluded observations.
- `exclude_post_reset=False` keeps the observations for exploratory analysis and reports
  `post-reset history was NOT excluded`.
- If exclusion leaves fewer than `minimum_observations`, the existing typed
  `InsufficientBehaviorData` refusal applies.
- Metrics, labels, and the synthetic-only gate are unchanged.

## Files changed

- `src/fsrs_exam_optimizer/behavior/calibration.py` — exclusion and warning.
- `tests/unit/test_calibration.py` — asserts 60 kept of 61, and the 61-observation exploratory
  opt-out.
- `docs/architecture/04_BEHAVIOR_AND_MEMORY.md`, `docs/tasks/slice-roadmap.md`, `CLAUDE.md`,
  `docs/README.md`, `docs/tasks/slices/README.md`.

## Commands and actual results

```powershell
uv run ruff check .          # All checks passed!
uv run mypy src              # Success: no issues found in 50 source files
uv run pytest tests/unit/test_calibration.py tests/unit/test_observations.py -q   # 19 passed
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                             # 534 passed
```

## Known limitations

- The exclusion is per-card and applies to all cards in the input; it does not mix one card's
  post-reset episode into another card's history.
- A legacy row without `sequence`/`log_id` that does not signal a reset via `state_before=NEW`
  cannot be detected.
- Real fitting remains blocked by the app-side F-01 fix and the absence of populated data.

## Status

**Complete.** Calibration is reset-safe by default; exploratory opt-out is explicit.
