---
title: "EXPORT-LOADER-01 — load the app calibration observations export"
summary: "Add ReviewObservation.from_dict and a content-free loader for the app's exam_calibration_observations/1 artifact, with a matched JSON Schema and synthetic example."
status: "Complete"
date: "2026-11-23"
---

# EXPORT-LOADER-01 — load the app calibration observations export

- **Date:** 2026-11-23
- **Objective:** Let the optimizer parse the app's portable `exam_calibration_observations/1`
  artifact (app ADR 0187) back into neutral `ReviewObservation` values plus content-free
  provenance, without loosening the real-fitting gate and without recording user or row data.
- **Requirement IDs / ADRs:** ADR-0010 (review-history observations), ADR-0037 (real
  calibration), app ADR 0187 (observations export), F-01/F-10 (reset-safe sequences and
  episodes).
- **Out of scope:** a library-side export producer, real-history fitting, model persistence,
  new-card allocation, and any change to policy evaluation.

## Work

1. **`ReviewObservation.from_dict`** (`contracts/behavior.py`): rebuilds the exact `to_dict()`
   shape. Enums accept names or integer values; timestamps/dates accept ISO strings;
   missing optional fields default to null/`0`; unknown additive keys are ignored; the shared
   `__post_init__` invariants (including timezone-aware `review_time`) still decide validity.
2. **`behavior/export.py`**: adds `CALIBRATION_OBSERVATIONS_SCHEMA =
   "exam_calibration_observations/1"`, a frozen `CalibrationExportMetadata`, and
   `load_calibration_observations(payload, *, allow_post_reset=False)`. The loader enforces the
   schema, `source == "real"`, and `personalized is False`, parses rows, applies the canonical
   F-10 sort, rejects post-reset rows unless `allow_post_reset` is set, and cross-checks
   `total = eligible + excluded`, the included count, and (for `include_post_reset` payloads)
   the post-reset row count. Empty history returns an empty tuple plus zero-count metadata.
3. **Contract assets**: `docs/contracts/schemas/calibration_observations_export.schema.json`
   mirrors the app artifact (the `observations` items `$ref` the existing
   `review_observation.schema.json`); `docs/contracts/examples/calibration_observations_export.json`
   is a synthetic two-row example.
4. **Tests**: `tests/contract/test_json_schemas.py` registers the example, validates a generated
   payload, loads it, and asserts the schema const; `tests/unit/test_observation_export_loader.py`
   covers the round-trip and every validation branch.

## Files

- `src/fsrs_exam_optimizer/contracts/behavior.py` (added `ReviewObservation.from_dict` and
  private parse helpers)
- `src/fsrs_exam_optimizer/behavior/export.py` (new)
- `docs/contracts/schemas/calibration_observations_export.schema.json` (new)
- `docs/contracts/examples/calibration_observations_export.json` (new)
- `tests/unit/test_observation_export_loader.py` (new)
- `tests/contract/test_json_schemas.py` (registered example, generated payload, schema const)

## Commands and actual results

```powershell
uv run pytest tests/unit/test_observation_export_loader.py tests/contract/test_json_schemas.py -o addopts="" -q
# 46 passed in 0.93s

uv run ruff check src/fsrs_exam_optimizer/contracts/behavior.py src/fsrs_exam_optimizer/behavior/export.py tests/unit/test_observation_export_loader.py tests/contract/test_json_schemas.py
# All checks passed!

uv run mypy src
# Success: no issues found in 55 source files
```

The full suite was intentionally not run (parallel agent on unrelated files); only the
targeted unit/contract tests and the library type check were executed.

## Privacy and handling

- The loader never logs or prints the user id, card ids, log ids, or row content. Its errors
  reference only the schema, source, field names, and aggregate counts.
- `CalibrationExportMetadata.to_dict()` excludes `user_id`, every card id, and every per-review
  row; a test asserts the serialized metadata contains no user id or card id.
- The schema and example are synthetic; no real export was read or copied into the repository.

## Limitations

- There is no library-side producer or model loader; the app artifact stays local-only and real
  fitting remains gated by ADR-0037.
- The loader validates structural consistency and labels, not data provenance: the app still
  declares `source="real"` and `personalized=false` itself.
- `allow_post_reset=True` is diagnostics-only; post-reset rows must never be fit input (F-10).
- Count checks cover totals/included/excluded; individual reset-boundary rows are shape-checked
  but their observation counts are not recomputed against the payload.

## Status

**Complete.** `ReviewObservation.from_dict` and `load_calibration_observations` exist, the
schema and synthetic example validate, and the targeted tests, ruff, and mypy are clean.
