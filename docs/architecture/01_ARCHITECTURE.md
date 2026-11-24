# 01 — Standalone architecture and module boundaries

## Architectural principle
**One application-facing library; one interchangeable scheduling-optimizer interface; multiple orchestration services.** Monte Carlo is the first engine, not the interface itself. The library holds planning logic and simulation components, but **does not own the app database or real review write path**.

```mermaid
flowchart LR
  U[User scenario: exam, days, caps, objective] --> A[fsrs_cards application + adapters]
  DB[(Existing cards, logs, presets, settings)] --> A
  A --> L[fsrs-exam-optimizer]
  A --> F[fsrs-full / fsrs_core]
  L --> F
  L --> E{{ScheduleOptimizer interface}}
  E --> MC[Monte Carlo rolling-horizon engine]
  E --> H[Greedy Policy-D prototype]
  E --> O[Future DP/search/RL engine]
  L --> P[Daily plan / frontier / forecasts]
  P --> UI[App planner and review UI]
  UI --> R[Real ReviewSubmissionService]
  R --> DB
  DB -->|fresh snapshot| A
```

The application and the optimizer both depend on `fsrs_core`; this is a diamond, not a chain.
The authoritative topology, version policy, and import rules are in
[`11_DEPENDENCY_MAP.md`](11_DEPENDENCY_MAP.md) and ADR-0028.

## Dependency direction
1. **App adapters** know FSRS Cards ORM, repositories, HTTP/UI, source names and settings. They generate neutral snapshots and translate results into app concepts.
2. **Library core** knows DTOs, protocols, scenarios, orchestration, metrics and errors. It must import neither the app nor an ORM.
3. **Memory-model port** defines pure `review`, `preview`, `retrievability_at`, elapsed/day rules and config; implementation wraps the existing Rust/Python `fsrs_core` or supplied pure functions. The library does not copy FSRS formulas.
4. **Behavior-model port** estimates grade probabilities (state-aware), relearning response probabilities, and optional duration distribution from serialized fitted artifacts.
5. **Scheduling-engine interface** receives immutable context, constraints and model ports and returns a solution. MC search, expected-value greedy, DP or learned policy can be swapped.
6. **Orchestrator** calls the selected engine for one schedule, many scenarios, inverse workload, new-card allocation, and rolling replanning.
7. **Main app** owns user auth, card content, DB, real review submission, plan persistence if desired, and interactive presentation of **exactly one active card**.
8. **Engine** (`fsrs-full`) is upstream of both the app and the optimizer. The app imports it directly for review submission, RSD, and forecasting; the optimizer imports it through adapters. Neither reimplements it.

## Four-policy evaluation layer (ADR-0029)

The comparison framework sits above the same memory model and simulator; it does not add a
second FSRS implementation.

| Policy | Implementation shape |
|---|---|
| `NO_REVIEWS` (A) | Deterministic terminal projection from the current snapshot; no simulator |
| `REGULAR_FSRS` (B) | Due/backlog selection adapter driven through the event simulator |
| `FSRS_PLUS_OPTIMIZED` (C) | Composite policy: mandatory B reviews first, optimizer extras from residual capacity |
| `FULLY_OPTIMIZED` (D) | Replaceable optimizer engine; a bounded Monte Carlo search over finite ranking variants (`gain`, `expected_gain`, `lowest_recall`, `lowest_stability`) replaces the greedy prototype in SLICE-08 |

`compare_policies` orchestrates all four from one immutable snapshot, scenario, grade model,
and seed policy, and reports `policy_results` plus the five differences. The primary metric is
`E_D − E_B`. Policy B must mirror the app's ordinary selection rules or document every
deviation; a due-order heuristic is not automatically an exact regular-FSRS reproduction.
Policy C must not displace mandatory B reviews in its default form.

## Proposed package layout (to be created during implementation)
```text
fsrs_exam_optimizer/
  __init__.py
  api.py                 # stable facade
  contracts/             # versioned DTOs, errors, validation
  ports/                 # ScheduleOptimizer, MemoryModel, GradeModel, CostModel
  domain/                # calendar, budgets, objective, snapshots
  policies/              # NO_REVIEWS evaluator, REGULAR_FSRS, FSRS_PLUS_OPTIMIZED
  behavior/              # fitting and calibrated model artifacts
  simulation/            # pure event loop, sampling, terminal reward
  optimizers/
    greedy.py            # reproducible expected-value Policy-D baseline
    monte_carlo.py       # v1 policy search
  orchestration/
    planning.py
    scenarios.py
    inverse_workload.py
    new_card_allocation.py
    replanning.py
  evaluation/            # policy evaluators, paired trials, backtests, metrics
  tests/
apps/fsrs_cards_adapters/ # app-owned, NOT imported from library
```
This is a proposed, not existing, file tree; actual repository placement needs an ADR.

## Flow 1: One-time offline plan
1. App authenticates and selects scope; exports card states, historical summaries/raw allowed logs, matching presets and StudyCalendar settings in chunks.
2. App builds snapshot/version fingerprint; library validates reference integrity and parameters.
3. Library calculates the `NO_REVIEWS` projection; behavior and cost models provide stochastic future outcomes for B, C, and D.
4. The selected engine or policy searches feasible actions and simulates sample paths, respecting all caps and blackout days.
5. Orchestrator returns per-policy results, all five comparisons, card recommendations by day and priority, marginal gains, costs, uncertainty, warnings, and run metadata.
6. App may persist a *plan* or show a preview; library does not persist the plan or submit reviews.

## Flow 2: One actual review and rolling replan
1. App displays exactly one recommended eligible card.
2. User submits actual rating through the authoritative normal review service.
3. App saves changed state and actual log atomically; records actual attempt/time use in optimizer ledger.
4. App supplies a refreshed snapshot + progress ledger and invokes `rolling_replan` on the **remaining**, not already elapsed, horizon.
5. Any stale planned action against an altered card is discarded; future days and unspent budgets are recalculated.
6. To keep UI responsive, an inexpensive current-priority surrogate may select the very next card while a longer full-horizon optimization happens explicitly/asynchronously in the application's job system. No background computation is required for the pure library contract.

## Port contracts (conceptual)
```python
class MemoryModel(Protocol):
    def review(self, card, rating, timestamp, preset, calendar) -> Transition: ...
    def preview(self, card, timestamp, preset, calendar) -> Mapping[Rating, Transition]: ...
    def retrievability_at(self, card, when, preset, calendar) -> float: ...

class GradeModel(Protocol):
    def probabilities(self, card, when, context) -> Mapping[Rating, float]: ...

class CostModel(Protocol):
    def draw_duration_seconds(self, card, grade, context, rng) -> float: ...

class ScheduleOptimizer(Protocol):
    def optimize(self, context: OptimizationContext) -> ScheduleResult: ...
```
Review cost in **attempts** is one per submitted rating, plus additional future attempts naturally generated by learning/relearning, not a fixed invented fractional token inside the event loop. Expected attempt costs are useful for heuristics.

**Verified reuse (2026-11-22, SLICE-00):** `fsrs_core` also provides a `PlanningMath` port
(`next_interval`, `retrievability_at`, `fuzz_bounds`), `SimulationProfile` defaults, and a
reference `R→Again` sampler. The library injects these as adapters rather than reimplementing
FSRS maths (see ADR-0024). The application has a read-only scoped forecast service
(`modules/simulation/service.py`) that is a proven no-write extraction precedent (ADR-0025).

## Swappability rules
- Version `Scenario`, `MemorySnapshot`, `OptimizationContext`, `ScheduleResult`; keep JSON-serializable semantics.
- Separate algorithm-specific `EngineOptions` from public objective, calendar and constraints.
- Engines can decline an unsupported feature with typed `UnsupportedCapability`, not silently ignore it.
- Same result fields and plan semantics for greedy and MC; rich diagnostics live in an optional `engine_diagnostics` extension.
- Policy identities (`NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, `FULLY_OPTIMIZED`) are part of the contract; orchestration selects policies by identifier and never branches on engine class.
- Verify swapping via contract tests and an engine registry/factory. Never make orchestration branch on class name.

## State, events and failure boundaries
- Snapshots are immutable, self-contained, and include hash of source revisions and algorithm/preset parameters.
- Only the main app persists cards or reviews. Optimizer state may be cached as ephemeral derived data with expiry/fingerprint.
- Attempt usage is **global per day** and includes every real or simulated rating; app preexisting per-preset NEW/REVIEW limits are a separate policy.
- Simulation and engine errors produce typed failures; app keeps ordinary review mode working.
- Plan might become stale after review, preset edit, new card, reset, suspension, tag/scope change, or changed availability.

## Diagrams
See [`diagrams/system_architecture.mmd`](diagrams/system_architecture.mmd) and [`diagrams/rolling_horizon_sequence.mmd`](diagrams/rolling_horizon_sequence.mmd) for editable representations; the Mermaid source now includes the four-policy layer (ADR-0029). [`../reference/architecture-infographic.png`](../reference/architecture-infographic.png) is the previously produced visual orientation, **predates FE DE ERRATAS 001, is not authoritative, and requires regeneration** before being presented as current.
