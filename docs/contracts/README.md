---
title: "Contract assets"
status: "Active"
date: "2026-11-23"
---

# Contract assets

This directory holds machine-readable and illustrative contract material. The normative
contract description is [`../architecture/02_CONTRACTS.md`](../architecture/02_CONTRACTS.md).

| Asset | Purpose | Status |
|---|---|---|
| [`examples/snapshot.json`](examples/snapshot.json) | Synthetic `MemorySnapshot` payload | Parsed and round-trip-tested; validated against the schema |
| [`examples/baseline_forecast.json`](examples/baseline_forecast.json) | `BaselineForecast` payload | Generated from a synthetic no-review projection; validated |
| [`examples/progress_ledger.json`](examples/progress_ledger.json) | `ProgressLedger` payload | Illustrative persisted ledger; validated |
| [`examples/scenario_comparison.json`](examples/scenario_comparison.json) | `ScenarioComparison` payload | Generated from current code; validated |
| [`examples/workload_frontier.json`](examples/workload_frontier.json) | `WorkloadFrontier` payload | Generated from current code; validated |
| [`examples/allocation_result.json`](examples/allocation_result.json) | `AllocationResult` payload | Generated; typed unsupported result |
| [`examples/calibration_report.json`](examples/calibration_report.json) | `CalibrationReport` payload | Generated from synthetic calibration; validated |
| [`examples/duration_model_report.json`](examples/duration_model_report.json) | `DurationModelReport` payload | Generated from synthetic durations; validated |
| [`examples/calibration_observations_export.json`](examples/calibration_observations_export.json) | Synthetic app `exam_calibration_observations/1` export | Generated/illustrative; validated |
| [`examples/review_observation.json`](examples/review_observation.json) | `ReviewObservation` payload | Generated training-input example; validated |
| [`examples/simulation_result.json`](examples/simulation_result.json) | `SimulationResult` payload | Generated one-rollout simulation; validated |
| [`examples/policy_comparison.json`](examples/policy_comparison.json) | `PolicyComparison` payload | Generated from current code; validated against the schema |
| [`examples/policy_comparison_fuzz_preview.json`](examples/policy_comparison_fuzz_preview.json) | Labeled fuzz sensitivity preview | Generated from current code; validated |
| [`examples/scenario.json`](examples/scenario.json) | `ExamScenario` payload | Generated; parsed and round-tripped through `from_dict`; validated |
| [`examples/result.json`](examples/result.json) | `ScheduleResult` payload | Generated from a synthetic greedy run; validated against the schema |
| [`schemas/memory_snapshot.schema.json`](schemas/memory_snapshot.schema.json) | JSON Schema for `MemorySnapshot.to_dict()` (schema `0.1.0`) | Active |
| [`schemas/exam_scenario.schema.json`](schemas/exam_scenario.schema.json) | JSON Schema for `ExamScenario.to_dict()` | Active |
| [`schemas/schedule_result.schema.json`](schemas/schedule_result.schema.json) | JSON Schema for `ScheduleResult.to_dict()` (schema `0.1.0`) | Active |
| [`schemas/baseline_forecast.schema.json`](schemas/baseline_forecast.schema.json) | JSON Schema for `BaselineForecast.to_dict()` (schema `0.1.0`) | Active |
| [`schemas/progress_ledger.schema.json`](schemas/progress_ledger.schema.json) | JSON Schema for `ProgressLedger.to_dict()` (orchestration `0.1.0`) | Active |
| [`schemas/scenario_comparison.schema.json`](schemas/scenario_comparison.schema.json) | JSON Schema for `ScenarioComparison.to_dict()` (orchestration `0.1.0`) | Active |
| [`schemas/workload_frontier.schema.json`](schemas/workload_frontier.schema.json) | JSON Schema for `WorkloadFrontier.to_dict()` (orchestration `0.1.0`) | Active |
| [`schemas/allocation_result.schema.json`](schemas/allocation_result.schema.json) | JSON Schema for `AllocationResult.to_dict()` (orchestration `0.1.0`) | Active |
| [`schemas/calibration_report.schema.json`](schemas/calibration_report.schema.json) | JSON Schema for `CalibrationReport.to_dict()` (calibration `0.1.0`) | Active |
| [`schemas/duration_model_report.schema.json`](schemas/duration_model_report.schema.json) | JSON Schema for `DurationModelReport.to_dict()` (duration `0.1.0`; exploratory, no time admission) | Active |
| [`schemas/calibration_observations_export.schema.json`](schemas/calibration_observations_export.schema.json) | JSON Schema for the app `exam_calibration_observations/1` artifact | Active |
| [`schemas/review_observation.schema.json`](schemas/review_observation.schema.json) | JSON Schema for `ReviewObservation.to_dict()` (training input) | Active |
| [`schemas/simulation_result.schema.json`](schemas/simulation_result.schema.json) | JSON Schema for `SimulationResult.to_dict()` (schema `0.1.0`) | Active |
| [`schemas/policy_comparison.schema.json`](schemas/policy_comparison.schema.json) | JSON Schema for `PolicyComparison.to_dict()` (schema `0.2.0`) | Active |

The Python DTOs exist since SLICE-01 in `src/fsrs_exam_optimizer/contracts/models.py`.
POLICY-01 adds the policy contracts in `contracts/policy_ids.py` and `contracts/policy.py`.
`MemorySnapshot.to_dict()` / `MemorySnapshot.from_dict()` implement the snapshot contract
(SLICE-03). The scenario, result, and policy-comparison examples are now generated from the
current `to_dict()` output and validated against the schemas in
`tests/contract/test_json_schemas.py`; they remain illustrative, never empirical.

## Rules

- Examples are synthetic, never empirical forecasts and never real user data.
- Policy names and comparison values follow ADR-0029; `policy_comparison.json` shows the
  required four-policy shape and the five comparisons, with the primary `optimized_vs_regular`.
- **Schema v1 candidate is frozen for the twelve core JSON-emitting DTOs** (snapshot, scenario,
  result, baseline, comparison, ledger, scenario comparison, workload frontier, allocation,
  calibration report, review observation, simulation result). The exploratory
  `DurationModelReport` (ANKI-03) is an additional descriptive schema; it does not extend
  time-budget support (ADR-0015). The app's `exam_calibration_observations/1` export schema is
  an input artifact, not a result DTO. Additive changes are allowed by the schemas
  (`additionalProperties: true`); removing or retyping a field requires a new schema version and
  a contract note.
- Changed attempt/objective semantics are still a breaking major change.
- **ADR-0041:** the optional card `last_rating` and the `expected_gain_proxy` estimate kind are
  additive; `SCHEMA_VERSION` stays `0.1.0`. `deterministic_good_proxy` remains an accepted
  `estimate_kind` value so historical payloads still validate. New greedy results use
  `engine_id="greedy_v2"` and report expected attempts in diagnostics.
- Every example must validate against its schema; run
  `uv run pytest tests/contract/test_json_schemas.py`.

