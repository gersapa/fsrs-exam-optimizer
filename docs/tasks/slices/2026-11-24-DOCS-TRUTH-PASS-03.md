---
title: "DOCS-TRUTH-PASS-03 — current pins and drift guard"
summary: "Reconcile stale app/optimizer pins after the 0.2.0 and app consumption merges, and add an enforced truth-pass cadence."
status: "Complete"
date: "2026-11-24"
---

# DOCS-TRUTH-PASS-03 — current pins and drift guard

- **Date:** 2026-11-24
- **Objective:** Fix current-state documentation drift after the app moved to the 0.2.0
  optimizer and schema 52, and prevent recurrence.
- **Scope:** docs and one architecture test; no engine, app, or schema change.

## Drift found

Current-state prose still cited the pre-0.2.0 app and optimizer pins:

- app `master` `6466cd1` / `2b22b0a`, schema 50/51, Alembic `0052`/`0053`;
- optimizer ref `c4eb449` / `c6ada86` / `cd52c05`;
- “the app still uses the generic model” after the opt-in and model store landed;
- `APP-CONSUMPTION-HANDOFF.md` still said the export was not consumed.

## Fixed

- `docs/current-state.json` is now the machine-readable source of truth:
  - app `8975378`, source `7673faf`, optimizer ref `8ac6ed0`, schema 52,
    Alembic `0054_exam_grade_models`;
  - library 0.2.0; `fsrs-full` repo `418708b` / engine pin `5e3910e`;
  - stale-pin list for the guard.
- Updated `CLAUDE.md`, `README.md`, `docs/tasks/slice-roadmap.md`,
  `docs/tasks/APP-CONSUMPTION-HANDOFF.md`, `docs/testing.md`, and architecture docs
  00/03/11.
- Added `docs/tasks/docs-truth-pass.md` with triggers and checklist.
- Added `tests/architecture/test_current_state_pins.py`:
  - current app master/ref must appear in every current-state document;
  - schema/Alembic pins must appear where the schema is described;
  - known stale pins fail outside lines marked historical/superseded;
  - the last truth pass older than 60 days fails.

## Verification

```powershell
uv run pytest tests/architecture/test_current_state_pins.py tests/architecture/test_documentation.py
# 10 passed
uv run ruff check .        # all checks passed
uv run mypy src            # clean, 56 source files
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
# 663 passed
```

## Cadence

Run the truth pass after every pin/sibling merge, before every release, monthly, and whenever
the pin guard fails. The runbook is `docs/tasks/docs-truth-pass.md`; the 60-day test makes a
missed pass visible in CI.

## Status

**Complete.** Current prose matches `8975378` / `8ac6ed0` / schema 52, and drift is now guarded.
