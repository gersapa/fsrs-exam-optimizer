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

## Mandatory invariants

- Every simulated action is on an allowed study day and strictly before `exam_at`.
- Every rating costs exactly one attempt; relearning and first-learning attempts also cost
  one; no day exceeds any active attempt or time cap.
- Remaining capacity is never negative; a real log ID cannot be charged twice.
- Snapshots and input DTOs are unchanged after optimization; no database writes.
- The same seed, snapshot, model, engine, and options produce equivalent output.
- Plan card IDs are in scope and eligible; suspended/deleted cards are excluded by default.
- Empty capacity yields an empty plan and the correct no-extra-review forecast.
- A missing new-card pool or first-learning model returns `unsupported`/`insufficient_data`.
- Contract tests pass unchanged with two different `ScheduleOptimizer` implementations.
- Real feedback (an actual rating or changed snapshot) invalidates or replans correctly.
- Basic policies are compared under controlled scenarios; no forced conclusion that Monte
  Carlo wins.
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
uv run pytest tests/property -q
uv run pytest tests/statistical -q
```

`tests/property` and `tests/statistical` do not exist yet. The full baseline runs at
integration, nightly, and release; per-slice workstreams run the affected subsets (scoped
verification, see `tasks/ownership.md`).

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
| G0 | **Partial (SLICE-03).** The synthetic snapshot contract round-trips and a read-only SQLite import proves zero writes. No populated real profile exists; the audit database was 0 bytes. |
| G1 | **Partial (SLICE-01–05).** 4 states × 4 ratings plus adversarial transitions, preview, retrievability, RSD, elapsed, parameter hashes, calendar/DST across six zones, empty step lists, maximum-interval caps, and configuration bounds match 0.4.0; zero-write integration, import boundaries, a labeled provenance-bearing baseline, the ADR-0026 terminal rule for every state, and episode-aware attempt budgets are proven. The 25k benchmark (`tests/performance`) remains (Gate 1). |
| G2 | **Partial (SLICE-05).** Deterministic Good-path learning/relearning episodes respect daily and total caps and blackouts; the stochastic event simulator, failure paths, and property tests remain (SLICE-06/07). |
| G3 | **Not started.** Only the greedy engine exists; no Monte Carlo comparison. |
| G4 | **Not started.** No orchestration capabilities. |
| G5 | **Not started.** No application adapter. |

SLICE-01 evidence: [`tasks/slices/2026-11-22-SLICE-01-readonly-vertical-slice.md`](tasks/slices/2026-11-22-SLICE-01-readonly-vertical-slice.md).
SLICE-02 evidence: [`tasks/slices/2026-11-22-SLICE-02-parity-hardening.md`](tasks/slices/2026-11-22-SLICE-02-parity-hardening.md).
SLICE-03 evidence: [`tasks/slices/2026-11-22-SLICE-03-snapshot-contract.md`](tasks/slices/2026-11-22-SLICE-03-snapshot-contract.md).
SLICE-04 evidence: [`tasks/slices/2026-11-22-SLICE-04-baseline-result.md`](tasks/slices/2026-11-22-SLICE-04-baseline-result.md).
SLICE-05 evidence: [`tasks/slices/2026-11-22-SLICE-05-budget-accounting.md`](tasks/slices/2026-11-22-SLICE-05-budget-accounting.md).
