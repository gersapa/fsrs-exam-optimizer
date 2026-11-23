---
title: "SLICE-04 — Baseline result and terminal rule"
summary: "No-extra-review baseline with full provenance and explicit labeling, plus ADR-0026 terminal recall verified for every state."
status: "Complete"
date: "2026-11-22"
---

# SLICE-04 — Baseline result and terminal rule

- **Date:** 2026-11-22
- **Objective:** Make the baseline a first-class, auditable result: explicit definition, full
  provenance, deterministic run identity, exact denominator, and the ADR-0026 terminal rule
  proven for every card state.
- **Requirement IDs / ADRs:** REQ-OBJ-001; ADR-0004, ADR-0011, ADR-0026.
- **Workstream / owned paths:** library core — `contracts/models.py`,
  `evaluation/baseline.py`, `optimizers/greedy.py`, tests.
- **In scope:** baseline DTO enrichment, labels, provenance, terminal-rule parity tests.
- **Out of scope:** simulator, relearning-cost accounting, stochastic predictions, 25k
  benchmark.

## Contract changes

`BaselineForecast` now carries:

- `schema_version`, deterministic `run_id` (`baseline-…`), `scenario_id`, `snapshot_id`,
  `snapshot_fingerprint`, `source_fingerprint`, `exam_at`;
- explicit `baseline = "no_extra_reviews"` and `denominator = "all_eligible_cards"`;
- `status`, `engine_id`/`engine_version` (evaluator), `memory_model_id`/`memory_model_version`;
- `parameter_hashes` for every snapshot preset;
- existing weighted/unweighted/mean recall, eligible and unlearned counts, per-card recall,
  state counts, and warnings.

`Predictions` inside `ScheduleResult` now also names its `baseline` and `denominator`, so a plan
can never present a numeric baseline without saying which baseline it is.

`run_id` is derived from the snapshot fingerprint, the full scenario payload, the evaluator
version, and the memory-model version. It changes when the scenario or snapshot changes and is
stable across repeats.

## ADR-0026 terminal rule

A dedicated parity test covers all four states:

- `NEW` returns exactly `0.0` and is never passed to the memory model (verified with a stub
  that raises on any call), even for a distant exam;
- `REVIEW` equals the engine's RSD primitive `retrievability_at(stability, elapsed_study_days,
  -w[20])`;
- `LEARNING` and `RELEARNING` equal the engine's state-based `retrievability` from simulated
  S/D, including the zero-engine-day same-day rule.

NEW cards remain in the denominator and are reported as unlearned. Weighted and unweighted
sums are both reported.

## Commands executed and actual results

```powershell
uv run ruff check .
# All checks passed!

uv run mypy src
# Success: no issues found in 20 source files

uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration
# 319 passed
```

Per layer: unit 68, contract 22, parity 222, architecture 3, integration 4.

## Known limitations / unverified assumptions

- The baseline is still a deterministic projection; no predictive interval or epistemic
  sensitivity is reported.
- `mean_terminal_recall` includes NEW cards as zeros (denominator = all eligible cards); it is
  not the mean over learned cards only.
- `CONTINUE_STANDARD_POLICY` and `USER_PLAN` baselines are not implemented and are refused by
  the greedy engine rather than silently substituted.
- No real historical data; the 25k benchmark remains open, so Gate 1 is not passed.

## Status

**Complete.** Gate 1 now needs SLICE-05 and the offline 25k benchmark.
