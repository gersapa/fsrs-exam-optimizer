---
title: "ADR-0018 implementation — compute budgets and partial results"
summary: "Implement the deterministic work-unit budget and optional wall-clock guard with honest truncation labels."
status: "Complete"
date: "2026-11-23"
---

# ADR-0018 implementation — compute budgets and partial results

- **Date:** 2026-11-23
- **Objective:** Implement the accepted ADR-0018 ceilings: a deterministic per-rollout
  work-unit budget and an optional app-configured wall-clock guard, with truthful partial
  results.
- **ADRs:** ADR-0018 (implemented), ADR-0029 (shared conditions), REQ-REP-001, NFR-PERF-001.
- **Workstream:** ADR decisions and objective weighting (ownership register).
- **Scope:** option DTOs, the event simulator, the policy runner, the Monte Carlo evaluator,
  the greedy notice, contract docs, and tests.
- **Out of scope:** changing default behavior, tuning the default rollout counts, wall-clock
  reproducibility, and app-side job configuration UI.

## Semantics implemented

- `work_unit_budget` is a **per-rollout cap on simulated review attempts** (one work unit per
  accepted attempt, including learning/relearning). The same cap applies to every rollout and
  policy, so paired comparisons stay comparable. Deterministic for a fixed seed and inputs.
- `deadline_seconds` is an **optional wall-clock guard** computed once per policy comparison
  and shared across its policies. Once expired, no further rollout starts; a rollout in
  progress stops before its next attempt. A deadline-truncated result is explicitly
  machine-dependent.
- A hit sets the policy/simulation `status=partial`, `termination_reason` to
  `work_unit_budget` or `deadline`, `truncated=True`, and reports
  `work_units_used`/`work_units_allowed` on `PolicyResult`. Warnings explain the cap and that a
  truncated estimate is partial.
- Defaults are `None`: existing behavior and reproducibility are unchanged.
- The deterministic greedy engine emits `budget_not_applicable` when either setting is supplied,
  because it has no stochastic search.

## Files changed

- `contracts/models.py` — `OptimizerOptions.work_unit_budget`/`deadline_seconds`; `SimulationResult`
  gains `termination_reason`, `truncated`, `work_units_used` with validation and serialization.
- `contracts/policy.py` — `PolicyComparisonOptions` budget fields and validation;
  `PolicyResult.work_units_used`/`work_units_allowed`.
- `simulation/events.py` — attempt-level budget/deadline checks, partial-day accounting,
  `status=partial`, truncation warnings.
- `evaluation/policy_runners.py` — passes the budget/deadline to each rollout, stops further
  rollouts after the deadline, aggregates partial status and work units.
- `evaluation/policy_comparison.py` — one shared deadline per comparison, budget warnings, and
  budget fields in the shared-conditions fingerprint.
- `optimizers/monte_carlo.py` — propagates budgets through search and evaluation, records the
  budget model, work units, and truncation in quality/diagnostics.
- `optimizers/greedy.py` — `budget_not_applicable` warning.
- `docs/architecture/02_CONTRACTS.md`, `docs/architecture/05_MONTE_CARLO_ENGINE.md` — contract
  and engine documentation.
- Tests: `tests/unit/test_simulator.py` (work-unit and deadline truncation),
  `tests/unit/test_contract_validation.py` (non-positive budgets rejected),
  `tests/integration/test_policy_comparison.py` (partial results through the facade, deterministic
  clock patch).

## Commands and actual results

```powershell
uv run ruff check .          # All checks passed!
uv run mypy src              # Success: no issues found in 49 source files
uv run pytest tests/unit/test_simulator.py tests/unit/test_contract_validation.py tests/integration/test_policy_comparison.py -q
                             # 42 passed
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                             # 497 passed
uv run pytest tests/performance -m slow   # 5 passed, 2 deselected
```

GATE-1B was not re-run. Defaults are unchanged and no selection or memory path changed; the
previously recorded staggered wall-clock failure (741.4 s vs 600 s) still stands as an
environment-sensitive guard, not a regression.

## Known limitations

- The work-unit cap is per rollout, so total allowed work is `budget × rollouts`; it is not a
  global cap across policies.
- The wall-clock guard is best-effort: a single attempt already in progress is not interrupted,
  and a deadline-truncated estimate is biased low because only completed or partial rollouts are
  averaged.
- Partial results are reported, never silently upgraded; a truncated run is not a full search.
- `OptimizationBudgetExceeded` remains available but is not raised; ADR-0018 chose a status
  result over an exception.
- App-side settings/UI for these options are not implemented here.

## Status

**Complete.** No ADR decision remains open; the next library follow-ups are the ADR-0012 fuzz
sensitivity preview and, later, ADR-0015/ADR-0019 data-gated work. App-side SLICE-11 remains
blocked on the re-pin, F-01, and an app workstream.
