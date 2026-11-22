# CLAUDE.md — FSRS Exam Optimization Library

> **Agent entry point.** This file is the operating contract for any coding agent working on
> the independent FSRS exam-optimization library. Read this file, `docs/README.md`, and the
> linked specifications before making changes. The audit cited below is evidence to recheck,
> not a substitute for source inspection.

## Mission

Build a **standalone, replaceable, testable optimization library** that turns FSRS card
memory snapshots, review-history observations, and user-defined study constraints into
exam-oriented review decisions. The objective is to **maximize the expected number of
eligible cards recalled at the exam instant** under real limits on study days, attempts, and
time. The library also supports inverse workload planning, scenario comparison, optional
new-card allocation, and rolling-horizon replanning.

The first scheduling implementation is a **Monte Carlo rolling-horizon policy optimizer**.
Monte Carlo estimates uncertain outcomes; a separate policy-search algorithm decides actions.
Higher-level services call the same scheduling-engine interface repeatedly.

## Integration targets (fixed)

| Repository | Path | Verified commit |
|---|---|---|
| Application and data source | `D:\_Projects\fsrs_cards` | `master` @ `055f41a` |
| Authoritative FSRS-6 engine | `D:\_Projects\Kuremo\fsrs-full` | `master` @ `6c2670a` |

- `exam_revision` is **out of scope and superseded** by this library (ADR-0023). Never import,
  copy, or depend on it.
- Both siblings are **read-only**. Never modify them from this repository.
- Do not build against a generic or online FSRS-6; parity is measured against `fsrs_core` in
  the local `fsrs-full` checkout.

## Status and authority

- **Documentation phase; no implementation exists.** There is no package, test suite, or CI.
- The **22 Nov 2026 audit** reports `READY WITH LIMITATIONS`: FSRS-6 state and detailed logs
  are present; pure transitions and RSD exist; the conditional grade model, global
  attempt-cap simulator, optimizer, and rolling-horizon controller do not. The audited SQLite
  database was **0 bytes**, so personal sample sizes and fitted distributions are
  **unverified**.
- Paths in `docs/reference/audit-traceability.md` are *audit-reported*, not re-verified.
  Reconfirm against the checked-out siblings and tests before relying on them.
- User decisions supersede incidental examples. **Do not silently decide open product
  questions**; document and isolate a default behind config, with an ADR if material.
- Process authority: `docs/SDLC-GOVERNANCE.md`. Baseline audit:
  `docs/PROJECT-INITIALIZATION-REPORT.md`.

## Read order

1. `docs/product/PROJECT_BRIEF.md` — mission, requirements, exclusions, metrics.
2. `docs/architecture/01_ARCHITECTURE.md` — boundaries, adapters, flows, swappability.
3. `docs/architecture/02_CONTRACTS.md` — versioned DTOs, validation, typed errors.
4. `docs/architecture/03_DATA_MAPPING.md` — source-to-domain mapping and data-quality risks.
5. `docs/architecture/04_BEHAVIOR_AND_MEMORY.md` — FSRS transition, outcome/cost, uncertainty.
6. `docs/architecture/05_MONTE_CARLO_ENGINE.md` — event simulation, search, replanning.
7. `docs/architecture/06_ORCHESTRATION_AND_OBJECTIVES.md` — one engine, several questions.
8. `docs/architecture/07_SCENARIOS_AND_EXAMPLES.md` — the 25k/10-day benchmark.
9. `docs/architecture/08_VALIDATION.md` and `docs/testing.md` — acceptance criteria and gates.
10. `docs/architecture/09_INTEGRATION_AND_OPERATIONS.md` — persistence ownership, safety.
11. `docs/architecture/10_IMPLEMENTATION_PLAN.md` — phases 0–8.
12. `docs/decisions/README.md` — accepted decisions and open questions.
13. `docs/tasks/slice-roadmap.md` and `docs/tasks/ownership.md` — current work and ownership.
14. `docs/reference/audit-traceability.md` — audit paths and caveats.

## Non-negotiable architectural rules

1. **Standalone package and stable versioned API.** No dependency from the core library to
   application UI, HTTP routes, ORM models, SQLite, or `fsrs_cards` internals. The application
   owns extraction and persistence; adapters convert to neutral DTOs. Algorithm selection goes
   through `ScheduleOptimizer`; the memory port is injected.
2. **No duplicate FSRS implementation.** Use the existing pure FSRS-6 engine through an
   adapter; it is authoritative for S/D, state/step, elapsed-day handling, and next state.
3. **Read-only simulation.** Hypothetical reviews operate on immutable in-memory snapshots.
   No database writes, review logs, or normal daily claims from simulation. Only actual user
   reviews are persisted through the application's existing submission path.
4. **Hard realized budgets.** A budget of 500 attempts/day means *all attempted submissions*:
   NEW, REVIEW, LEARNING, RELEARNING, failures, repeats, manual attempts. Per-preset
   NEW/REVIEW claims are a separate policy. Track time separately when requested; all active
   limits apply simultaneously.
5. **Calendar and exam instant are explicit.** Study days use the user's timezone and
   day-start hour, including DST. Blackout days cannot contain reviews. `exam_at` is an
   absolute instant; no reviews at or after it. Example: 12 days, last 2 unavailable → 10
   allowed days as configured, not guessed.
6. **Objective is well-defined.** Main objective `E[Σ wᵢ·Rᵢ(T)]`, default `wᵢ=1`.
   `NO_EXTRA_REVIEWS` and `CONTINUE_STANDARD_POLICY` are distinct baselines; report which.
7. **Future grades are uncertain.** Four-grade probabilities are inferred or provisionally
   modeled from historic logs; they are not stored truth. Start with documented fallbacks when
   history is sparse. FSRS `R` is a retrieval estimate, not a proven causal effect.
8. **Count downstream consequences.** Sample outcomes, apply pure transitions, schedule
   learning/relearning steps, count their attempts, update state, and compare final expected
   exam recall across full rollouts—not only instantaneous `ΔR`.
9. **One active real card in the UI.** The planner may evaluate many hypothetical candidates;
   the application presents one active flashcard at a time. The optimizer never changes a card
   until an actual rating is submitted.
10. **Swappable engines.** Heuristic, Monte Carlo, and future engines return the same typed
    result. Orchestrators depend on the interface, not engine internals.
11. **Reproducible and auditable.** Save engine ID/version, FSRS parameter hashes, snapshot
    fingerprint, behavior-model ID, seed, scenario, and solver settings with results.
    Invalidate stale plans after relevant changes. Never claim global optimality.
12. **Conservative claims.** Distinguish expected gain, confidence intervals for simulation
    means, predictive variability, and uncalibrated model uncertainty. Do not equate flashcard
    recall with USMLE score or clinical accuracy.
13. **No mandatory schema migration for v0.** Preserve history; investigate real profile
    coverage first. Optional instrumentation is a later ADR.

## Required public capabilities

- `optimize_schedule(snapshot, scenario, *, engine_id, options) -> ScheduleResult`
- `compare_scenarios(snapshot, scenarios, *, engine_id, options) -> ScenarioComparison`
- `find_minimum_workload(snapshot, target, search_space, *, engine_id, options) -> WorkloadFrontier`
- `optimize_new_card_allocation(snapshot, new_card_pool, scenario, *, engine_id, options) -> AllocationResult`
- `rolling_replan(snapshot, scenario, progress, *, engine_id, options) -> ScheduleResult`

These are design-level names; finalize in an ADR before coding. Every method's contract,
baseline, provenance, and errors must be versioned. Missing new-card candidates or a missing
first-learning model returns `unsupported`/`insufficient_data`, never fabricated gains.

## Initial benchmark scenario (illustrative)

25,000 eligible cards; explicit exam instant 12 calendar days away; 10 study days with the
final two as blackouts; 500 actual attempts/day (nominal max 5,000); no new cards; equal
weights; standard FSRS preset. Compare no-extra-review, due policy, lowest-RSD, greedy
marginal gain per attempt, and Monte Carlo search. Report day-wise card IDs/order, planned
attempts with uncertainty, expected recall, baseline, delta, unselected cards, and warnings.

## Repository layout

```text
docs/product/        product brief and requirements
docs/architecture/   numbered technical design, diagrams
docs/decisions/      ADR register and individual records
docs/tasks/          slice roadmap, ownership, handoff, slice records
docs/contracts/      contract assets and illustrative examples
docs/reference/      historical audit and process playbook
src/                 (not created) library implementation
tests/               (not created) unit/contract/parity/property/statistical/integration
```

## Commands

No implementation or CI exists yet, so there are no build or test commands. When the package
is created, add the exact commands here and in `docs/testing.md`. Planned gate:

```powershell
uv sync
uv run ruff check .
uv run mypy src
uv run pytest tests/unit tests/contract -q
uv run pytest tests/parity -q
```

## Workflow for agents

- **Before edits:** inspect the actual source, sibling checkouts, tests, and ADRs. Summarize
  which documented assumptions still hold. Create a small proposed change list and acceptance
  criteria.
- **Per change:** implement the minimum independently testable vertical slice; write/extend
  tests first where practical; avoid unrelated refactors and new telemetry; keep default app
  behavior unchanged behind an explicit opt-in path.
- **After edits:** run targeted unit/parity/reproducibility tests, then integration tests;
  measure actual attempts and no-write guarantees; document exact commands, results, affected
  files, and gaps.
- **When uncertain:** label `[OPEN DECISION]` and present options; do not make unstated changes
  to daily claims, session `source_kind`, reset behavior, model-training policy, or retention.
- **When making claims:** distinguish `AUDIT REPORTED`, `VERIFIED CURRENT CODE`,
  `DESIGN DECISION`, and `UNVERIFIED`.

## Minimum acceptance gates

- Contract tests pass unchanged with two `ScheduleOptimizer` implementations.
- Pure engine parity with `fsrs_core` and study-day semantics.
- Zero writes from optimizing and simulating; unchanged input state.
- No simulated day exceeds attempt or time caps; no actions on blackout days or after exam.
- Relearning and new-card steps consume actual budget.
- Same seed, snapshot, model, engine, options → identical output within documented tolerance.
- Card IDs/order are valid and eligible; real feedback invalidates/replans correctly.
- Basic policies compared under controlled scenarios; no forced conclusion that MC wins.
- Real-history audit reports coverage/missingness before personalized statistical claims.

## Stop conditions

Stop and report rather than inventing a solution if: FSRS transitions cannot be reproduced;
there is no safe read-only snapshot path; a proposed live integration bypasses authoritative
review persistence; an essential DTO field cannot be mapped; non-available days are not
enforceable; or a scenario's new-card candidates are undefined.

## Change control

Accepted ADRs are historical; a correction is a new ADR. Update `docs/tasks/slice-roadmap.md`
at the end of every slice and record evidence in `docs/tasks/slices/`. Keep `docs/README.md`
and the ADR index complete. `CLAUDE.md` is budgeted at 200 lines.
