---
title: "ANKI-02 — External Anki behavior calibration"
summary: "Primary FSRS-era versus full-history external calibration comparison on the same-user Anki corpus."
status: "Complete"
date: "2026-11-23"
---

# ANKI-02 — External Anki behavior calibration

- **Date:** 2026-11-23
- **Objective:** Run the grade-model calibration on the external Anki corpus and compare the
  FSRS-era primary window with full-history sensitivity, without presenting either as
  `fsrs_cards` personalization.
- **Requirement IDs / ADRs:** REQ-BEH-001, ADR-0019, ADR-0036.
- **Workstream / owned paths:** `scripts/`, `src/fsrs_exam_optimizer/behavior/`,
  `src/fsrs_exam_optimizer/contracts/`, `docs/contracts/schemas/`, `tests/unit/`.
- **Out of scope:** FSRS transition/retention fitting, cross-user pooling, and any
  personalized label.

## What changed

- `CalibrationLabel` gained `EXTERNAL = "external_corpus_calibration"`.
- `CalibrationReport.source` accepts `"external"`.
- `fit_grade_model(source="external")` and `calibrate_grade_model(source="external")` fit and
  label the corpus as external, with `personalized=False` and an explicit warning.
- `source="real"` remains refused with `UnsupportedCapability` until a populated read-only
  `fsrs_cards` database and the SLICE-07B decision exist.
- `docs/contracts/schemas/calibration_report.schema.json` enums updated.
- `tests/unit/test_calibration.py::test_calibration_labels_an_external_corpus` added.
- `scripts/anki_calibrate.py` runs the primary and full-history comparisons and writes only
  aggregate JSON.

## Results (aggregate only)

Chronological 60/20/20 split, reset-episode exclusion on (no resets detected in Anki rows).

| Metric | Primary (2025-01-01+) | Full history |
|---|---|---|
| Observations | **10,862** | **23,542** |
| Train / validation / test | 6,517 / 2,172 / 2,173 | 14,125 / 4,708 / 4,709 |
| Validation log loss | **1.3492** | 1.4147 |
| Validation Brier | **0.7576** | 0.7966 |
| Test log loss | **1.3226** | 1.3678 |
| Test Brier | **0.7075** | 0.7389 |

Label `external_corpus_calibration`, source `external`, `personalized=false` in both runs.
The primary FSRS-era window has lower held-out log loss and Brier score than the full
history, consistent with era mixing in the 2011–2024 rows; the full history therefore stays a
separately reported sensitivity, not the primary result.

Warnings preserved in both reports:

- `external_corpus: fitted on same-user external history; this model is not personalized to
  fsrs_cards.`
- `label_declared: source and label are caller-declared; the library does not verify data
  provenance.`
- `reliability_bins: bins describe the binary Again probability, not a confidence interval
  for the mean.`

## Interpretation boundaries

- This is a **behavior model** (grade/learning-step frequencies), not FSRS S/D or retention
  calibration.
- It is same-user external evidence, not `fsrs_cards` personalization and not a cross-user
  pooled model.
- The numbers above are held-out predictive metrics on Anki reviews; they establish that an
  external corpus can be fitted and labelled, not that the optimizer's exam forecast is
  validated.
- No policy claim (`E_D − E_B`) follows from these results.

## Files and privacy

- `scripts/anki_calibrate.py`; output `local/anki/calibration.json` is git-ignored.
- Only aggregate counts and metrics are written; no card IDs, timestamps, note text, tags, or
  deck names.
- The live Anki profile was not modified.

## Tests and commands executed

```powershell
uv run python scripts/anki_calibrate.py --collection local/anki/collection.anki2 --output local/anki/calibration.json
# wrote local\anki\calibration.json
uv run pytest tests/unit/test_calibration.py tests/unit/test_anki_observations.py
# 15 passed in 0.21s
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
# 572 passed in 6.75s
uv run ruff check .
# All checks passed!
uv run mypy src
# Success: no issues found in 51 source files
```

## Known limitations

- The FSRS-enable date is a user estimate (end 2024 / start 2025); the 2025-01-01 window is a
  convention, not a recorded event. Re-run with another cutoff if the date is confirmed.
- The calibration uses the library's synthetic-tuned topology; this stage validates the
  external path and label, not a tuned model.
- Real `fsrs_cards` calibration (SLICE-07B) remains blocked on populated reset-safe history.

## Status

**Complete.** The external corpus path is implemented, labelled, and reported separately from
any personalized claim.
