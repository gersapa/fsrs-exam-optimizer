---
title: "APP-CONSUMPTION-01 — app opt-in and persisted provenance"
summary: "App-side consumption of select_grade_model, schema 51 provenance, UI notice, and optimizer pin c6ada86."
status: "Complete"
date: "2026-11-24"
---

# APP-CONSUMPTION-01 — app opt-in and persisted provenance

- **Date:** 2026-11-24
- **Objective:** Finish the app side of the real-model handoff: explicit opt-in, model
  disclosure, persisted provenance, UI notice, and the optimizer pin.
- **ADRs:** library ADR-0037/0039/0040; app ADR 0188/0190.

## App commits

- Feature commit `1ef0ee8` — `feat: persist personalized grade-model provenance`
- Merge `9162b87` — merged to `fsrs_cards` `master` and pushed.

## What changed

- `personalized_model` is a default-off flag on comparison and plan requests.
- The adapter selects via `select_grade_model`; the generic preset remains the default.
- Comparison/plan responses carry the disclosure.
- Migration `0053_exam_plan_grade_model_provenance` adds model id/version/source/artifact
  hash/label/personalized to `exam_plans`; schema 51.
- The comparison section has a default-off checkbox and generic/personalized/experimental
  notices; greedy plans warn that the personalized model has no effect.
- `FSRS_EXAM_OPTIMIZER_REF` is `c6ada86`.

## Verification (actual)

```powershell
cd D:\_Projects\fsrs_cards\apps\api
uv run ruff check .        # All checks passed
uv run mypy src            # Success: no issues found in 252 source files
uv run pytest -o addopts="" -q
# 1321 passed, 7 skipped in 812.08s

pnpm client:typecheck      # pass
pnpm workbench:typecheck   # pass
pnpm workbench:test        # 1203 passed
```

## Remaining gap

The app reads `review_logs` directly; it does not yet consume the exported
`exam_calibration_observations/1` artifact. The library loader is available, so that is a
future app slice, not a blocker for the opt-in.

## Status

**Complete.** App `master` is at `9162b87`; the library pin is `c6ada86`.
