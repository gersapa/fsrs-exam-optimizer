---
title: "ADR-0039 — Explicit personalization opt-in and sufficiency guardrail"
status: "Accepted"
date: "2026-11-23"
---

# ADR-0039 — Explicit personalization opt-in and sufficiency guardrail

- **Status:** Accepted (2026-11-23)
- **Context:** ADR-0037 (real per-user calibration), ADR-0036 (external corpus),
  `ProfileGradeModel` (generic preset), REAL-SENSITIVITY-01.
- **Decision owner:** user; explicit opt-in and small-collection notice requested on
  2026-11-23.

## Context

A new collection has no usable review history. The optimizer must start from the generic
`ProfileGradeModel`, which reproduces the `fsrs 6.6.2` `SimulatorConfig` defaults copied into
`fsrs-full` (`DEFAULT_FIRST_RATING_PROB`, `DEFAULT_REVIEW_RATING_PROB`, and the
learning/relearning transition matrices). Those defaults are a typical Anki learner profile,
not this user's data. The model is registered as `model_id="fsrs_profile_defaults"` with
version `fsrs-6.6.2 defaults via fsrs-full <version>`, and now also carries
`label=CalibrationLabel.FALLBACK`, `personalized=False`, and `calibrated=False`.

Real per-user calibration is available (ADR-0037), but enabling it silently would be wrong:
the current sample is small and the sensitivity check shows the model choice can materially
change the apparent optimizer gain. Personalization must be an explicit user choice, and the
user must see when the sample is below a conservative guardrail.

## Decision

1. **Default is the generic preset.** `select_grade_model(..., personalized_opt_in=False)`
   returns `ProfileGradeModel` and a `personalized_model_not_opted_in` warning, regardless of
   sample size.
2. **Personalization is opt-in.** `personalized_opt_in=True` fits the real per-user model. If
   the sample is below the sufficiency guardrail, the fit is still returned (the user chose
   it) with a `small_sample_opt_in` warning naming every failed count. If fitting is
   impossible, the fallback is returned with `personalized_model_unavailable`.
3. **Sufficiency guardrail defaults** are 300 eligible observations, 60 test observations,
   30 per rating, and 50 per state, after the F-10 reset-episode exclusion. These are
   product-safety thresholds, configurable at the call site, not a statistical proof.
4. **`assess_calibration_sufficiency` reports counts and reasons.** Sufficiency is evidence
   for the disclosure; held-out log loss/Brier, their uncertainty, and a learning curve
   remain the actual evidence.
5. **The caller must surface the selection.** `GradeModelSelection.to_dict()` carries mode,
   personalized flag, model id/version, sufficiency, calibration report, and warnings. The
   app must show that the generic preset is active, or that the experimental personalized
   model is active and why it is considered small.

## How sufficiency is judged

- Total eligible observations and a held-out test split large enough to estimate metrics.
- Coverage of every rating (Again/Hard/Good/Easy) and every state
  (NEW/LEARNING/REVIEW/RELEARNING), because the model is state/step-stratified and rare
  classes otherwise dominate the tails.
- Held-out performance versus the fallback on the same chronological test split, with
  uncertainty.
- A learning curve: fit on growing prefixes and stop when the metric plateaus within a
  pre-declared tolerance. A fixed count is only a gate, never proof.

The current 195-observation profile fails the default guardrail: 200 observations short of
300, 21 short of the test minimum, Hard has 2 observations versus 30, and NEW/LEARNING/
RELEARNING are below 50. It is therefore an experimental opt-in, not a default.

## Consequences

- The app must send an explicit `personalized_model` request flag and display the selection
  info; the comparison endpoint defaults to the fallback.
- The sensitivity runner remains the way to compare fallback and fitted models side by side.
- Thresholds can be revised only with new evidence and a dated record; do not lower them to
  make personalization look sufficient.
- No cross-user pooling, FSRS transition fitting, or population claim is introduced.
