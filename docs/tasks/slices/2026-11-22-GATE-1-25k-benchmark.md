---
title: "Gate 1 — Offline 25k / 10-day benchmark"
summary: "The 25,000-card, 12-day exam benchmark runs offline with feasible plans, provenance, and zero writes."
status: "Passed"
date: "2026-11-22"
---

# Gate 1 — Offline 25k / 10-day benchmark

- **Date:** 2026-11-22
- **Gate:** transition-plan Phase 1 / Gate 1: the 25k/10-day benchmark runs offline; results
  carry engine version, seed, parameter hash, and snapshot fingerprint; no writes.
- **Requirement IDs / ADRs:** REQ-SIM-001, REQ-BUD-001, ADR-0005, ADR-0006, ADR-0011,
  ADR-0026.
- **Artifact:** [`tests/performance/test_25k_benchmark.py`](../../../tests/performance/test_25k_benchmark.py),
  marked `slow`; part of the release gate.

## Benchmark definition

| Input | Value |
|---|---|
| Cards | 25,000 synthetic REVIEW cards, one preset, equal weights |
| Exam instant | 12 days after plan start (2026-12-04T16:00Z) |
| Allowed study days | 10 (2026-11-22 … 2026-12-01) |
| Blackouts | Final two days (2026-12-02, 2026-12-03) |
| Attempt cap | 500/day, 5,000 total |
| New cards | None (policy `none`) |
| Seed | 20261122 (recorded; the greedy engine is deterministic) |

Card stability cycles 2–26 days and difficulty 3.0–7.9 deterministically by index. The
fixture is synthetic and contains no user data.

## Results (actual)

`uv run pytest tests/performance -m slow -s --durations=3`:

```text
Gate 1 25k benchmark: baseline+greedy in 18.4s
2 passed in 21.84s
19.39s call  test_25k_10day_benchmark_runs_offline_with_provenance
```

| Metric | Value |
|---|---|
| Status | `feasible` |
| Planned days | 10 |
| Planned attempts | 5,000 (500/day, every day exactly at cap) |
| No-extra-review weighted recall | 21,665.44 |
| Optimized weighted recall | 22,599.87 |
| Delta | +934.43 (+4.31%) |
| Eligible / unselected / unlearned | 25,000 / 20,000 / 0 |
| Runtime | 18.4 s (baseline + greedy) |
| Peak traced memory | 117.5 MB (separate `tracemalloc` run; tracing overhead included) |
| Run ID | `run-35e28c032e0bfee0` |
| Snapshot fingerprint | `00233ddc6904378a0d92189ba76399a6dbc75a9af7ca2044cedb9063bbd44322` |

The recall values are synthetic model estimates from a deterministic Good-outcome proxy; they
are **not** a real-world forecast or a claim of measured improvement.

## Provenance and no-write evidence

- `engine_id = greedy_v1`, `engine_version = 0.1.0`;
  `memory_model_id = fsrs_core`, `memory_model_version = 0.4.0`; `seed = 20261122`;
  `snapshot_fingerprint` matches the input; preset parameter hash is carried in diagnostics.
- The snapshot fingerprint is unchanged after the run; the benchmark executes in an empty
  temporary working directory that remains empty (no files, journals, or caches).
- The read-only SQLite integration test and the import-boundary tests remain green.

## Policy comparison status

This gate compares `no_extra_reviews` against the greedy gain-per-attempt engine. The due
policy, lowest-RSD policy, and Monte Carlo search from the benchmark specification are not
implemented yet (SLICE-06+), so no cross-policy conclusion is claimed.

## Commands executed

```powershell
uv run ruff check .                          # All checks passed
uv run mypy src                              # Success: 20 source files
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration
                                             # 325 passed
uv run pytest tests/performance -m slow      # 2 passed (22.99s)
```

## Known limitations

- Synthetic fixture, not real data; the application database remains reported as 0 bytes.
- Deterministic Good-outcome episodes only; failures and their relearning attempts are not
  modeled.
- One engine family; no due/lowest-RSD/Monte Carlo comparison yet.
- Runtime and memory are machine-specific; the test only guards a generous 180 s bound.

## Status

**Gate 1 PASSED (2026-11-22).** Phase 1 (SLICE-01–05) is complete; SLICE-06 (stochastic event
simulator) is next.
