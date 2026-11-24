---
title: "ADR-0029 — Four-policy evaluation framework (FE DE ERRATAS 001)"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0029 — Four-policy evaluation framework

- **Status:** Accepted (owner amendment, FE DE ERRATAS 001, 2026-11-22)
- **Date:** 2026-11-22
- **Supersedes:** the two-baseline comparison wording in ADR-0011 and the "baseline clarity"
  section of `06_ORCHESTRATION_AND_OBJECTIVES.md`. ADR-0004 (objective) and ADR-0003 (FSRS
  authority) are unchanged.

## Context

The library's objective remains `E[Σ w_i R_i(T)]`. The previous specification compared an
optimized schedule mainly against "no extra reviews", and treated regular FSRS scheduling as an
optional second baseline. That framing answers "is studying better than not studying?" but not
the decision question the user actually faces:

> How much additional expected exam-day recall can be achieved, at what workload cost, by
> changing review-selection policy relative to the regular FSRS scheduler?

The four policies are materially different interventions and must be first-class, evaluated
under identical conditions.

## Decision

### Canonical policy identifiers

| ID | Name | Selection behavior | Evaluation |
|---|---|---|---|
| A | `NO_REVIEWS` | No review attempts during the preparation period; memory decays naturally | Deterministic no-review projection |
| B | `REGULAR_FSRS` | The application's ordinary FSRS scheduling and due-card selection, including backlogs, learning and relearning | Stochastic simulation |
| C | `FSRS_PLUS_OPTIMIZED` | Mandatory regular-FSRS reviews first; the optimizer may use only residual capacity, and may stop early | Stochastic simulation |
| D | `FULLY_OPTIMIZED` | The optimizer controls the whole budget, independent of ordinary due priority | Stochastic simulation; Monte Carlo is the initial engine |

Exact capitalizations are the contract. Policy A is never "continue the regular schedule".

### Required comparisons

With expected exam-day recall `E_A`, `E_B`, `E_C`, `E_D`:

| Comparison | Formula | Name |
|---|---|---|
| Regular FSRS vs none | `E_B − E_A` | `regular_vs_none` |
| Supplementation vs regular | `E_C − E_B` | `supplemental_vs_regular` |
| Full optimizer vs regular | `E_D − E_B` | `optimized_vs_regular` (primary) |
| Full optimizer vs none | `E_D − E_A` | `optimized_vs_none` |
| Full optimizer vs supplementation | `E_D − E_C` | `optimized_vs_supplemental` |

**Primary result: `Δ_optimizer = E_D − E_B`.** Relative improvements must name their
denominator (`E_B` unless explicitly stated). Negative differences are valid and must be
reported, not suppressed. Monte Carlo does not get a presumption of superiority.

### Fair comparison

Every policy comparison uses the same snapshot, preset parameters, eligible population, exam
instant, calendar, blackouts, daily/total attempt caps, optional time caps, new-card
assumptions, grade/relearning model, seed policy, and terminal-recall rule. Report both
capacity allowed and capacity used. Matched-workload comparisons must say whether they match
realized or expected workload. Paired evaluation and common random numbers are required where
events align; search seeds are separate from evaluation seeds.

### API and DTOs

```python
compare_policies(
    snapshot,
    scenario,
    policies=("NO_REVIEWS", "REGULAR_FSRS", "FSRS_PLUS_OPTIMIZED", "FULLY_OPTIMIZED"),
    *,
    options=None,
) -> PolicyComparison
```

`PolicyComparison` carries, per policy: `expected_exam_recall`, `attempts_used`, `time_used`,
optional `daily_schedule`, uncertainty, provenance, status, and warnings; plus the five
comparison values and their uncertainty. Names are reconciled into the versioned contracts in
[`02_CONTRACTS.md`](../architecture/02_CONTRACTS.md).

### Compatibility and naming migration

- `NO_EXTRA_REVIEWS` currently in code means Policy A. The canonical identifier is
  `NO_REVIEWS`; `NO_EXTRA_REVIEWS` and `no_extra_reviews` are accepted aliases in v0 and
  must not change meaning.
- `CONTINUE_STANDARD_POLICY` is the legacy label for Policy B. It is not a synonym for A and
  must not be silently substituted.
- Existing `optimize_schedule` remains the plan/dispatch API for Policy D; `no_extra_reviews`
  remains the Policy A evaluator. Adding `compare_policies` is additive.
- The greedy engine and the simulator are retained; the regular-FSRS policy is a new adapter,
  not a new memory engine.

## Architecture mapping

- **A:** existing `evaluate_no_extra_reviews` / `BaselineForecast`.
- **B:** a due-order policy adapter over the event simulator. It must reproduce the app's
  selection rules (due queue, backlog, learning/relearning) or explicitly document every
  deviation. Legacy per-preset limits must not be presented as the global attempt budget.
- **C:** a composite policy: regular-FSRS obligations first, then optimizer extras only from
  residual capacity. Reserving capacity requires a separately named configurable variant.
- **D:** the existing greedy engine is an initial D engine; Monte Carlo policy search remains
  SLICE-08. The `ScheduleOptimizer` interface is unchanged.
- One simulator and one memory model serve B, C, and D.

## Consequences

- Documentation, examples, benchmarks, tests, and roadmap use the four names consistently.
- The completed Gate 1 benchmark (A vs greedy) is **insufficient** under this amendment. A new
  four-policy benchmark (`GATE-1B`) is required; no cross-policy claim is valid until then.
- New slices `POLICY-01..04` precede the Monte Carlo comparison slice.
- Real-history calibration (SLICE-07) remains blocked by reset-safe data; all policies may use
  the same documented fallback model, labelled uncalibrated.
- Contract additions are additive; the schema version advances when the DTOs are implemented.

## Alternatives considered

- Keep two baselines and add C as a variant: rejected; it preserves the ambiguity the
  amendment corrects.
- Implement C by reserving capacity by default: rejected; it displaces mandatory reviews and
  changes the policy being measured.
- Compare at equal *card count* instead of equal workload: rejected; it would hide the
  workload cost that the user controls.
- Declare the optimizer superior by construction: rejected; D may lose to B or C.

## Correction (2026-11-23)

The "remains blocked by reset-safe data" clause is historical. The active profile is populated
and reset-safe, and **ADR-0037** enables real per-user calibration (SLICE-07B). GATE-1B and
all policy results remain synthetic; no policy-superiority claim follows from the calibration.
