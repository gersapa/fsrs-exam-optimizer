---
title: "00 — Architectural invariants and agent operating rules"
summary: "Canonical, always-on rules externalized from CLAUDE.md: invariants, capabilities, acceptance gates, stop conditions, and routing."
status: "Active"
date: "2026-11-22"
---

# 00 — Architectural invariants and agent operating rules

This is the canonical detail behind `CLAUDE.md`. `CLAUDE.md` states the headline rules and
links here; this file states the full rule, its rationale, and where the deeper specification
lives. Nothing in this file is optional.

## 1. Non-negotiable architectural invariants

### INV-1 — Standalone package and stable versioned API
No dependency from the core library to application UI, HTTP routes, ORM models, SQLite, or
`fsrs_cards` internals. The application owns extraction and persistence; adapters convert to
the library's neutral DTOs. Algorithm selection goes through `ScheduleOptimizer`; the memory
port is injected.
**Detail:** [01_ARCHITECTURE.md](01_ARCHITECTURE.md), ADR-0001.

### INV-2 — No duplicate FSRS implementation
Use the existing pure FSRS-6 engine through an adapter. It is authoritative for S/D,
state/step, elapsed-day handling, and next memory state. Do not invent a competing learning
curve. Parity is measured against `fsrs_core` in `D:\_Projects\Kuremo\fsrs-full`.
**Detail:** ADR-0003, [03_DATA_MAPPING.md](03_DATA_MAPPING.md), [04_BEHAVIOR_AND_MEMORY.md](04_BEHAVIOR_AND_MEMORY.md).

### INV-3 — Read-only simulation
Hypothetical reviews operate on immutable/in-memory snapshots. No database writes, review
logs, or normal daily claims from simulations. Only actual user reviews are persisted, using
the application's existing review-submission path.
**Detail:** ADR-0005, [09_INTEGRATION_AND_OPERATIONS.md](09_INTEGRATION_AND_OPERATIONS.md).

### INV-4 — Hard realized budgets
A budget of 500 attempts/day means *all attempted submissions*: initial NEW, REVIEW,
LEARNING and RELEARNING attempts, failures, repeats, and manual optimization-mode attempts.
Per-preset NEW/REVIEW claims are a separate application policy. Track time separately when
requested; all active limits apply simultaneously.
**Detail:** ADR-0006, [02_CONTRACTS.md](02_CONTRACTS.md), [05_MONTE_CARLO_ENGINE.md](05_MONTE_CARLO_ENGINE.md).

### INV-5 — Calendar and exam instant are explicit
Study days use the user's timezone and day-start hour, including DST. Blackout days cannot
contain reviews. `exam_at` is an absolute instant; no reviews at or after it. Example: 12
days to the exam with the last 2 unavailable yields 10 allowed days, as configured, not
guessed.
**Detail:** [02_CONTRACTS.md](02_CONTRACTS.md), [07_SCENARIOS_AND_EXAMPLES.md](07_SCENARIOS_AND_EXAMPLES.md).

### INV-6 — Objective and four-policy comparison
Main objective: `E[sum_i w_i * R_i(T)]`; default weights `w_i = 1`. Evaluate four named
policies under equivalent conditions: `NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`,
`FULLY_OPTIMIZED`. The primary metric is `E_D − E_B` (full optimization versus regular FSRS);
also report `E_B − E_A`, `E_C − E_B`, `E_D − E_A`, and `E_D − E_C`. `NO_REVIEWS` must never
mean "continue the regular schedule". `NO_EXTRA_REVIEWS` is a legacy alias of `NO_REVIEWS`;
`CONTINUE_STANDARD_POLICY` is the legacy label for `REGULAR_FSRS`.
**Detail:** ADR-0004, ADR-0011 (superseded in part), ADR-0029,
[06_ORCHESTRATION_AND_OBJECTIVES.md](06_ORCHESTRATION_AND_OBJECTIVES.md).

### INV-7 — Future grades are uncertain
Four-grade probabilities are inferred or provisionally modeled from historic logs; they are
not stored as truth. Start with documented fallbacks when history is sparse. FSRS `R` is a
retrieval estimate, not a proven causal effect of a review.
**Detail:** [04_BEHAVIOR_AND_MEMORY.md](04_BEHAVIOR_AND_MEMORY.md), ADR-0019.

### INV-8 — Count future downstream consequences
Sample review outcomes; apply FSRS pure transitions; schedule relearning/learning steps and
count their attempts; update memory states; compare final expected exam recall across full
rollouts, not only instantaneous `ΔR`.
**Detail:** [05_MONTE_CARLO_ENGINE.md](05_MONTE_CARLO_ENGINE.md).

### INV-9 — One active real card in the UI
The planner may compute many hypothetical candidates in parallel, but real review
presentation remains one active flashcard at a time. The optimizer never changes a card until
an actual rating is submitted.
**Detail:** [09_INTEGRATION_AND_OPERATIONS.md](09_INTEGRATION_AND_OPERATIONS.md).

### INV-10 — Swappable optimization engines
Heuristic, Monte Carlo, and future search/RL implementations return the same typed result.
Orchestrators for workload minimization, comparison, and new-card allocation depend on the
interface, not engine internals.
**Detail:** ADR-0002, [01_ARCHITECTURE.md](01_ARCHITECTURE.md), [06_ORCHESTRATION_AND_OBJECTIVES.md](06_ORCHESTRATION_AND_OBJECTIVES.md).

### INV-11 — Reproducible and auditable
Save the policy identifier, engine ID/version, FSRS parameter hashes, snapshot fingerprint, behavior-model ID, seed(s), scenario, and solver settings with results. Record whether a comparison used paired/common random numbers and which seeds were search versus evaluation. Invalidate stale plans after relevant card or config changes. Never claim global mathematical optimality from finite Monte Carlo search.
**Detail:** [02_CONTRACTS.md](02_CONTRACTS.md), [08_VALIDATION.md](08_VALIDATION.md), ADR-0018, ADR-0029.

### INV-12 — Conservative claims
Forecasts are model-based. Distinguish expected gain, confidence intervals for simulation
means, predictive variability, and uncalibrated model uncertainty. Do not equate flashcard
recall with USMLE score or clinical vignette accuracy.
**Detail:** [08_VALIDATION.md](08_VALIDATION.md), ADR-0020.

### INV-13 — No mandatory schema migration for v0
The source audit suggests existing data suffices for a prototype; preserve history and
investigate real profile coverage first. Optional event/mode instrumentation is a later ADR.
**Detail:** ADR-0010, [03_DATA_MAPPING.md](03_DATA_MAPPING.md).

## 2. Integration boundary

| Repository | Path | Verified commit | Role |
|---|---|---|---|
| Application and data source | `D:\_Projects\fsrs_cards` | `master` @ `915acdb` (source pin `7673faf`, ADR-0035; optimizer ref `8ac6ed0`, ADR-0040; advisory integration, advisory mode, explicit optimizer session, opt-in model, persisted provenance, and reset-safe sequences committed; schema 52, Alembic `0054_exam_grade_models`) | Owns DB, review persistence, adapters, UI |
| FSRS-6 engine | `D:\_Projects\Kuremo\fsrs-full` | repo `master` @ `418708b`; engine pin `5e3910e` (0.4.1) | Authoritative `fsrs_core` transitions |

- `exam_revision` is out of scope and superseded (ADR-0023).
- Both siblings are read-only. Never modify them from this repository.
- Do not integrate against a generic or online FSRS-6.

The relationship is a **diamond**, not a chain (ADR-0028):

```text
fsrs_cards ──► fsrs-exam-optimizer ──► fsrs-full (fsrs_core)
     └──────────────────────────────────►
```

- The app imports `fsrs_core` directly for review submission, RSD, and forecasting; the
  optimizer imports it through adapters.
- One `fsrs-full` distribution per environment; never two versions of the native extension.
- The optimizer declares `fsrs-full>=0.4.1,<0.5`; the app lockfile must resolve inside it.
- The app injects its shared `RustFsrsEngine` into the optimizer; the optimizer's public API
  exposes neutral DTOs only.
- Full rules: [`11_DEPENDENCY_MAP.md`](11_DEPENDENCY_MAP.md).

## 3. Required public capabilities

Design-level names; policy identifiers and the comparison contract are fixed by ADR-0029, and
the remaining service names are finalized before coding. Contracts, policies, provenance, and
errors are versioned.

```python
optimize_schedule(snapshot, scenario, *, engine_id, options) -> ScheduleResult
compare_policies(snapshot, scenario, policies, *, options) -> PolicyComparison
compare_scenarios(snapshot, scenarios, *, engine_id, options) -> ScenarioComparison
find_minimum_workload(snapshot, target, search_space, *, engine_id, options) -> WorkloadFrontier
optimize_new_card_allocation(snapshot, new_card_pool, scenario, *, engine_id, options) -> AllocationResult
rolling_replan(snapshot, scenario, progress, *, policies, options) -> PolicyComparison
```

A new-card allocation request with no candidate pool or first-learning model must return
`unsupported`/`insufficient_data`, never fabricate card gains.
**Detail:** [02_CONTRACTS.md](02_CONTRACTS.md), [06_ORCHESTRATION_AND_OBJECTIVES.md](06_ORCHESTRATION_AND_OBJECTIVES.md).

## 4. Initial benchmark scenario

25,000 eligible cards; explicit exam instant 12 calendar days away; 10 study days with the
final two as blackouts; 500 actual attempts/day (nominal max 5,000); no new cards; equal
weights; standard FSRS preset; one shared grade model. Compare `NO_REVIEWS`, `REGULAR_FSRS`,
`FSRS_PLUS_OPTIMIZED`, and `FULLY_OPTIMIZED`, plus lowest-RSD and greedy heuristics where
useful. Report all five policy differences, primary `E_D − E_B`, day plans, attempts used versus
allowed, uncertainty, and warnings.
**Detail:** [07_SCENARIOS_AND_EXAMPLES.md](07_SCENARIOS_AND_EXAMPLES.md), ADR-0029.

## 5. Minimum acceptance gates

- Contract tests pass unchanged with two different `ScheduleOptimizer` implementations.
- Pure engine parity with the actual application's FSRS-6 and study-day semantics.
- Zero writes from optimizing and simulating; unchanged input state.
- No simulated day exceeds attempt or time caps; no actions on blackout days; no reviews
  after the exam.
- Relearning and new-card steps consume actual budget.
- Same seed, snapshot, model, engine, and options produce identical output (within documented
  platform tolerance).
- Card IDs/order are valid and eligible; real feedback invalidates/replans correctly.
- Basic policies are compared under controlled scenarios; all four named policies share one
  contract and identical conditions; report all five differences including negatives.
- No forced conclusion that Monte Carlo wins; `FULLY_OPTIMIZED` may lose to `REGULAR_FSRS`.
- Real-history audit reports coverage/missingness before personalized statistical claims.

**Detail:** [../testing.md](../testing.md), [08_VALIDATION.md](08_VALIDATION.md).

## 6. Stop conditions

Stop and report rather than inventing a solution if:

- FSRS transitions cannot be reproduced against `fsrs_core`.
- The application has no safe read-only snapshot path.
- A proposed live integration bypasses authoritative review persistence.
- An essential DTO field cannot be mapped.
- Non-available days are not enforceable.
- A scenario's new-card candidates are undefined.

## 7. Agent workflow (summary)

Before edits: inspect source, sibling checkouts, tests, and ADRs; state which assumptions
hold; list the proposed change and acceptance criteria. Per change: smallest testable
vertical slice, tests first where practical, no unrelated refactors. After edits: run
targeted unit/parity/reproducibility tests, then integration; measure attempts and no-write
guarantees; document commands, results, files, and gaps. When uncertain: label
`[OPEN DECISION]` and present options. When claiming: distinguish `AUDIT REPORTED`,
`VERIFIED CURRENT CODE`, `DESIGN DECISION`, and `UNVERIFIED`.
**Detail:** [../SDLC-GOVERNANCE.md](../SDLC-GOVERNANCE.md) §7 and §15.

## 8. Routing table

| Need | Document |
|---|---|
| Mission, requirements, exclusions | [../product/PROJECT_BRIEF.md](../product/PROJECT_BRIEF.md) |
| Boundaries, flows, swappability | [01_ARCHITECTURE.md](01_ARCHITECTURE.md) |
| Dependency topology, version policy, import rules | [11_DEPENDENCY_MAP.md](11_DEPENDENCY_MAP.md) |
| DTOs, validation, typed errors | [02_CONTRACTS.md](02_CONTRACTS.md) |
| Source mapping, data quality | [03_DATA_MAPPING.md](03_DATA_MAPPING.md) |
| FSRS transitions, behavior/cost models | [04_BEHAVIOR_AND_MEMORY.md](04_BEHAVIOR_AND_MEMORY.md) |
| Simulation, search, replanning | [05_MONTE_CARLO_ENGINE.md](05_MONTE_CARLO_ENGINE.md) |
| Orchestration and objectives | [06_ORCHESTRATION_AND_OBJECTIVES.md](06_ORCHESTRATION_AND_OBJECTIVES.md) |
| Benchmark scenarios | [07_SCENARIOS_AND_EXAMPLES.md](07_SCENARIOS_AND_EXAMPLES.md) |
| Test criteria | [08_VALIDATION.md](08_VALIDATION.md), [../testing.md](../testing.md) |
| Integration and operations | [09_INTEGRATION_AND_OPERATIONS.md](09_INTEGRATION_AND_OPERATIONS.md) |
| Phases and deliverables | [10_IMPLEMENTATION_PLAN.md](10_IMPLEMENTATION_PLAN.md) |
| Decisions and open questions | [../decisions/README.md](../decisions/README.md) |
| Current work | [../tasks/slice-roadmap.md](../tasks/slice-roadmap.md) |
| Audit caveats | [../reference/audit-traceability.md](../reference/audit-traceability.md) |
