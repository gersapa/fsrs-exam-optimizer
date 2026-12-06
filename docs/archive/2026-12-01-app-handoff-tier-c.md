---
title: "App handoff — Revision Planner changes in this session"
summary: "Tier C reassessment and alignment plus ported 0.1.3 improvements, with the app-side wiring checklist from that version."
status: "Archived"
date: "2026-12-01"
---

# App handoff — Revision Planner changes in this session

- **Archived:** 2026-12-06 — library facts are folded into API.md; the wiring checklist is
  historical and must be re-verified against the current version before use.

This document is for the FSRS Cards app (`D:\_Projects\fsrs_cards`). It covers the
Tier C reassessment work from the earlier session and the Tier C alignment plus
0.1.3 improvements ported in this session.

The app remains read-only from this repository. Apply these changes in the app
repository, then point its dependency at the updated `revision-planner` build.

## What changed in the library

### 1. Tier C reassessment (earlier session)

- `Options.reassess_testable_relearning` (default `False`) and
  `Options.testable_relearning_after` (default `1`; inert while the flag is off).
- `Options.relearning_thresholds` now returns:
  - Protect A: A, B, and C thresholds when enabled.
  - Protect A + B · least work: A and B only; C is never reassessed.
  - Protect A + B · maximize C: A, B, and C thresholds when enabled.
- A due relearning card that reaches its tier threshold may be deferred for one
  slot in favour of a better existing card. The deferred card keeps its FSRS
  state and due time.
- The library’s `0` threshold means “reassess immediately”. The app’s JSON `0`
  means “off” and `"immediate"` maps to a library threshold of `0`.

### 2. Tier C target alignment (this session)

- `Forecast.joint_success_with_c_target` is the fraction of rollouts where the
  plan passes validation **and** the resulting existing Tier C recall meets
  `c_floor`. It is `None` when Tier C is protected or has no target/cards.
- `SearchPoint.passed` now requires `joint_success_with_c_target` to meet the
  planner’s `minimum_joint_success`. Reverse searches therefore use the Tier C
  target as an acceptance threshold without changing scheduling.
- `search._candidate` no longer forces `protect_c=True` when `c_floor` is set.
  Reverse candidates run the caller’s exact `Options`.
- `SearchPoint` has a new `minimum_joint_success` field (default `1.0`).
- `Options.protect_c=True` remains the explicit way to make Tier C a protected
  floor in both directions.

### 3. Ported 0.1.3 improvements

- `Options.a_floor` is now `float | None`. A target is required only for a
  populated protected tier. `protect_c=True` with no existing Tier C cards
  raises `ValueError`.
- Missed-day fractions use `Decimal` half-up rounding instead of float
  `floor(x + .5)`.
- `plan()` evaluates the configured day-one policy directly when
  `fixed_protection_quota` is set (`evaluate_day_one()`), and skips the
  protection-policy search when no tier floor applies.
- Reverse searches accept `date_overrides`: those dates keep their configured
  caps while the candidate daily cap applies to the other days. Supported by
  `find_daily_workload`, `scan_daily_workload`, `automatic_daily_workload`,
  `workload_ceiling`, and `find_revision_start`.
- `max_new_intake` no longer forces `maximize_new_starts=True`; the caller’s
  `Options.maximize_new_starts` is honoured.
- Scheduler reassessment now:
  - skips discretionary reassessment while a protected/coverage requirement is
    unmet (`_required_choice` guard);
  - scans all discretionary REVIEW cards as alternatives;
  - counts revision attempts for newly started cards as well as existing cards
    in `rate()` and `_restore_day()`.

## App changes required

### A. Configuration and UI

1. `apps/api/.../revision_simulator.json`
   - Add `"testable_relearning_after": {"min": 0, "default": 0}`.
   - Add `"protect_c": {"default": false}`.
2. `apps/api/.../settings.py`
   - Add `testable_relearning_after` to `OPTIONAL_MAXIMUM`.
   - Add `protect_c` to `_BOOL_KEYS`.
3. `apps/api/.../config.py`
   - Extend legacy translation/backfill for `testable_relearning_after` and
     `protect_c`.
4. Workbench (`revisionSimulatorModel.ts`, `RevisionSimulatorPanel.tsx`)
   - Add `testable_relearning_after` (`number | "immediate"`, default `0`) and
     the third NumberField “Testable attempts before reassessment (0 = off)”.
   - Add the `protect_c` checkbox “Protect Tier C in both modes”.
   - Tier C target label: no longer “reporting only”. Use the 0.1.3 hint:
     “Used for Backward pass/fail and shown in Forward. Enable Tier C
     protection to also use it for scheduling.”
   - In backward results, display
     `joint_success_with_c_target ?? joint_success` for the “meets all required
     goals” line.
   - If the app maps forecasts manually, add
     `joint_success_with_c_target: number | null` to its DTO/TS type.

### B. Scenario builder (`scenario.py`)

1. Pass `protect_c=bool(config.get("protect_c", False))` to `Options`.
2. For an intake reverse request, set `maximize_new_starts=True` on the
   `Options` used by `max_new_intake` (for example, when
   `config.get("reverse", {}).get("goal") == "intake"`). The search no longer
   forces it; without this the intake result can become “no starts”.
3. If the UI permits an empty Tier A/B floor, pass `a_floor=None` / `b_floor=None`
   instead of a dummy value. Validate a target only when that protected tier
   has existing cards. Expect `protect_c=True` with no existing Tier C to raise.
4. `testable_relearning_after` mapping stays as in the earlier session:
   - JSON `0` → flag `False`.
   - JSON `"immediate"` → flag `True`, threshold `0`.
   - Positive integer → flag `True`, threshold that integer.

### C. Reverse runner (`runner.py`)

1. Pass the date-cap mapping as `date_overrides` to workload searches:
   - `find_daily_workload(..., date_overrides=overrides)`
   - `scan_daily_workload(..., date_overrides=overrides)`
   - `automatic_daily_workload(..., date_overrides=overrides)`
   - `workload_ceiling(planner, date_overrides=overrides)`
   - `find_revision_start(..., date_overrides=overrides)`
   - `start_workload_frontier(..., date_overrides=overrides)` (forwarded via
     `**search_options`)
   Use the existing `ScenarioBundle.overrides` mapping (the same values the app
   already puts into `scenario.daily_attempt_caps`). The library requires
   per-date caps to exist when `date_overrides` is passed.
2. For the FSRS+ reference planner in the backward path, keep setting both
   reassessment flags `False` (as today).
3. The backward result’s “inputs used” should reflect the candidate options.
   The library now runs candidates with the base options, so
   `asdict(planner.options)` is accurate; no hidden `protect_c` override
   remains.

### D. Tests and help

- Add app tests for:
  - `protect_c` off: forward Tier C target is reporting-only; backward
    candidates fail when the target is not met.
  - `protect_c` on: forward and backward both protect Tier C; the target is
    required.
  - `date_overrides`: a date cap higher than the searched daily cap is
    preserved.
  - intake: with `maximize_new_starts=True` the search returns starts; without
    it, it does not force them.
  - `protect_c=True` with no existing Tier C raises a clear error.
- Update golden results/snapshots that record `candidates_evaluated` or the
  backward detail percentage. The day-one fixed-policy branch and the
  no-floors shortcut change candidate counts, not the meaning of the plan.

## Compatibility notes

- `Options.a_floor` is now `float | None`; existing float callers are
  unchanged.
- `max_new_intake` is a breaking behavioral change unless the app opts in with
  `maximize_new_starts=True`.
- `find_daily_workload`, `scan_daily_workload`, `automatic_daily_workload`,
  `workload_ceiling`, and `find_revision_start` accept a new optional
  `date_overrides` keyword; existing calls remain valid.
- `Forecast` and `SearchPoint` gained fields with defaults, so positional
  construction in app code remains valid; serializers should include the new
  forecast field.
- `plan()` may evaluate fewer candidate policies when `fixed_protection_quota`
  is set or no tier floor applies.

## Verification after wiring

```powershell
# library repository
uv run ruff check .
uv run mypy src
uv run pytest
uv run python -m revision_planner.selftest
uv run python -m revision_planner.example
uv build --clear
```

Then run the app’s revision-simulator and revision-scheduler tests against the
rebuilt `revision-planner` wheel, including a forward/backward comparison with
`protect_c` off and on.
