---
title: "SLICE-07B — Real per-user fsrs_cards behavior calibration"
summary: "Enable source=real for this user's reset-safe app history; personalised label, warnings, read-only reader/CLI, and aggregate real metrics."
status: "Complete"
date: "2026-11-23"
---

# SLICE-07B — Real per-user `fsrs_cards` behavior calibration

- **Date:** 2026-11-23
- **Objective:** Enable real per-user behavior calibration for this user's reset-safe
  `fsrs_cards` history, label it `personalized_calibration`, and read/calibrate the active app
  database read-only with aggregate-only output.
- **Requirement IDs / ADRs:** REQ-BEH-001, ADR-0019 (Option 2 adopted), ADR-0036 (external path
  unchanged), ADR-0037 (this decision), F-10, F-01.
- **Workstream / owned paths:** `src/fsrs_exam_optimizer/behavior/`, `scripts/`,
  `tests/unit/`, `docs/decisions/0037-real-profile-calibration.md`, this record.
- **Out of scope:** cross-user pooling, FSRS transition/retention fitting, any write to the
  sibling app repository or its database, and any population-level or policy-superiority claim.
- **Decision authority:** owner approved real per-user calibration in the current conversation
  on 2026-11-23 (recorded in ADR-0037).

## Files changed

- `src/fsrs_exam_optimizer/behavior/model.py` — accepts `source="real"`, labels
  `personalized_calibration`; invalid sources still rejected; external/synthetic unchanged.
- `src/fsrs_exam_optimizer/behavior/calibration.py` — accepts `source="real"`; report label
  `PERSONALIZED` and `personalized=True` only for real; adds the mandatory single-user /
  sample-size warning; keeps `label_declared`, `reliability_bins`, and reset-boundary warnings.
- `scripts/app_observations_lib.py` — new read-only `review_logs` reader mirroring the app
  adapter.
- `scripts/app_calibrate.py` — new aggregate-only real calibration CLI.
- `tests/unit/test_app_observations.py` — synthetic app-schema SQLite fixture (BLOB `log_id`,
  microsecond `review_time`).
- `tests/unit/test_real_calibration.py` — real label, warning, metric, and reset tests.
- `tests/unit/test_calibration.py` — replaced the old "refuses real" expectations with the
  accepted behavior; small-sample and invalid-source refusals retained.
- `docs/decisions/0037-real-profile-calibration.md` — accepted ADR.

## What changed

1. `fit_grade_model` and `calibrate_grade_model` accept `source="real"`.
   `CalibrationReport` then carries `label="personalized_calibration"`, `source="real"`, and
   `personalized=True`. Synthetic stays `synthetic_calibration` and external stays
   `external_corpus_calibration`, both `personalized=False`.
2. Every real report carries:
   `real_profile_calibration: fitted on this user's reset-safe fsrs_cards history; single-user
   and sample-size limited.` The `label_declared` provenance and `reliability_bins` warnings are
   unchanged.
3. F-10 reset-episode exclusion remains the default (`exclude_post_reset=True`); the
   exploratory opt-out is unchanged and still warns.
4. `scripts/app_observations_lib.read_observations` opens the app SQLite file with `mode=ro`,
   maps `review_logs` rows (BLOB `log_id` -> hex, microsecond `review_time` -> aware UTC,
   epoch-day `study_day` -> `date`, integer rating/states -> contract enums, plus step,
   stability/difficulty, elapsed, interval, duration, timezone, and day-start fields), tags
   `source_kind="app_review_log"`, and returns canonical `sort_observations` order. An optional
   `user_id` filter is supported.
5. `scripts/app_calibrate.py` fits `source="real"` and prints/writes only aggregate JSON:
   counts, split sizes, log loss/Brier, label, source, personalised flag, and warnings.

## Results (aggregate only)

Command (read-only URI via `mode=ro`; output in git-ignored `local/`):

```powershell
uv run python scripts/app_calibrate.py --database "D:/_Projects/fsrs_cards/apps/api/data/library.sqlite" --output local/calibration/real_profile.json
# wrote local\calibration\real_profile.json
```

Chronological 60/20/20 split, reset-episode exclusion on (no resets detected in this run):

| Metric | Value |
|---|---|
| Observations | **195** |
| Train / validation / test | 117 / 39 / 39 |
| Validation log loss | **0.8498** |
| Validation Brier | **0.5130** |
| Test log loss | **1.2373** |
| Test Brier | **0.6849** |
| Label / source / personalized | `personalized_calibration` / `real` / `true` |
| Model | `fitted_state_rating_v1` `0.1.0` |

Aggregate distributions: ratings Again 46 / Hard 2 / Good 115 / Easy 32; states before
NEW 43 / LEARNING 66 / REVIEW 80 / RELEARNING 6. Reset episodes: 0.

The active database had **195** review logs when this ran; APP-DATA-01 recorded 193 earlier the
same day. The database is live and gained two reviews between snapshots; no reset episode is
present.

## Sample-size caveat

195 observations across 43 cards over roughly three weeks clear the 50-observation minimum and
exercise the full fit/split/metric pipeline, but they are **not** enough for a strong personal
claim. The held-out test set is only 39 observations, so the test log loss (1.2373) is noisier
and less favorable than validation (0.8498). Treat the fit as a single-user, sample-size-limited
behavior model; do not present it as population-level, cross-user, or as FSRS transition
calibration.

## Privacy and handling

- The database was opened with `mode=ro` (SQLite URI); no write, migration, WAL checkpoint, or
  mutation occurred. The sibling repository was not modified.
- Only `review_logs` numeric/identifier calibration columns were read. Note text, tags, deck
  names, display names, emails, and password hashes were never selected, printed, or written.
- Output is aggregate-only; `local/calibration/real_profile.json` contains no observation rows,
  card IDs, or personal fields and is git-ignored.

## Tests and commands executed

```powershell
uv run ruff check .
# All checks passed!

uv run mypy src
# Success: no issues found in 52 source files

uv run pytest tests/unit/test_app_observations.py tests/unit/test_real_calibration.py tests/unit/test_calibration.py tests/unit/test_anki_observations.py tests/unit/test_observations.py -o addopts="" --tb=short
# 34 passed in 0.29s
```

## Documentation updated

- `docs/decisions/0037-real-profile-calibration.md` (new, accepted).
- This slice record.
- Index rows for `docs/decisions/README.md`, `docs/README.md`,
  `docs/tasks/slice-roadmap.md`, and `docs/tasks/slices/README.md` are supplied to the
  integrator (those files are outside this workstream's owned paths).

## Known limitations / unverified assumptions

- Single user, small sample, short history; no cross-user pooling and no population claim.
- The behavior model is state/step grade frequencies, not FSRS S/D or retention calibration.
- The external Anki path (ADR-0036) is unchanged and separately labelled; its numbers are not
  mixed into this result.
- No policy comparison (`E_D − E_B`) is implied by these calibration metrics.

## Status

**Complete.** Real per-user calibration is enabled, labelled, warned, tested, and run read-only
against the active app database.
