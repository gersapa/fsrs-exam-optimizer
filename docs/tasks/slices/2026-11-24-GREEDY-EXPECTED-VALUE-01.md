---
title: "GREEDY-EXPECTED-VALUE-01 — graded greedy valuation"
summary: "Replace the deterministic-Good greedy valuation with an expected-value engine and add the MC expected_gain mode."
status: "Complete"
date: "2026-11-24"
---

# GREEDY-EXPECTED-VALUE-01 — graded greedy valuation

- **Date:** 2026-11-24
- **Objective:** make the greedy engine consume the grade model, rank by expected gain per
  expected attempt, and stop silently ignoring a supplied grade model; align the online policy
  selector and Monte Carlo provenance.
- **Requirement IDs / ADRs:** ADR-0041 (new), ADR-0009 (expected-attempt heuristic), ADR-0006
  (all-attempt budget), ADR-0029 (four-policy framework), ADR-0039 (personalization opt-in).
- **Workstream / owned paths:** library core (`domain`, `optimizers`, `policies`,
  `evaluation`, `contracts`), docs and contract examples.
- **Files changed:**
  - `src/fsrs_exam_optimizer/domain/expectation.py` (new) and `domain/__init__.py`
  - `src/fsrs_exam_optimizer/optimizers/greedy.py`, `optimizers/monte_carlo.py`
  - `src/fsrs_exam_optimizer/api.py`
  - `src/fsrs_exam_optimizer/contracts/models.py`
  - `src/fsrs_exam_optimizer/domain/state.py`, `simulation/events.py`
  - `src/fsrs_exam_optimizer/policies/greedy_gain.py`, `full_optimized.py`,
    `fsrs_plus_optimized.py`
  - `src/fsrs_exam_optimizer/evaluation/policy_comparison.py`
  - `docs/contracts/schemas/memory_snapshot.schema.json`,
    `docs/contracts/schemas/schedule_result.schema.json`, contract examples
  - tests under `tests/unit`, `tests/contract`, `tests/performance`
- **In scope:** expected-value valuation; expected-cost ranking; Good-path integer
  reservation; optional `last_rating`; MC `expected_gain`; provenance; version 0.2.0.
- **Out of scope:** full failure-branch tree; app edits; new-card allocation; time budgets;
  GATE-1B re-run.
- **Acceptance criteria:**
  - Greedy consumes the grade model and cannot silently ignore it.
  - Fixed-GOOD grading reproduces the deterministic Good plan; fixed-AGAIN is pessimistic.
  - A constructed Good-vs-expected ranking reversal changes the selected card.
  - `planned_attempts` and `expected_attempts` are separate; caps reserve planned attempts.
  - Missing `last_rating` uses the documented fallback and warns with a count.
  - MC searches `expected_gain` and reports the real grade-model identity in quality/run ID.
  - Fast gate, contract schemas, and the 25k timing guard pass.
- **Tests and commands executed:**
  ```powershell
  uv run ruff check .
  uv run mypy src
  uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical -o addopts="" -q
  uv run pytest tests/performance/test_25k_benchmark.py::test_25k_10day_benchmark_runs_offline_with_provenance -m slow -q -s
  ```
- **Results (actual output, not expectations):**
  - `ruff`: all checks passed.
  - `mypy src`: success, 56 source files.
  - Fast gate: **658 passed** in 11.18 s.
  - 25k Gate-1 benchmark: baseline+greedy **108.7 s** (guard 180 s), feasible, 10 plan days,
    5,000 planned attempts.
  - Targeted expectation/greedy/contracts: pass, including fixed-GOOD equivalence, fixed-AGAIN
    pessimism, the ranking reversal, missing-`last_rating` warning, schema/example validation,
    and MC four-mode search.
- **Documentation updated:** ADR-0041; ADR register; `docs/README.md`; architecture 01, 02, 05,
  08, 10; `APP-CONSUMPTION-HANDOFF.md`; CHANGELOG; contract schemas/examples; this record;
  slice README and roadmap.
- **Known limitations / unverified assumptions:**
  - The expectation grades the first attempt exactly and follows the deterministic Good
    continuation; later failures are not branched. Disclosed in warnings and ADR-0041.
  - A full episode tree was implemented and measured but rejected for tractability: relearning
    loops exploded to hundreds/thousands of nodes per card-day and exceeded the 25k guard.
  - Expected attempts are a workload estimate, not a capacity reservation.
  - GATE-1B was not re-run; MC search now evaluates four rank modes, so timings and results are
    a new engine result, not a reproduction.
  - The app must re-pin and pass the selected model to both optimizers; historical `greedy_v1`
    run IDs are not reproducible.
- **Status:** complete.
