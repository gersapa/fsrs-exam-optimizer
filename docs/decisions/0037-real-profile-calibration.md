---
title: "ADR-0037 — Real per-user fsrs_cards behavior calibration"
status: "Accepted"
date: "2026-11-23"
---

# ADR-0037 — Real per-user `fsrs_cards` behavior calibration

- **Status:** Accepted (2026-11-23)
- **Context:** ADR-0019 (per-user calibration deferred), ADR-0036 (labelled external Anki
  corpus), APP-DATA-01 (active app profile populated and reset-safe), ANKI-01/ANKI-02 (external
  path).
- **Decision owner:** user. The owner explicitly approved real per-user calibration in the
  current conversation on 2026-11-23.
- **Supersedes:** the ADR-0019 clause that keeps `fit_grade_model(source="real")` refusing and
  that withholds a personalized claim. ADR-0019's Option 2 (per-user, reset-safe, minimum
  sample) is now adopted for this user. Everything else in ADR-0019 and ADR-0036 stands.

## Context

Earlier records deferred real fitting because the audited database was empty and because F-01
(reset/sequence collision) made post-reset history unsafe. Both blockers are gone:

- F-01 is fixed app-side; the library enforces canonical ordering and reset-episode exclusion
  by default (`sort_observations`, `split_reset_episodes`, `exclude_post_reset=True`).
- APP-DATA-01 found the **active** backend database at
  `D:\_Projects\fsrs_cards\apps\api\data\library.sqlite`. It is populated with reset-safe,
  same-user review history and meets the calibration minimum (193 observations at that
  snapshot; 195 when this decision's calibration ran).

The library already had `CalibrationLabel.PERSONALIZED` and accepted `source="real"` in the
report contract and JSON Schema, but `fit_grade_model`/`calibrate_grade_model` refused it and
every report was labelled synthetic or external. The remaining blocker was a product decision,
not missing data.

## Decision

Enable **real per-user behavior calibration** under explicit, narrow conditions.

- **Scope:** only this user's reset-safe `fsrs_cards` history, read read-only. No cross-user
  pooling, no globals fitted from other users, and no mixing with the external Anki corpus.
- `fit_grade_model(source="real")` and `calibrate_grade_model(source="real")` are enabled and
  label the fit `personalized_calibration` with `personalized=True`.
- The report carries the mandatory warning
  `real_profile_calibration: fitted on this user's reset-safe fsrs_cards history; single-user
  and sample-size limited.` It keeps the `label_declared` provenance warning, the
  `reliability_bins` warning, and the existing reset-boundary warning.
- F-10 reset-episode exclusion stays on by default (`exclude_post_reset=True`); the exploratory
  opt-out is unchanged.
- Synthetic and external paths keep their own labels and `personalized=False`; they are not
  relabelled and the real path does not change their behavior.
- A read-only reader (`scripts/app_observations_lib.py`) and CLI (`scripts/app_calibrate.py`)
  map `review_logs` to `ReviewObservation` and emit **aggregate metrics only**.
- The fit is **never** presented as population-level, cross-user, or as FSRS transition
  (stability/difficulty/retention-curve) calibration. It is a state/step grade-frequency
  behavior model for this user. The minimum sample remains 50 observations, and the
  sample-size/single-user warning must accompany any use.

## Alternatives considered

1. **Keep refusing real fitting (ADR-0019 Option 1).** Rejected: the data now exists, is
   reset-safe, and the owner approved the narrow per-user fit. Refusing would leave the
   library's own user without the calibration its history supports.
2. **Pooled/global prior with per-user shrinkage (ADR-0019 Option 3).** Rejected for now:
   requires cross-user consent, data boundaries, and out-of-distribution reporting that do not
   exist. No pooling is approved.
3. **Opt-in pooled model (ADR-0019 Option 4).** Rejected for now: needs UI, consent, and
   revocation semantics outside the library.
4. **External-Anki-only calibration (ADR-0036).** Not a substitute: Anki is a different
   scheduler history and is explicitly not `fsrs_cards` personalization.
5. **Real fitting without a personalized label.** Rejected: it would hide that the fit is
   single-user and sample-size limited.

## Consequences

- The library gains an enabled `real` source/label. `personalized=True` now occurs **only** for
  `source="real"`; synthetic and external reports remain `personalized=False`.
- The fit inherits the small-sample caveat: 195 observations across 43 cards over ~23 days is
  enough to exercise the pipeline and produce held-out metrics, not enough for a strong
  personal claim. Policy comparisons that consume the fitted model must carry that limitation.
- Only this user's own reset-safe history is read. The database is opened with `mode=ro`; the
  scripts never write to the app database. Reports contain no observation rows, card IDs, note
  text, tags, deck names, or personal fields.
- The authoritative FSRS engine (`fsrs-full`) and FSRS transitions are untouched; this ADR
  changes only the behavior-model calibration label and enablement.
- New tests cover the real label/warnings/metrics, the app-DB reader with a synthetic
  app-schema fixture, and the removed refusal.
- If the data later grows or the user requests a stronger claim, a new ADR must record the
  revised minimum-sample and evaluation rules. This ADR does not authorize a population model.

## Evidence

- [`../tasks/slices/2026-11-23-SLICE-07B-real-calibration.md`](../tasks/slices/2026-11-23-SLICE-07B-real-calibration.md)
- APP-DATA-01, ANKI-01/ANKI-02, ADR-0019, ADR-0036.
