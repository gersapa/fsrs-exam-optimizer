---
title: "SLICE-06 — Stochastic event simulator"
summary: "Policy-driven event loop with sampled grades, learning/relearning obligations, cap and blackout invariants, and property tests."
status: "Complete"
date: "2026-11-22"
---

# SLICE-06 — Stochastic event simulator

- **Date:** 2026-11-22
- **Objective:** Simulate a policy forward under sampled grades, applying real FSRS transitions,
  counting every attempt, and enforcing allowed days, blackouts, and hard caps.
- **Requirement IDs / ADRs:** REQ-SIM-001, REQ-CAL-001; ADR-0002, ADR-0005, ADR-0006,
  ADR-0024.
- **Workstream / owned paths:** library core — `ports/{grades,policy}.py`,
  `adapters/grade_model.py`, `simulation/`, `contracts/models.py`, tests.
- **In scope:** one-path event simulator, fallback grade model, policy port, forced-path and
  property invariants. Out of scope: Monte Carlo policy search, calibrated behavior model,
  time caps, new cards.

## Components

- **`GradeModel` port:** state-aware probability of all four ratings, with an optional previous
  rating for learning-step rows.
- **`Policy` port:** `choose(PolicyContext) -> card_id | None`, with explicit remaining daily
  and total capacity.
- **`ProfileGradeModel` adapter:** generic fallback from `fsrs 6.6.2`'s simulation profile
  (`SimulationProfile` defaults in `fsrs-full` 0.4.0). REVIEW uses
  `P(Again) = 1 − R` and splits the recall mass across Hard/Good/Easy; NEW uses first-rating
  probabilities; LEARNING/RELEARNING use step-transition rows by previous rating. It is
  explicitly **uncalibrated**.
- **`EventSimulator`:** per allowed study day, submits overdue learning/relearning obligations
  first, then policy-selected extra reviews at the day-start instant, then same-day obligations
  in due order. A new obligation is pushed at the engine's `due_at`. Obligations that fall on
  a blackout or exhausted cap are deferred to the next allowed day. Every attempt samples one
  grade, consumes one attempt, and applies the authoritative transition.
- **`SimulationResult`:** terminal weighted/unweighted recall, per-card recall, attempts by
  day, grade counts, unlearned and incomplete-learning counts, seed, policy id, grade-model and
  memory-model provenance, deterministic `run_id`, warnings.

Unsupported requests are refused, not ignored: new-card introduction and time caps raise
`UnsupportedCapability`; unknown policy card IDs raise `InvalidScenario`. A policy attempting
to select a NEW card is refused by eligibility, so NEW cards are never introduced.

## Tests

Forced paths (`tests/unit/test_simulator.py`):

- No policy reproduces the no-extra-review baseline exactly.
- Always-Good learning card: policy selects once, simulator completes the second step via a
  same-day obligation; two attempts and terminal recall match a manual two-transition advance.
- Always-Again REVIEW card: repeated relearning obligations respect a 2/day, 3-total budget,
  count three attempts, and leave the card incomplete at the exam.
- A 25-hour learning step due on a blackout day is deferred to the next allowed day; no attempt
  occurs on the blackout.
- Same seed reproduces the full result; a different seed changes the run id.
- NEW cards are never introduced; unknown card IDs, time caps, and new-card policies are
  rejected with typed errors.
- Zero capacity yields zero attempts.

Grade-model tests pin the fallback formulas to the engine's `SimulationProfile` defaults.

Property tests (`tests/property/`, Hypothesis, 20 examples):

- Across random daily/total caps, blackout subsets, card orders, and seeds: total attempts equal
  the sum by day and the sum of grade counts; total never exceeds the total cap; daily counts
  never exceed the daily cap; every attempt day is allowed, non-blackout, and before the exam;
  terminal recalls stay in `[0, 1]`; the snapshot fingerprint is unchanged; and replaying with
  the same seed is byte-identical.

## Commands executed and actual results

```powershell
uv run ruff check .
# All checks passed!

uv run mypy src
# Success: no issues found in 26 source files

uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property
# 342 passed

uv run pytest tests/performance -m slow
# 2 passed
```

Per layer: unit 90, contract 22, parity 222, architecture 3, integration 4, property 1,
performance 2.

## Known limitations / unverified assumptions

- The grade model is the generic `fsrs 6.6.2` profile, not a fit to this user's history. Results
  carry the `uncalibrated_grade_model` warning.
- One sampled path is a realization, not an expected value, confidence interval, or policy
  comparison; those require SLICE-08 Monte Carlo aggregation.
- Time budgets and new-card introduction are refused. Duration and first-learning models do
  not exist.
- The property suite is small (20 examples per strategy); it is not a proof.
- Real-data calibration (SLICE-07) still needs a populated, reset-safe history; the application
  database remains reported as empty and F-01 is unresolved.

## Status

**Complete.** G2 (caps and learning/relearning forced paths) passes for supported capabilities.
Monte Carlo policy search remains SLICE-08.
