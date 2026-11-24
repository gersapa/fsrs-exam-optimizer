---
title: "ANKI-03 — Exploratory review-duration model"
summary: "Descriptive per-state/rating duration summaries from the external Anki corpus; no time admission."
status: "Complete"
date: "2026-11-23"
---

# ANKI-03 — Exploratory review-duration model

- **Date:** 2026-11-23
- **Objective:** Summarize observed `ReviewObservation.duration_ms` into
  `(state_before, rating)` duration cells with a global fallback, and report the
  result on the primary FSRS-era Anki window plus a full-history sensitivity.
- **Requirement IDs / ADRs:** REQ-BEH-001, ADR-0015, ADR-0036.
- **Workstream / owned paths:** `src/fsrs_exam_optimizer/behavior/`,
  `src/fsrs_exam_optimizer/contracts/`, `scripts/`, `docs/contracts/`,
  `tests/unit/`, `tests/contract/`, documentation.
- **Out of scope:** enabling `daily_time_cap_seconds`/`total_time_cap_seconds`,
  changing scheduling, selection, attempt accounting, or any
  `UnsupportedCapability` refusal; FSRS transition/retention fitting; cross-user
  pooling; a calibrated predictive duration model.

## ADR-0015 boundary

ADR-0015 remains accepted: review-time caps are **unsupported/deferred**. This
slice is **model-only**:

- `DurationModel.time_budget_supported = False` and
  `DurationModelReport.time_budget_supported` is a fixed `False`; the DTO
  rejects `True` with `InvalidScenario`.
- No simulator, policy, orchestrator, or facade behavior changed.
- A duration summary is descriptive evidence, never an admission rule. The
  report warnings state that it is not a calibrated study-time budget and does
  not enable time admission.
- Duration observations remain recorded, but `ProgressLedger.seconds_used_by_study_day`
  still does not constrain a plan.

## Files changed

- `src/fsrs_exam_optimizer/behavior/duration.py` (new) — `DurationModel`,
  `fit_duration_model`, deterministic summaries (mean/median/nearest-rank p90,
  optional log-normal `mu`/`sigma`), sparse/missing-cell global fallback.
- `src/fsrs_exam_optimizer/contracts/behavior.py` — `DURATION_SCHEMA_VERSION`,
  `DurationModelLabel`, `DurationSummary`, `DurationCell`, `DurationModelReport`.
- `src/fsrs_exam_optimizer/__init__.py` — public exports.
- `docs/contracts/schemas/duration_model_report.schema.json` (new).
- `docs/contracts/examples/duration_model_report.json` (new, synthetic).
- `scripts/anki_duration.py` (new) — aggregate-only CLI over `extract_observations`.
- `tests/unit/test_duration_model.py` (new) — synthetic known values, ignored
  durations, sparse fallback, refusal, label/provenance, reproducibility.
- `tests/contract/test_json_schemas.py` — example registration, generated
  payload validation, schema-version assertion.

## Model rules

| Rule | Behavior |
|---|---|
| Duration source | `ReviewObservation.duration_ms`; no new data access in `src/` |
| Missing (`None`) | Counted in `missing_duration_count`; excluded from fitting |
| Non-positive (`0`) | Counted in `nonpositive_duration_count`; excluded from fitting |
| Positive samples | Pooled globally and per `(state_before, rating)` |
| Qualified cell | At least `minimum_samples` (default 30) positive durations |
| Sparse/missing cell | Lookup and report use the global summary; `uses_global_fallback=True` |
| Insufficient corpus | Fewer than `minimum_samples` positive durations raises `InsufficientBehaviorData` |
| Percentiles | Deterministic: arithmetic mean, conventional median, nearest-rank p90 |
| Log-normal fields | `mu_log`/`sigma_log` describe `ln(duration_ms)` when at least two positive samples exist |
| Report cells | All 16 state/rating combinations are listed with `sample_count`, `qualified`, `uses_global_fallback`, and a summary |
| Label/source | `exploratory_duration_model`; `source` is `synthetic` or `external`; `personalized=False` |

Real-history fitting is refused with `UnsupportedCapability`, consistent with
the SLICE-07B gate.

## Commands executed and actual output

```powershell
uv run ruff check .
# All checks passed!
uv run mypy src
# Success: no issues found in 52 source files
uv run pytest tests/unit/test_duration_model.py tests/contract/test_json_schemas.py -o addopts="" -q
# 37 passed in 0.56s
uv run python scripts/anki_duration.py --collection local/anki/collection.anki2 --output local/anki/duration.json
# wrote local\anki\duration.json
```

The full suite was intentionally not run in this slice; the orchestrator runs it.

## Results (aggregate only)

Primary window `2025-01-01` onward; sensitivity is all usable history.
`minimum_samples=30`; every cell qualified in both windows (`fallback_cell_count=0`).

| Global metric | Primary (2025-01-01+) | Full history |
|---|---|---|
| Observations | **10,862** | **23,542** |
| Positive durations used | 10,861 | 23,540 |
| Missing durations | 0 | 0 |
| Non-positive durations ignored | 1 | 2 |
| Mean (ms) | 32,539.96 | 20,215.81 |
| Median (ms) | **24,000** | **10,861** |
| p90 (ms) | 60,000 | 60,000 |
| Log-normal `mu` | 10.0247 | 9.2993 |
| Log-normal `sigma` | 0.9200 | 1.1693 |
| Fallback cells | 0 / 16 | 0 / 16 |

Per-cell coverage and median (ms):

| State / rating | Primary n | Primary median | Full n | Full median |
|---|---:|---:|---:|---:|
| NEW / AGAIN | 1,158 | 58,000 | 1,502 | 41,000 |
| NEW / HARD | 137 | 38,184 | 161 | 30,921 |
| NEW / GOOD | 432 | 24,000 | 1,311 | 9,557 |
| NEW / EASY | 493 | 24,000 | 1,133 | 8,037 |
| LEARNING / AGAIN | 648 | 41,433 | 1,210 | 19,545 |
| LEARNING / HARD | 235 | 31,000 | 325 | 24,000 |
| LEARNING / GOOD | 1,434 | 15,000 | 2,810 | 9,000 |
| LEARNING / EASY | 835 | 17,955 | 1,250 | 13,000 |
| REVIEW / AGAIN | 992 | 58,000 | 1,628 | 33,000 |
| REVIEW / HARD | 408 | 24,841 | 706 | 11,968 |
| REVIEW / GOOD | 896 | 17,000 | 3,955 | 5,314 |
| REVIEW / EASY | 1,492 | 18,000 | 3,346 | 7,760 |
| RELEARNING / AGAIN | 270 | 35,990 | 1,342 | 12,344 |
| RELEARNING / HARD | 193 | 30,428 | 320 | 18,272 |
| RELEARNING / GOOD | 617 | 15,000 | 1,309 | 9,000 |
| RELEARNING / EASY | 621 | 14,000 | 1,232 | 9,808 |

The FSRS-era primary window has materially longer reviews than full history.
Full-history rows span the 2011–2026 SM-2 and FSRS eras and mix review habits;
they are reported only as a labelled sensitivity under ADR-0036.

## Privacy and handling

- The ignored local copy `local/anki/collection.anki2` is opened read-only
  (`mode=ro&immutable=1`) by the existing `extract_observations` importer.
- Only `revlog` columns are read; no note text, card content, tags, deck names,
  card IDs, or timestamps appear in output.
- `scripts/anki_duration.py` prints/writes only aggregate counts and
  distributions; `local/anki/duration.json` is git-ignored and was not added.
- The live Anki profile was not modified.

## Known limitations

- **Descriptive, not calibrated.** The summaries are observed frequencies, not
  a validated predictive duration distribution; there is no held-out duration
  metric and no fitted regression.
- **Self-timed.** `duration_ms` may exclude reading/encoding, interruptions,
  and abandoned attempts; zero values are treated as unrecorded, not free.
  Learning *new* material may require time outside rated attempts.
- **p90 plateau.** The p90 is exactly 60,000 ms in 13 of 16 primary cells and
  in many full-history cells. This is consistent with a recording ceiling or
  coarse self-timing; do not use it as a safe admission upper bound.
- **Fallback untested on this corpus.** All cells cleared `minimum_samples=30`,
  so the global-fallback path is covered only by synthetic tests.
- **Era mixing in full history.** The full-history window is a sensitivity, not
  the primary estimate; the 2025-01-01 cutoff is a convention, not a recorded
  FSRS-enable event.
- **No policy implication.** No attempt-budget, time-budget, scheduling,
  selection, or `E_D − E_B` claim follows from these numbers.
- The model is same-user external evidence; it is not `fsrs_cards`
  personalization and involves no cross-user pooling.

## Status

**Complete.** The exploratory duration model, report DTO, JSON Schema, example,
aggregate CLI, and synthetic tests are in place. ADR-0015 remains unchanged:
review-time caps stay unsupported and no scheduling behavior changed.
