---
title: "SLICE-13 — Canonical observation ordering and reset episodes (F-10)"
summary: "Implement the library-side F-10 guardrail so calibration cannot train across resets."
status: "Complete"
date: "2026-11-23"
---

# SLICE-13 — Canonical observation ordering and reset episodes (F-10)

- **Date:** 2026-11-23
- **Objective:** Adopt the application's canonical review-log order and make reset boundaries
  explicit, without depending on the app-side F-01 fix.
- **ADRs / requirements:** F-10, F-01 (app-side still open), ADR-0003, REQ-BEH-001.
- **Workstream:** ADR decisions and objective weighting (ownership register).
- **Scope:** `ReviewObservation`, a new observation guardrail module, the chronological split,
  the calibration warning, tests, and documentation.
- **Out of scope:** the application's reset/sequence defect (F-01), real-history fitting
  (SLICE-07B), and any change to the calibration metrics.

## What was implemented

- `ReviewObservation` now carries the app's `sequence: int | None` and `log_id: str | None`,
  validated and serialized.
- `behavior/observations.py` adds:
  - `canonical_observation_key` — `(review_time, sequence, log_id)` with deterministic
    tie-breaks; missing sequence/log ids sort after present ones at the same instant.
  - `sort_observations` — canonical ordering; a duplicate non-null `log_id` raises
    `InvalidScenario` so one persisted review cannot be counted twice.
  - `split_reset_episodes` — per-card episodes; a boundary is `state_before == NEW` after prior
    observations or a non-increasing `sequence` (reset restart). The first observation of a card
    is the initial episode, never a reset.
  - `has_reset_boundary`, `reset_episode_count` for diagnostics.
- `chronological_split` now uses `sort_observations`, so train/validation/test ordering follows
  F-10 instead of a local key.
- `calibrate_grade_model` appends a `reset_boundaries_detected` warning when resets are found;
  metrics are unchanged and the synthetic label is preserved.
- The helpers and `ObservationEpisode` are exported from the package root for the app adapter.

## Files changed

- `src/fsrs_exam_optimizer/contracts/behavior.py` — `sequence`, `log_id`, `ObservationEpisode`.
- `src/fsrs_exam_optimizer/behavior/observations.py` (new).
- `src/fsrs_exam_optimizer/behavior/splits.py` — canonical ordering.
- `src/fsrs_exam_optimizer/behavior/calibration.py` — reset warning.
- `src/fsrs_exam_optimizer/behavior/__init__.py`, `contracts/__init__.py`, `__init__.py` —
  exports.
- `tests/unit/test_observations.py` (new, 8 tests), `tests/unit/test_calibration.py` (reset
  warning).
- `docs/architecture/02_CONTRACTS.md`, `03_DATA_MAPPING.md`, `04_BEHAVIOR_AND_MEMORY.md`,
  `docs/tasks/slice-roadmap.md`, `CLAUDE.md`, `docs/README.md`,
  `docs/tasks/slices/README.md`.

## Commands and actual results

```powershell
uv run ruff check .          # All checks passed!
uv run mypy src              # Success: no issues found in 50 source files
uv run pytest tests/unit/test_observations.py tests/unit/test_calibration.py -q   # 18 passed
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                             # 519 passed
```

## Known limitations

- F-01 is an application defect; this guardrail makes the library reset-safe but does **not**
  fix the app. Live integration and real-history fitting remain blocked until the app owner
  fixes or accepts F-01.
- The sequence-restart heuristic treats a non-increasing `sequence` as a boundary. A duplicate
  sequence without a reset is therefore segmented rather than rejected; that is conservative for
  training.
- Legacy rows without `sequence`/`log_id` sort deterministically but cannot be checked for
  duplicates or reset boundaries.
- `ReviewObservation` has no JSON Schema yet; it is an input/training contract, not one of the
  five public result payloads.

## Status

**Complete.** The library-side F-10 guardrail is in place; the app-side F-01 fix remains open.
