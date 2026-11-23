---
title: "SLICE-12C — orchestration and calibration output schemas"
summary: "Complete the ten public payload schemas with scenario, frontier, allocation, and calibration outputs."
status: "Complete"
date: "2026-11-23"
---

# SLICE-12C — orchestration and calibration output schemas

- **Date:** 2026-11-23
- **Objective:** Finish the public payload schema set: scenario comparison, workload frontier,
  new-card allocation (typed unsupported), and the calibration report.
- **ADRs / requirements:** ADR-0002, ADR-0029, ADR-0019, NFR-MAINT-001, 02_CONTRACTS.
- **Scope:** four schemas, four generated examples, the contract test, and documentation.
- **Out of scope:** `ReviewObservation` and `SimulationResult` schemas; DTO changes.

## What was added

| Schema | Notes |
|---|---|
| `scenario_comparison.schema.json` | References the `PolicyComparison` schema by `$id`; the test resolves it through a `referencing.Registry`. |
| `workload_frontier.schema.json` | Target, points, minimum feasible point, bracket, status, warnings. |
| `allocation_result.schema.json` | Typed-unsupported status, reason, warnings. |
| `calibration_report.schema.json` | Label/source enums, split counts, log loss/Brier, reliability bins, coverage, warnings. |

All four examples are generated from current code and validate. The contract test now covers
ten schemas, ten examples, all generated payloads (including a real scenario comparison, a
one-step workload search, the typed allocation refusal, and a synthetic calibration report), and
the version constants for the snapshot/result/policy/orchestration/calibration schemas.

## Files changed

- `docs/contracts/schemas/scenario_comparison.schema.json`,
  `workload_frontier.schema.json`, `allocation_result.schema.json`,
  `calibration_report.schema.json` (new).
- `docs/contracts/examples/scenario_comparison.json`, `workload_frontier.json`,
  `allocation_result.json`, `calibration_report.json` (generated, new).
- `tests/contract/test_json_schemas.py` — registry-based `$ref` resolution, new examples,
  generated payloads, version constants.
- `docs/contracts/README.md`, `docs/architecture/02_CONTRACTS.md`, `docs/README.md`,
  `docs/tasks/slice-roadmap.md`, `CLAUDE.md`, `docs/tasks/slices/README.md`.

## Commands and actual results

```powershell
uv run ruff check .          # All checks passed!
uv run pytest tests/contract/test_json_schemas.py -q   # 22 passed
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/stats
                             # 529 passed
```

## Known limitations

- `ScenarioComparison` enforces unique `scenario_id` values in Python, not in JSON Schema; the
  schema checks the payload shape only.
- The allocation example is necessarily an `unsupported` result (ADR-0016).
- The calibration example is synthetic and labelled as such; it is not a personal fit.
- `ReviewObservation` (training input) and `SimulationResult` (internal one-rollout output)
  still have no schemas.

## Status

**Complete.** Ten public payload contracts are frozen and validated.
