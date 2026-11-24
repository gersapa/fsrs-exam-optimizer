---
title: "Product brief — FSRS Exam Optimization Library"
status: "Approved (specification phase)"
date: "2026-11-22"
---

# Product brief — FSRS Exam Optimization Library

## Problem

When the collection contains far more cards than can be rehearsed before a fixed exam,
ordinary due-date scheduling and ranking by lowest `RSD` are not necessarily the best use of
the remaining study time. The user needs a rational allocation of limited attempts among
different cards and days, accounting for learning failures, repeated attempts, time costs,
and uncertain future review responses.

## Goal

Choose a sequence of eligible card-review actions and optional new learning to maximize
**model-predicted expected recall at a specified exam instant**, respecting all configured
calendar and workload constraints.

The library evaluates that objective under four first-class policies (ADR-0029):
`NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, and `FULLY_OPTIMIZED`. The primary
decision metric is `Δ_optimizer = E_D − E_B`, the incremental value of replacing ordinary FSRS
selection with optimization.

For eligible cards `I`, terminal time `T`, weights `w_i` (default 1), simulator state `X`,
and decision policy `π`:

`J(π) = E_π[Σ_{i∈I} w_i × R_i(T | X_T)]`.

- `R_i(T | X_T)` is the FSRS-6 probability of successful retrieval on the exam date,
  conditional on the simulated final card state.
- The outer expectation integrates uncertain grades, relearning paths, and other modeled
  stochastic outcomes.
- With `w_i = 1`, units are **expected cards recalled**; +0.10 for one card adds 0.10
  expected recalled cards, all else equal.
- The sum does not require independence between cards. Exam-style clinical performance is
  **not** directly modeled.

## Integration targets

- **Application and data source:** `D:\_Projects\fsrs_cards`.
- **FSRS-6 engine:** `D:\_Projects\Kuremo\fsrs-full` (`fsrs_core`), `master` @ `5e3910e`
  (0.4.1), re-pinned 2026-11-23 (ADR-0031).
- **Superseded:** `D:\_Projects\Kuremo\exam_revision`; this library replaces its deadline
  planning role. It is not a dependency.
- **Topology:** `fsrs_cards` uses `fsrs-full` directly and will use this library; this library
  also uses `fsrs-full`. That is a diamond, not a chain — see
  [`../architecture/11_DEPENDENCY_MAP.md`](../architecture/11_DEPENDENCY_MAP.md) and ADR-0028.

## Four user workflows

0. **Policy comparison:** evaluate `NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, and
   `FULLY_OPTIMIZED` on the same snapshot/calendar/caps/model; report all five differences and
   uncertainty, primary `E_D − E_B`.
1. **Forward scheduling:** given 10 allowed days × 500 attempts/day, return the best found
   day-by-day sequence, remaining capacity, forecast, and tradeoffs.
2. **Inverse workload:** for a user-defined benefit target (+X expected recalled cards or
   +Y%), find the lowest feasible repetition/time budget over a fixed calendar. Report an
   unattainable target explicitly.
3. **Scenario/frontier analysis:** compare alternatives (300 vs 500 attempts; 3 vs 5 hours;
   blackout changes; new-card allowance) and show diminishing marginal benefit.
4. **Rolling replanning:** after actual reviews change S, D, state, due, and remaining
   capacity, generate a new plan forward; never rewrite real history.

## Requirements

| ID | Requirement | Acceptance |
|---|---|---|
| REQ-API-001 | `optimize_schedule(snapshot, scenario, *, engine_id, options) -> ScheduleResult` | Contract test with two engines |
| REQ-API-002 | `compare_scenarios(snapshot, scenarios, *, engine_id, options) -> ScenarioComparison` | Paired, seeded comparison with intervals |
| REQ-API-003 | `find_minimum_workload(snapshot, target, search_space, *, engine_id, options) -> WorkloadFrontier` | Infeasible target returns typed status |
| REQ-API-004 | `optimize_new_card_allocation(...) -> AllocationResult` | Missing pool/model returns `unsupported`/`insufficient_data` |
| REQ-API-005 | `rolling_replan(snapshot, scenario, progress, *, policies, options) -> PolicyComparison` (ADR-0030) | Future-only changes; idempotent ledger; stale snapshot rejected |
| REQ-MEM-001 | FSRS-6 authority through `MemoryModel` adapter | Parity for all ratings/states vs `fsrs_core` |
| REQ-SIM-001 | Read-only event simulation | Zero writes; immutable inputs |
| REQ-BUD-001 | Hard all-attempt budgets (daily, total, optional time) | No simulated day exceeds any cap |
| REQ-CAL-001 | Study-day, blackout, DST, and exam-instant rules | No actions on blackout days or at/after exam |
| REQ-OBJ-001 | Objective and four explicit policies | All five comparisons; primary `E_D − E_B`; negative results reported |
| REQ-API-006 | `compare_policies(snapshot, scenario, policies, *, options) -> PolicyComparison` | Same snapshot/caps/model/seed policy for every policy |
| REQ-POL-001 | `NO_REVIEWS` deterministic projection | Equals no-intervening-review terminal recall |
| REQ-POL-002 | `REGULAR_FSRS` ordinary due-selection policy | Selection rules verified or deviations documented; all attempts counted |
| REQ-POL-003 | `FSRS_PLUS_OPTIMIZED` residual-capacity supplementation | Regular reviews are never displaced by default |
| REQ-POL-004 | `FULLY_OPTIMIZED` independent selection | May ignore due priority; respects the same hard constraints |
| REQ-BEH-001 | State-aware grade and relearning probabilities | Normalized distributions; documented fallback |
| REQ-REP-001 | Reproducibility and provenance | Same seed/config → identical output; provenance fields present |
| NFR-PERF-001 | 25k cards × 10 days within declared compute budget | Benchmark with runtime and memory |
| NFR-REL-001 | Determinism and bounded randomness | Property/reproducibility tests |
| NFR-SEC-001 | No card text, credentials, or telemetry | Snapshot schema review |
| NFR-DATA-001 | No source-data mutation | No-write test |

## Known gaps

| ID | Gap |
|---|---|
| G-001 | Four policies, five comparisons, orchestration, rolling replanning, schemas, compute profiles, and the fuzz preview are implemented (2026-11-23). The app's advisory integration and explicit optimizer session are committed; live plan-aware queue mode remains app-owned. Real-data calibration remains. |
| G-002 | Real-profile review coverage is measured read-only (APP-DATA-01: 193 reviews, 43 cards, 23 days; 195 at the SLICE-07B run). It meets the 50-observation minimum but is small and single-user. |
| G-003 | Synthetic, external-corpus, and real per-user calibration paths are implemented. The real fit is labelled `personalized_calibration` with a single-user/sample-size warning (ADR-0037); its held-out test set is only 39 observations, so no strong personal claim follows. Bounded Monte Carlo Policy D and the fallback grade model exist. |
| G-004 | Requirement IDs were backfilled on 2026-11-22; traceability to tests is partial. |
| G-005 | GATE-1B passed with limitations; no policy-superiority claim is established. CI covers the fast gate; no license is declared. |

## Classification of variables

| Category | Examples | Ownership |
|---|---|---|
| Fixed historical observations | grade, timestamp, pre/post S/D, elapsed days, logged attempts | `fsrs_cards` database |
| Current measured/estimated state | S, D, state, step, due, preset and parameter vector, RSD | Snapshot/adapters and `fsrs_core` |
| User controls | exam instant, available days, blackout days, caps, scope, new-card policy, objectives, targets | User/scenario |
| Optimizer choices | candidate card, next review time/day, repetitions, new cards, policy | Replaceable engine |
| Stochastic variables | review grades, additional relearning steps, review duration, future success | Behavior and cost models |
| Computed outcomes | schedule, expected recall, delta, workload frontier, uncertainty, warnings | Library |

## In scope

- Existing cards and their persisted FSRS memory state.
- Per-preset FSRS-6 weights and learning/relearning steps.
- Optional per-card/deck desired-retention resolution and calendar/day-boundary rules.
- Grade and relearning behavior estimated from existing individual review logs.
- Hard daily and total attempted-review caps; optional actual-time caps; non-study days.
- Baseline comparisons, expected gain per attempt, and full-horizon policy evaluation.
- Monte Carlo simulator with compatible alternative scheduling optimizers.
- Optional new cards **only** if the candidate pool, initial-state policy, and learning cost
  model are supplied.

## Excluded from v0

- Modifying FSRS-6 parameters or inventing a new forgetting curve.
- Writing reviews into `fsrs_cards` while simulating.
- Automatically scheduling a UI review mode or bypassing review-server checks.
- Guaranteeing global optimum, exam pass probability, clinical question accuracy, or
  measured causal effects.
- Training an RL policy as a prerequisite; RL is an alternative engine only.
- Requiring a DB migration before the read-only proof of concept.
- Any dependency on `exam_revision`.

## Expected vs actual

The optimization objective is **model-based**; review outcomes and exam performance are
uncertain. Display expected gains and calibration limits. "Optimized" means *best found by
the selected algorithm and its search budget*, not a mathematically certified optimum. Keep
expected value, predictive distribution, Monte Carlo standard error, and real-world
validation distinct.

## Success

The same public contract runs all four named policies and multiple scheduling engines; a stable
read-only workload can schedule 25k cards across a 10-day horizon; daily hard caps include
relearning; planned schedules remain feasible after simulated failures; the library reports all
five policy differences with the primary `E_D − E_B`; and integration leaves normal
`fsrs_cards` review behavior unchanged when optimizer mode is off.
