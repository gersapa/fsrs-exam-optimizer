---
title: "ADR-0044 — Revision planning engine and composite entry point"
status: "Accepted"
date: "2026-11-29"
---

# ADR-0044 — Revision planning engine and composite entry point

- **Status:** Accepted (2026-11-29)
- **Companions:** ADR-0029 (four-policy evaluation), ADR-0041 (expected-value greedy),
  ADR-0045 (synthetic revision inputs), ADR-0046 (page handoff).
- **Supersedes:** nothing. This adds a capability; it does not change any accepted API.

## Context

The workspace `D:\_Projects\Open AI revision - fsrs exam optimizer` produced a validated
adaptive-greedy revision planner: tier A/B/C protection floors over a multi-day attempt
budget, a protection-timing search (SOO / full scan), five reverse searches, per-card traces,
missed-day modelling, and opt-in relearning reassessment. It already imported this library's
adapters and domain helpers, but lived outside the package, imported test fixtures from a
shipped test module, and returned an untyped dict with no provenance.

Two valuations now coexist in the library:

- **ADR-0041 `greedy_v2`** — static-horizon card selection; marginal expected exam-day recall
  per expected attempt, one planned episode per card.
- **Revision planner** — a *policy* planner: it chooses which day protection starts, how much
  of the daily cap is reserved, and which strategy owns the budget, then runs the adaptive
  queue day by day. Its card scoring is also marginal recall per attempt, but its output is a
  protection policy with paired-rollout forecasts, not a `DailyPlan`.

Fitting the revision planner behind `ScheduleOptimizer` would force a stateful multi-day
planner into a stateless single-horizon port and distort both. This ADR records the
alternative.

## Decision

1. The engine lives in a new subpackage, `src/fsrs_exam_optimizer/revision/`
   (`scheduler.py`, `planner.py`, `search.py`, `cards.py`, `scoring.py`, `synthetic.py`,
   `simulation.py`). It is **not** a `ScheduleOptimizer`; it is a policy planner that composes
   the existing ports (`MemoryModel`, `GradeModel`, `CalendarPort`) and reuses
   `domain.expectation`, `domain.objective`, `domain.state`, `domain.calendar`, and
   `domain.scope`.
2. The public entry point is one composite call:
   `run_revision_simulation(request, *, workers, progress=None) -> RevisionSimulationResult`,
   plus `plan_revision(request, ...) -> RevisionPlan` for callers that only need the plan.
   `workers` is required and has no library default: the application owns its process budget
   and supplies the count. Results are identical for any worker count.
   The five reverse searches stay internal to `revision/search.py`; widening the public
   surface later is additive.
3. `RevisionOptions` carries only what is not already in `ExamScenario` or the tier specs:
   mode, absence model, rollouts, seed, new-card controls, relearning reassessment, and
   timing search. Floors, importance weights, and deck factors come from the tier specs, so a
   request has one source of truth per value.
4. Results carry flat provenance in the established style: `run_id`, `scenario_id`,
   `snapshot_fingerprint`, `source_fingerprint`, `engine_id="revision_planner"`,
   `engine_version`, memory-model and grade-model identifiers, `seed`, and
   `schema_version="0.1.0"`. Every result also carries two standing warnings: forecasts are
   simulated, not measured, and synthetic inputs are not a policy-superiority claim.
5. Determinism is a contract: grades are drawn from
   `blake2b(f"{seed}:{card_id}:{attempt_index}")`, previews never fuzz, and identical requests
   produce byte-identical `to_dict()` output.
6. **The library supplies no option values.** `RevisionOptions` has no defaults: mode, seed,
   attempt duration, rollout counts, timing search, absence model, pass threshold, new-card
   controls and goals are all required. Tier specs require every field (including stability,
   difficulty, importance, target and goals), and the collection requires its two deck ids and weights,
   strategies, projection instant and card sample size. `None` appears only as an explicit
   sentinel ("this grid/goal/pool is not used"). Tier C protection is derived from its target
   rather than a separate flag. Values that remain internal are algorithm constants — the
   12-attempt Good-continuation bound, the refinement fractions, the four finalists, and the
   256-card pool threshold — recorded here and in the architecture note, not exposed as
   settings. Models are injection seams: omitting one selects the authoritative adapter and
   the ADR-0019 generic profile model; an application with a fitted model must pass it.

## Alternatives considered

- **Extend `greedy_v2` with protection tiers.** Rejected: it changes ADR-0041's valuation and
  couples a static plan to a rolling policy search.
- **Put the planner behind `ScheduleOptimizer`.** Rejected: the port has no notion of a
  multi-day policy or an option search; the resulting adapter would leak planner state.
- **Export six search functions publicly.** Rejected for v0.3.0: one composite envelope
  freezes one validation path, one provenance record, and one schema. Additive exports remain
  possible.

## Consequences

- A second optimizer semantics exists in the library; documentation must keep the two
  distinct. `docs/architecture/12_REVISION_PLANNER.md` states the difference.
- `RevisionOptions` is intentionally smaller than the prototype's `Options` because floors and
  weights moved to `RevisionTierSpec`.
- Performance: 40k cards / 30 days / fully optimized is minutes, not seconds. The pool
  dispatches only score-cache misses (measured 1.66x on 4 workers at 6,000 cards, 1.95x at
  20,000); services must still run it in a background job.

## Files and tests

- `src/fsrs_exam_optimizer/contracts/revision.py`, `src/fsrs_exam_optimizer/revision/*`,
  `src/fsrs_exam_optimizer/api.py`.
- `tests/unit/test_revision_planner_parity.py` reproduces the prototype's 24-card fixture
  exactly (`expected_recalls == 6.0435`).
- `tests/integration/test_revision_simulation.py` covers the composite path and determinism.
