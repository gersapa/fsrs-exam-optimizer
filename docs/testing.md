---
title: "Testing and quality gates"
summary: "Test layers, local gates, coverage expectations, and acceptance criteria for the library."
status: "Active"
date: "2026-11-22"
---

# Testing and quality gates

This document defines **how the library is verified**. The detailed statistical and
simulation acceptance criteria remain in
[`architecture/08_VALIDATION.md`](architecture/08_VALIDATION.md); this page maps them to the
repository's test layout and gates.

## Test layers

| Layer | Location | Purpose |
|---|---|---|
| Unit | `tests/unit/` | Calendar, budgets, objective, DTO validation, error types |
| Contract | `tests/contract/` | Schema compatibility, status values, two-engine conformance |
| Parity | `tests/parity/` | Transition/retrievability parity against `fsrs_core` |
| Property | `tests/property/` | Invariants across generated snapshots and scenarios |
| Statistical | `tests/statistical/` | Calibration, paired policy comparisons, MC error |
| Integration | `tests/integration/` | Facade → simulation → result; zero-write checks |
| Performance | `tests/performance/` | 25k-card benchmark, memory, runtime |
| Regression | alongside the fix | One test per confirmed bug |

## CI

`.github/workflows/ci.yml` runs on pull requests, pushes to `main`/`master`, and manual
dispatch. It checks out the pinned `fsrs-full` sibling, installs with `uv sync --frozen`, and
runs `ruff`, `mypy`, and the non-performance test layers. Performance and GATE-1B remain
explicit release checks because of their runtime.

The workflow reads `FSRS_FULL_REPOSITORY` and `FSRS_FULL_REF` repository variables (defaulting
to `gersapa/fsrs-full` and `5e3910e8d16143b6b9ff1358a2f7f4c55102a27b`) and uses
`SIBLING_REPOS_TOKEN` when the sibling is private.

## Mandatory invariants

- Every simulated action is on an allowed study day and strictly before `exam_at`.
- Every rating costs exactly one attempt; relearning and first-learning attempts also cost
  one; no day exceeds any active attempt or time cap.
- Remaining capacity is never negative; a real log ID cannot be charged twice.
- Snapshots and input DTOs are unchanged after optimization; no database writes.
- The same seed, snapshot, model, engine, and options produce equivalent output.
- Plan card IDs are in scope and eligible; suspended/deleted cards are excluded by default.
- Empty capacity yields an empty plan and the correct `NO_REVIEWS` projection.
- A missing new-card pool or first-learning model returns `unsupported`/`insufficient_data`.
- Contract tests pass unchanged with two different `ScheduleOptimizer` implementations.
- Real feedback (an actual rating or changed snapshot) invalidates or replans correctly.
- Basic policies are compared under controlled scenarios; no forced conclusion that Monte
  Carlo wins.
- All four policies (`NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`,
  `FULLY_OPTIMIZED`) share one snapshot, model, calendar, and caps; all five differences are
  computed, primary `E_D − E_B`; negative results are valid.
- A real-history audit reports coverage and missingness before any personalized statistical
  claim.

## Statistical integrity

Report three distinct uncertainty products: the Monte Carlo confidence interval for the
estimated policy mean, the predictive interval for a future realized outcome, and model
sensitivity. A trajectory percentile band is not a confidence interval for the mean. Policy
comparisons use paired held-out evaluation draws with separate search and evaluation seeds.

## Local gates

SLICE-01 created the package. The gate is:

```powershell
uv sync
uv run ruff check .
uv run mypy src
uv run pytest tests/unit tests/contract -q
uv run pytest tests/parity -q
uv run pytest tests/integration -q
uv run pytest tests/performance -m slow -q
uv run pytest tests/performance/test_four_policy_benchmark.py -m gate1b -q
uv run pytest tests/property -q
uv run pytest tests/statistical -q
```

`tests/statistical` now exists and must run before a policy claim. The performance suite is
marked `slow` and runs at GATE-1B and release; per-slice workstreams run the affected subsets
(scoped verification, see `tasks/ownership.md`).

## Release gates

| Gate | Objective acceptance |
|---|---|
| G0 Data | Read-only real-profile coverage report; snapshot contract validated |
| G1 FSRS | Transition/retrievability parity, no writes, exact calendar tests |
| G2 Simulator | All hard caps and learning/relearning transitions pass forced-path tests |
| G3 Policies | Greedy and MC share the contract and compare on held-out trajectories |
| G4 Orchestrators | Frontier and inverse results consistent and feasible; graceful new-card errors |
| G5 Integration | Real reviews remain authoritative; stale plans detected; normal app modes unchanged |

A failed gate blocks progression. Never substitute a fictitious benchmark for missing source
evidence.

## Current status

| Gate | Status |
|---|---|
| G0 | **Passed with limitations (SLICE-07B, 2026-11-23).** SLICE-07A validates chronological splits, recovery, calibration metrics, and artifact round-trip on synthetic data. SLICE-07B enabled the real path and ran it read-only against the active profile: 195 observations, 43 cards, 0 reset episodes; test log loss 1.2373 / Brier 0.6849 with a `personalized_calibration` label. The sample is single-user and small (test split 39), so this is pipeline and first-estimate evidence, not a stable personal or population model. |
| G1 | **Passed (Gate 1, 2026-11-22; F-11 closed 2026-11-23; re-verified at 0.4.1).** 4 states × 4 ratings plus adversarial transitions, preview, retrievability, RSD, elapsed, parameter hashes, calendar/DST across six zones, empty step lists, maximum-interval caps, and configuration bounds match `fsrs-full` 0.4.1 (and historically 0.4.0); both retrievability paths (cached `factor` and recomputed) agree to `1e-12`; a seeded `fuzz_draw` matches the engine; zero-write integration, import boundaries, a provenance-bearing `NO_REVIEWS` result, the ADR-0026 terminal rule for every state, episode-aware attempt budgets, and the original 25k/10-day benchmark are proven. The Gate-1 25k workload measured 113.4 MiB peak Python allocation. |
| G2 | **Passed for supported capabilities (SLICE-06).** Forced-path and Hypothesis property tests prove every simulated rating costs one attempt, daily/total caps are never exceeded, blackouts are never reviewed, learning/relearning obligations defer correctly, and forced Again/Good chains behave. Time caps and new-card introduction are refused (`UnsupportedCapability`) rather than approximated. |
| G3 | **Passed with limitations (POLICY-01–04, GATE-1B, SLICE-08; rerun for 0.2.0).** All four policies share one contract and the five deltas are computed; A is deterministic and B/C/D are simulated with paired/independent uncertainty. Policy D uses a bounded finite-policy Monte Carlo search with separated search/evaluation seeds. The 2026-11-24 GATE-1B run passed all three gate tests after the expected-value greedy change: staggered 810.1 s (< 900), legacy 282.9 s (< 360), and the memory proxy 56.0 MiB; guards were raised under ADR-0042. The single-plan 25k greedy guard is 124.1 s (< 180). Limitations: synthetic data, uncalibrated model, finite search, five-rollout pilot. Native memory is not measured. |
| G4 | **Passed with limitations (SLICE-09).** Scenario comparison shares one snapshot/model; the workload frontier reports evaluated points, the first feasible point, a bracket, and an explicit infeasible status; new-card allocation is typed unsupported. No certified minimum, no real data. |
| G5 | **Partially verified (2026-11-24).** The read-only adapter, advisory plan store, manual rolling replan, staleness checks, advisory mode, explicit optimizer session, reset-safe review sequences (F-01), opt-in personalized model, and persisted grade-model provenance are committed at source pin `7673faf` (app `master` `915acdb`); the optimizer checkout ref is `8ac6ed0`, schema 52, Alembic `0054_exam_grade_models`. The app can load the export and reuse aggregate models in local mode; hosted stored models remain local-only. Recorded app evidence: 1333 backend / 1228 workbench tests. Live/plan-aware queue mode (SLICE-11) is not verified here. |

SLICE-01 evidence: [`tasks/slices/2026-11-22-SLICE-01-readonly-vertical-slice.md`](tasks/slices/2026-11-22-SLICE-01-readonly-vertical-slice.md).
SLICE-02 evidence: [`tasks/slices/2026-11-22-SLICE-02-parity-hardening.md`](tasks/slices/2026-11-22-SLICE-02-parity-hardening.md).
SLICE-03 evidence: [`tasks/slices/2026-11-22-SLICE-03-snapshot-contract.md`](tasks/slices/2026-11-22-SLICE-03-snapshot-contract.md).
SLICE-04 evidence: [`tasks/slices/2026-11-22-SLICE-04-baseline-result.md`](tasks/slices/2026-11-22-SLICE-04-baseline-result.md).
SLICE-05 evidence: [`tasks/slices/2026-11-22-SLICE-05-budget-accounting.md`](tasks/slices/2026-11-22-SLICE-05-budget-accounting.md).
Gate 1 evidence: [`tasks/slices/2026-11-22-GATE-1-25k-benchmark.md`](tasks/slices/2026-11-22-GATE-1-25k-benchmark.md).
SLICE-06 evidence: [`tasks/slices/2026-11-22-SLICE-06-event-simulator.md`](tasks/slices/2026-11-22-SLICE-06-event-simulator.md).
Amendment evidence: [`tasks/slices/2026-11-22-FE-001-four-policy-amendment.md`](tasks/slices/2026-11-22-FE-001-four-policy-amendment.md).
POLICY-01 evidence: [`tasks/slices/2026-11-22-POLICY-01-policy-contract.md`](tasks/slices/2026-11-22-POLICY-01-policy-contract.md).
POLICY-02 evidence: [`tasks/slices/2026-11-22-POLICY-02-regular-fsrs.md`](tasks/slices/2026-11-22-POLICY-02-regular-fsrs.md).
POLICY-03 evidence: [`tasks/slices/2026-11-22-POLICY-03-fsrs-plus.md`](tasks/slices/2026-11-22-POLICY-03-fsrs-plus.md).
POLICY-04 evidence: [`tasks/slices/2026-11-22-POLICY-04-full-optimized.md`](tasks/slices/2026-11-22-POLICY-04-full-optimized.md).
GATE-1B evidence: [`tasks/slices/2026-11-23-GATE-1B-four-policy-benchmark.md`](tasks/slices/2026-11-23-GATE-1B-four-policy-benchmark.md).
SLICE-08 evidence: [`tasks/slices/2026-11-23-SLICE-08-monte-carlo.md`](tasks/slices/2026-11-23-SLICE-08-monte-carlo.md).
SLICE-07A evidence: [`tasks/slices/2026-11-23-SLICE-07A-synthetic-calibration.md`](tasks/slices/2026-11-23-SLICE-07A-synthetic-calibration.md).
SLICE-09 evidence: [`tasks/slices/2026-11-23-SLICE-09-orchestration.md`](tasks/slices/2026-11-23-SLICE-09-orchestration.md).
