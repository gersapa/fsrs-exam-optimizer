---
title: "SLICE-09 — Policy-aware orchestration"
summary: "Scenario comparison, an evaluated workload frontier with E_D-E_B default, and typed new-card refusal."
status: "Complete"
date: "2026-11-23"
---

# SLICE-09 — Policy-aware orchestration

- **Date:** 2026-11-23
- **Objective:** Make scenario comparison and inverse-workload search policy-aware, default to
  `E_D − E_B`, and keep new-card allocation explicitly unsupported.
- **Requirement IDs / ADRs:** REQ-API-002..004, ADR-0029, ADR-0007, ADR-0016.
- **Workstream / owned paths:** new `contracts/orchestration.py`, new `orchestration/`, `api.py`,
  exports, tests, docs.
- **Out of scope:** rolling replanning (SLICE-10), real new-card model, real calibration.

## Implementation

- `ScenarioComparison`: one `PolicyComparison` per scenario, unique scenario IDs, one shared
  snapshot fingerprint and evaluation policy.
- `compare_scenarios`: validates non-empty/unique scenarios and one timezone/day-start, then runs
  the same policies for every scenario with the same snapshot/model/seed options.
- `WorkloadTarget`: `delta_expected_cards`, `delta_fraction_of_regular`, or
  `final_expected_cards`; defaults to `FULLY_OPTIMIZED` versus `REGULAR_FSRS` (the primary
  `E_D − E_B`).
- `WorkloadSearchSpace`: ascending daily-attempt grid that always includes the maximum.
- `find_minimum_workload`:
  - evaluates each grid point on the shared snapshot/model;
  - scales the total cap by the number of allowed study days;
  - reports every point, the first feasible point, the bracket, and an explicit
    `infeasible` status when no evaluated point meets the target;
  - warns that the result is an evaluated grid point, not a proven mathematical minimum.
- `optimize_new_card_allocation`: returns `AllocationResult(status=unsupported)` with a clear
  reason; it never fabricates gains, with or without a candidate pool.
- All results report policy recalls per point and are JSON-serializable.

## Tests

- Unit: grid includes the maximum/ascending values, target defaults, frontier/allocation DTO
  serialization and validation.
- Contract: public exports, schema version, allocation payload/status, target defaults.
- Integration: two-cap scenario comparison; first feasible grid point; unattainable target;
  no-allowed-days; typed allocation refusal; snapshot fingerprint unchanged.
- Property: randomized valid grids are strictly ascending and include their bounds.

## Commands executed and actual results

```powershell
uv run ruff check .
# All checks passed!

uv run mypy src
# Success: no issues found in 47 source files

uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
# 444 passed in 4.48s

uv run pytest tests/performance -m slow
# 5 passed, 2 deselected in 51.75s
```

Per layer: unit 149, contract 34, parity 223, architecture 3, integration 18, property 5,
statistical 12; performance 5; GATE-1B 2.

## Known limitations

- The workload frontier is an evaluated grid, not a certified minimum; no monotonicity proof or
  local refinement beyond the grid.
- Default orchestration options are 3 evaluation rollouts/1 search rollout for tractability;
  callers must set a release-grade budget under ADR-0018.
- Scenario comparison requires one timezone/day-start; differing calendars are refused.
- New-card allocation remains unsupported; no candidate pool or first-learning model.
- All estimates remain synthetic/uncalibrated.

## Status

**Complete.** Next: SLICE-10 rolling replanning with a progress ledger.
