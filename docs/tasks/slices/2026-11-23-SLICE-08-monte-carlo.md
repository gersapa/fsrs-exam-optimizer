---
title: "SLICE-08 — Bounded Monte Carlo Policy D"
summary: "Finite-policy Monte Carlo search over ranking variants with separated search/evaluation seeds and held-out paired evaluation."
status: "Complete"
date: "2026-11-23"
---

# SLICE-08 — Bounded Monte Carlo Policy D

- **Date:** 2026-11-23
- **Objective:** Replace the greedy Policy-D engine with a bounded Monte Carlo policy search
  behind the unchanged `ScheduleOptimizer` and `compare_policies` APIs; keep search and
  evaluation seeds separate; report `best_found`, never global optimality.
- **Requirement IDs / ADRs:** ADR-0002, ADR-0018 (open), ADR-0029; REQ-POL-004.
- **Workstream / owned paths:** `policies/greedy_gain.py` (rank modes),
  `policies/full_optimized.py`, `optimizers/monte_carlo.py`, `api.py`,
  `evaluation/policy_comparison.py`, `contracts/models.py`, `contracts/policy.py`, tests, docs.
- **Out of scope:** action-tree rollout/lookahead search; calibrated grade model; real data.

## Implementation

- `FullOptimizedPolicy` and `GreedyGainConfig` gain three deterministic ranking modes:
  `gain`, `lowest_recall`, and `lowest_stability`. Positive gain is still required.
- `MonteCarloPolicyEvaluator`:
  - evaluates the three ranking variants with `search_rollouts` and a search seed;
  - selects the best mean recall with a deterministic tie-break;
  - re-evaluates the selected variant with `evaluation_rollouts` and a distinct evaluation
    seed, using paired-by-index rollouts;
  - returns a `PolicyResult` whose provenance engine is `monte_carlo_v1` and whose warnings
    state `best_found` and `held_out`.
- `MonteCarloOptimizer` implements `ScheduleOptimizer`:
  - reads `OptimizerOptions.search_rollouts`, `evaluation_rollouts`, `search_seed`, and
    `evaluation_seed`;
  - returns `ScheduleResult` with `estimate_kind="monte_carlo"`, the representative daily plan,
    baseline and optimized predictions, chosen rank mode, candidate recalls, both seeds, and
    quality flags;
  - `optimize_schedule(..., optimizer="monte_carlo")` selects it; greedy remains available and
    the default.
- `compare_policies` registers the Monte Carlo evaluator for `FULLY_OPTIMIZED`, so the default
  four-policy comparison uses the Monte Carlo D. `PolicyComparisonOptions.search_rollouts`
  carries the search budget; `PolicyComparison` records it.
- GATE-1B was re-run with Monte Carlo D: primary 391.7 s, legacy 207.6 s; the selected variant
  produced the same measured recall as the previous greedy D at that seed.

## Tests

- Unit: MC schedule result shape/estimate kind, diagnostics, chosen mode, candidate recalls,
  both seeds, reproducibility, time/new-card refusal, evaluator metadata, four-policy
  integration.
- Statistical: MC provenance, paired sample count, held-out/best-found warnings, separate
  search/evaluation seeds, same-seed reproducibility.
- Performance: 1,000-card MC smoke.
- GATE-1B: two tests re-run successfully with Monte Carlo D.

## Commands executed and actual results

```powershell
uv run ruff check .
# All checks passed!

uv run mypy src
# Success: no issues found in 37 source files

uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
# 413 passed in 1.56s

uv run pytest tests/performance -m slow
# 5 passed, 2 deselected in 21.98s

uv run pytest tests/performance/test_four_policy_benchmark.py -m gate1b -s --durations=3
# 2 passed in 606.13s
```

Per layer: unit 134, contract 30, parity 223, architecture 3, integration 13, property 4,
statistical 6, performance 5, GATE-1B 2.

## Known limitations

- The Monte Carlo search is over a finite set of three ranking variants, one search rollout in
  GATE-1B; it is not action-tree rollout, lookahead, or a global optimum.
- The grade model remains the uncalibrated fallback.
- The 25k primary costs 391.7 s; ADR-0018 must set a release compute budget.
- GATE-1B's selected D matched greedy at that seed; no general equivalence or superiority claim.
- No real-data calibration; F-01 still blocks real-history fitting.

## Status

**Complete.** Next: SLICE-07A synthetic calibration pipeline (real fit remains blocked).
