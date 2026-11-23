---
title: "GATE-1B — Four-policy 25k / 10-day benchmark"
summary: "Paired five-rollout comparison of NO_REVIEWS, REGULAR_FSRS, FSRS_PLUS_OPTIMIZED, and FULLY_OPTIMIZED on synthetic 25k fixtures."
status: "Passed with limitations"
date: "2026-11-23"
---

# GATE-1B — Four-policy 25k / 10-day benchmark

- **Gate:** four policies evaluated on one snapshot/scenario/model with paired seeds and
  reported uncertainty; primary `E_D − E_B`; capacity allowed/used; no writes.
- **Artifact:** [`tests/performance/test_four_policy_benchmark.py`](../../../tests/performance/test_four_policy_benchmark.py),
  marker `gate1b`.
- **Compute budget:** 5 paired evaluation rollouts (declared pilot; ADR-0018 still open), one
  search rollout for Monte Carlo Policy D, and 1 rollout for the legacy comparability fixture.

## Fixtures

| Fixture | Cards | Due distribution | Purpose |
|---|---:|---|---|
| Staggered (primary) | 25,000 | 3,000 due within the 10 allowed days; 22,000 due after the exam | Leaves residual capacity for Policy C |
| Legacy all-due | 25,000 | All due on day 5 | Comparability with the original Gate 1 fixture |

Common: exam 2026-12-04, 10 allowed study days (2026-11-22…12-01), final two days blacked
out, 500 attempts/day, 5,000 total, equal weights, no new cards, one preset, generic fallback
grade model, seed `20261122`, paired by rollout index.

## Primary results (actual, 5 rollouts, 391.7 s)

| Policy | Expected recall | Attempts used | SE |
|---|---:|---:|---:|
| `NO_REVIEWS` | 21,665.44 | 0 | — |
| `REGULAR_FSRS` | 21,937.02 | 4,030 | 1.49 |
| `FSRS_PLUS_OPTIMIZED` | 22,126.42 | 5,000 | 6.11 |
| `FULLY_OPTIMIZED` | 22,328.85 | 5,000 | 4.92 |

| Comparison | Delta | 95% CI |
|---|---:|---|
| `regular_vs_none` | +271.57 | [268.66, 274.49] |
| `supplemental_vs_regular` | +189.40 | [179.34, 199.47] |
| **`optimized_vs_regular` (primary)** | **+391.83** | **[383.66, 400.01]** |
| `optimized_vs_none` | +663.41 | [653.76, 673.06] |
| `optimized_vs_supplemental` | +202.43 | [198.42, 206.43] |

All four policies started from the same snapshot; B/C/D recorded 5 rollouts and per-rollout
recalls. Policy D is the bounded Monte Carlo engine: it searched three ranking variants with one
search rollout and re-evaluated the selected variant with the five held-out rollouts. At this
seed the selected variant produced the same measured recall as the previous greedy D, so the
gate values are unchanged; that is not a general claim of equivalence. The dataset is synthetic,
the grade model is the uncalibrated fallback, and these are model estimates, not empirical gains.

## Legacy all-due fixture (1 rollout, 207.6 s)

| Policy | Recall | Attempts |
|---|---:|---:|
| `NO_REVIEWS` | 21,665.44 | 0 |
| `REGULAR_FSRS` | 21,885.68 | 2,500 |
| `FSRS_PLUS_OPTIMIZED` | 22,193.80 | 5,000 |
| `FULLY_OPTIMIZED` | 22,335.75 | 5,000 |

This fixture is structural comparability only; with one rollout it has no CI. It also shows
C using pre-due residual capacity before the all-due backlog arrives. The dedicated edge-case
suite covers B saturating from day 0.

## Evidence

- Every policy reports `attempts_allowed = 5,000`; per-day uses never exceed 500 and all days
  are allowed study days.
- Five comparisons are present; the primary denominator is `REGULAR_FSRS`.
- Probe result: a single 25k rollout is ~55 s; the Monte Carlo search adds three candidate
  searches, so the primary run took 391.7 s and the whole gate 606 s.
- The staggered fixture ran in an empty temporary working directory that remained empty; the
  snapshot fingerprint was unchanged.
- The legacy fixture's snapshot was also unchanged.
- Provenance: seed `20261122`, search seed `20261123`, `POLICY_SCHEMA_VERSION` `0.2.0`,
  `fsrs-core` 0.4.0, fallback grade model `fsrs_profile_defaults`, Policy D engine
  `monte_carlo_v1` with `best_found=True`.
- A five-rollout pilot is the current practical bound; ADR-0018 must set the release budget.
- Memory was not measured in this run; the test reports runtime only.

## Commands executed

```powershell
uv run ruff check .                    # All checks passed
uv run mypy src                        # 36 source files clean
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                                       # 406 passed
uv run pytest tests/performance -m slow
                                       # 4 passed (41.11s)
uv run pytest tests/performance/test_four_policy_benchmark.py -m gate1b -s --durations=3
                                       # 2 passed in 606.13s (primary 391.7s, legacy 207.6s)
```

## Limitations

- Synthetic fixtures and an uncalibrated grade model; no real-data validation.
- Five evaluation rollouts are a pilot budget; ADR-0018 must set the release budget. CIs are
  correspondingly wide.
- Policy D is a bounded finite-policy Monte Carlo search, not action-tree rollouts or a global
  optimum; it may lose to B or C. At this seed it matched the previous greedy recall.
- Memory use was not measured.
- The legacy fixture uses only one rollout and is not a CI-bearing comparison.
- No causal or cross-policy superiority claim follows from these model estimates.

## Status

**GATE-1B passed with limitations.** SLICE-08 Monte Carlo Policy D is complete; real
calibration remains blocked on reset-safe data.
