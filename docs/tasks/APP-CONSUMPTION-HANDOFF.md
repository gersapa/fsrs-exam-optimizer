---
title: "App consumption handoff — real grade model and opt-in"
summary: "What the app workstream must implement now that the library can load exports, fit, and select the personalized model."
status: "Delivered"
date: "2026-11-24"
---

# App consumption handoff — real grade model and opt-in

- **Status:** Delivered (2026-11-24); retained as the original checklist.
- **Library side:** `0.2.0` at `8ac6ed0` (`master`).
- **App side:** `fsrs_cards` `master` @ `915acdb`; optimizer pin `8ac6ed0`; schema 52.
  The app consumes `exam_calibration_observations/1` through app ADR 0191 and stores only
  aggregate model data; app ADR 0188/0190 added the opt-in, disclosure, and plan provenance.
- **Remaining app items:** hosted stored models stay local-only by decision; app handoff/roadmap
  docs still need a status cleanup; no optimizer code handoff remains.
- **Boundary:** the app must not vendor or modify the library. All `fsrs_exam_optimizer`
  imports stay inside `apps/api/src/fsrs_cards_api/infrastructure/exam_optimizer/`.

## What the library now provides

- `load_calibration_observations(payload, allow_post_reset=False)` — parses the app export,
  enforces schema `exam_calibration_observations/1`, `source="real"`, `personalized=false`,
  rejects post-reset rows by default, re-sorts canonically, and returns observations plus a
  content-free `CalibrationExportMetadata`.
- `ReviewObservation.from_dict(payload)` — the row parser.
- `select_grade_model(observations, personalized_opt_in=False, ...)` — returns a
  `GradeModelSelection` with:
  - `.model` (`ProfileGradeModel` by default, or `FittedGradeModel`);
  - `.mode` (`"fallback"` or `"personalized"`);
  - `.personalized`, `.sufficient`;
  - `.sufficiency` counts/reasons;
  - `.report` (real fit only);
  - `.warnings` (`personalized_model_not_opted_in`, `small_sample_opt_in`,
    `personalized_model_unavailable`).
- `assess_calibration_sufficiency(...)` — 300 total / 60 test / 30 per rating / 50 per state.
- `evaluate_learning_curve(...)` — optional evidence for whether more history is helping.

## Required app changes

### 1. Request flags

Add `personalized_model: bool = False` to:

- `modules/exam_compare/schemas.py` → `CompareExamPoliciesSchema`
- `modules/exam_planning/schemas.py` → `CreateExamPlanSchema` (inherited by
  `CreateExamPlanFromPolicySchema` and replan commands)
- `infrastructure/exam_optimizer/scenario.py` → `ExamPlanRequest`
- `modules/exam_planning/models.py` / `api.py` → carry the flag on the command

Default must remain `False`.

### 2. Adapter selection

Create `infrastructure/exam_optimizer/personalized.py` (or equivalent inside the adapter
package):

- read readiness with `read_observations(session_factory, user_id)`;
- call `select_grade_model(readiness.observations, personalized_opt_in=flag)`;
- return the selection and readiness.

In `factory.py`:

- `compare_for_user(..., personalized_model=False)`: pass
  `grade_model=selection.model` to `compare_policies`, append `selection.warnings` to the
  result warnings, and attach `selection.to_dict()` to the returned view.
- `evaluate_policy_for_user(...)`: same for the chosen policy comparison.
- `optimize_for_user(...)`: pass `grade_model=selection.model` for **both** `greedy` and
  `monte_carlo`. Since ADR-0041 the greedy engine (`greedy_v2`) consumes the model; the old
  "greedy does not use a grade model" warning must be removed.

### 3. Response/provenance

- Add `grade_model: dict[str, object] | None` to `PolicyComparisonView`, `ExamPlanView`,
  `PolicyComparisonOut`, and `ExamPlanOut`.
- Include `selection.to_dict()` (mode, personalized, sufficient, model id/version,
  sufficiency, report, warnings). Never include user id or row content.
- When persisting an activated plan, stamp the app ADR 0187 provenance fields:
  `model_id`, `model_version`, `source`, `artifact_hash`, calibration label, `personalized`.
  Add the corresponding migration.

### 4. UI

In `apps/workbench/src/panels/examPlanner/PolicyComparisonSection.tsx`:

- Add a default-off checkbox: “Use my review history to personalize this comparison”.
- When off, show “Generic preset active” and a one-line explanation.
- When on and sufficient, show “Personalized model active” with model id/version.
- When on and small, show “Experimental: small sample” and the failed sufficiency counts from
  the response warnings; keep it opt-in, never silent.
- Pass the flag through `buildCompareRequest` and `buildPolicyPlanRequest`.
- Display the model info on any plan that carries it.

### 5. Stale app text

Update the app’s `REAL_FITTING_GATE`/readiness copy and any docs that still say the optimizer
refuses `source="real"`. The library now accepts it under ADR-0037; the correct statement is
“personalized fitting is opt-in and sample-gated”.

### 6. Pin

After the wiring and tests pass:

- set `FSRS_EXAM_OPTIMIZER_REF` to the library commit containing the loader and selection
  (`820a4e3` or later);
- update the app governance pin table and add a slice record;
- run the app’s scoped checks against the new pin.

Do not move the pin before the app consumes the new API.

## Acceptance tests for the app slice

- Flag absent/false → fallback model; response says `mode="fallback"` and
  `personalized_model_not_opted_in`.
- Flag true + sufficient sample → personalized model; no small-sample warning.
- Flag true + small sample → personalized model **and** `small_sample_opt_in` with failed
  counts; UI shows the experimental notice.
- Fit unavailable → fallback plus `personalized_model_unavailable`.
- Comparison and plan activation use the same model selection for the request.
- Persisted plan carries model id/version/source/artifact hash/label/personalized.
- Loader rejects wrong schema/source/personalized and post-reset rows.
- Existing app tests remain green, especially the read-only and no-write guarantees.

## Out of scope

- Cross-user pooling, FSRS transition fitting, and population claims.
- Time admission (ADR-0015), new-card allocation (ADR-0016).
- Changing the library’s default; it stays fallback.

## Amendment 2026-11-24 — greedy now consumes the grade model (ADR-0041)

The library replaced the deterministic-Good greedy engine in place with `greedy_v2`:

- `optimize_schedule(..., optimizer="greedy", grade_model=...)` now uses the model.
  Pass `selection.model` for both optimizers, and remove the old warning that greedy ignores
  personalization.
- New greedy results report `engine_id="greedy_v2"`,
  `estimate_kind="expected_gain_proxy"`, expected attempts in diagnostics, and the actual
  grade-model identity in `quality`/`run_id`.
- `CardMemoryState.last_rating` is an optional additive field. Populate it from the latest
  `review_logs.rating` for LEARNING/RELEARNING cards when available (latest `review_time` /
  `sequence`). Omission stays compatible; the library warns with the affected count and uses
  the grade model's Again-conditioned row.
- Re-pin only after the app passes the selection model to both engines and accepts the changed
  plan numbers. Historical `greedy_v1` plans and run IDs are not reproducible from this
  release.
