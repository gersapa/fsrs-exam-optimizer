---
title: "ADR-0024 — Reuse fsrs_core behavior and planning primitives"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0024 — Reuse `fsrs_core` behavior and planning primitives

- **Status:** Accepted (owner approval, 2026-11-22)
- **Date:** 2026-11-22

## Context

SLICE-00 verified that `fsrs-full` already exposes:

- `SimulationProfile` with default first/review rating probabilities, learning and relearning
  step-transition matrices, and deterministic state-rating costs;
- `RustSimulationEngine.extract_profile(logs, day_cutoff, smooth)`, not yet wired in the app;
- `ForecastService._choose_rating`, a reference `R→Again` sampler;
- `PlanningMath` (`next_interval`, `retrievability_at`, `fuzz_bounds`).

Reimplementing these would duplicate validated behavior and risks parity drift.

## Decision (proposed)

The library wraps and reuses these primitives behind its own `GradeModel`, `CostModel`, and
`PlanningMath` ports. It does not copy the formulas. Defaults are attributed to `fsrs 6.6.2`
and the pinned `fsrs-full` commit.

## Consequences

- Behavior-model tests compare against the sibling implementation.
- `extract_profile` remains unwired in the application; the library may accept a serialized
  profile artifact but must not require one.
- Time costs remain deterministic until a duration distribution is fitted.
