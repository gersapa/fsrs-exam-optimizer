---
title: "ADR-0019 — Model pooling, calibration, and defaults"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0019 — Model pooling, calibration, and defaults

- **Status:** Accepted (2026-11-23; Option 1 now, Option 2 deferred)
- **Proposal added:** 2026-11-23. The decision below is the owner's choice.

## Decision (2026-11-23)

**Option 1 now — keep the generic, explicitly uncalibrated fallback. Option 2 is left for
future review.**

- `ProfileGradeModel` remains the default. Every stochastic result carries the
  `uncalibrated_grade_model` warning; synthetic calibration stays labelled synthetic and
  `personalized=False`; `fit_grade_model(source="real")` keeps refusing.
- No personalized or high-yield calibration claim is authorized.
- Per-user fitting (Option 2) is deferred until the reset/sequence defect is fixed, a populated
  read-only database exists, and a coverage report is available; it would still require the
  minimum-sample and metric decisions below. Pooled or opt-in cross-user pooling (Options 3/4)
  is not approved and would need explicit governance.

## Context

The library currently provides:

- `ProfileGradeModel`, a generic fallback based on the app/engine profile, explicitly
  uncalibrated;
- a synthetic calibration pipeline (`calibrate_grade_model`) that validates the mechanics but
  refuses to claim personal calibration;
- no real fitted model.

The audit database was 0 bytes, and F-01 (reset/sequence collision) makes post-reset history
unsafe for fitting. Any real calibration decision therefore needs both a data fix and a
read-only coverage report.

## Decision needed

1. Whether fitting is per-user only, a pooled/global prior, or opt-in pooled.
2. The minimum sample size and coverage required before a personalized claim.
3. The fallback when data is sparse or missing.
4. Which calibration metrics are reported (log loss, Brier, reliability bins) and how they are
   separated from simulation error.
5. Privacy and governance for any cross-user pooling.

## Options

### Option 1 — No real fit in v0 (current)

Use the documented fallback and synthetic calibration only; label every result as
uncalibrated.

- No personal-data risk; no unsupported statistical claim.
- Policy comparisons remain model-dependent and cannot be called personalized.

### Option 2 — Per-user fit with a minimum sample

Fit only when a user has enough chronological, reset-safe observations; otherwise use the
fallback.

- Avoids cross-user pooling; simplest governance.
- Many users may never reach the threshold; results are sparse.

### Option 3 — Pooled/global prior with per-user shrinkage

Fit a global prior from consented/covered data and shrink each user toward it when their own
history is small.

- Better coverage and stability; more complex governance and provenance.
- Requires explicit pooling consent, data boundaries, and out-of-distribution reporting.

### Option 4 — Opt-in pooled model

Default to the fallback; users explicitly opt into pooled calibration.

- Strong user control; lower coverage.
- Needs UI, consent, and revocation semantics outside the library.

## Recommendation (proposal, not accepted)

Keep **Option 1** until F-01 is fixed and a read-only coverage report exists. When data is
available, start with **Option 2** (per-user, reset-safe, minimum sample) and add pooled
shrinkage only with explicit governance. Never present the fallback or synthetic model as
personal calibration.

## Evaluation

| Criterion | No fit | Per-user | Pooled prior | Opt-in pooled |
|---|---|---|---|---|
| Personal-data risk | None | Low | Medium/High | Low |
| Coverage with sparse data | N/A | Low | High | Medium |
| Statistical claim strength | None | Conditional | Conditional | Conditional |
| Implementation cost | None | Medium | High | High |

## Decision questions for the owner

1. What minimum observations and coverage are required?
2. Is any cross-user pooling allowed, and under what consent/governance?
3. What is the default when data is sparse?
4. Which calibration metrics and bins are release requirements?
5. How is calibration separated from simulation and model uncertainty?
6. Who owns the read-only coverage report and its refresh cadence?

## Library implications

No change while Option 1 is in force: `ProfileGradeModel` remains the disclosed fallback and
`calibrate_grade_model` remains synthetic-only. Options 2–4 would add a fitted-model artifact,
sample-size gating, provenance, and calibration reporting; the four-policy comparison must use
the same model for every policy.

## Consequences of leaving this open

Real personalized claims remain unavailable; synthetic and fallback results must be labeled
accordingly.

## Correction (2026-11-23)

The deferral conditions are gone: F-01 is fixed app-side, and the active app profile is
populated and reset-safe (APP-DATA-01). **ADR-0037** adopts Option 2 for this user (per-user,
reset-safe, minimum sample) and enables `source="real"` with the `personalized_calibration`
label. Pooling (Options 3 and 4) remains rejected. This record stays historical; ADR-0037 is
the current authority for per-user fitting.
