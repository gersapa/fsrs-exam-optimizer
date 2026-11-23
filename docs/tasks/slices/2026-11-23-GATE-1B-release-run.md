---
title: "GATE-1B-RELEASE-RUN — clean timing and five-rollout memory"
summary: "All three GATE-1B tests pass on a quiet machine; five-rollout memory measured."
status: "Complete"
date: "2026-11-23"
---

# GATE-1B-RELEASE-RUN — clean timing and five-rollout memory

- **Date:** 2026-11-23
- **Objective:** Close the environment-sensitive GATE-1B timing gap and record the full
  five-rollout memory profile.
- **ADRs / requirements:** ADR-0018, ADR-0029, NFR-PERF-001, `08_VALIDATION` §8.
- **Scope:** performance evidence and a reusable measurement script; no runtime change.
- **Out of scope:** native Rust memory, SLO declaration, and real-data validation.

## Clean GATE-1B run

Command: `uv run pytest tests/performance/test_four_policy_benchmark.py -m gate1b -s -q`

| Test | Result | Guard |
|---|---|---|
| Staggered-due 25k, 5 rollouts | **454.5 s** | < 600 s — pass |
| Memory proxy, 1 rollout | **55.5 MiB** peak Python | < 4 GiB — pass |
| Legacy all-due 25k, 1 rollout | **190.5 s** | < 240 s — pass |

All three tests passed. Policy numbers are identical to the recorded GATE-1B evidence:
`E_D − E_B = 391.83`, CI `[383.66, 400.01]`; legacy `E_D − E_B = 450.07`. This resolves the
earlier staggered failure at 741.4 s as environment/load, not a regression.

## Five-rollout memory profile

Command: `uv run python scripts/measure_gate1b_memory.py`

- Peak Python allocation: **61.7 MiB** (5 rollouts, staggered fixture, seed 20261122).
- Instrumented elapsed: 1690.6 s — `tracemalloc` overhead makes this **not** a timing
  measurement; the clean timing above is authoritative.
- Native Rust memory is outside `tracemalloc`'s view; the value is a floor.

## Files changed

- `scripts/measure_gate1b_memory.py` (new, reusable five-rollout memory measurement).
- `docs/architecture/08_VALIDATION.md`, `docs/testing.md`, `CLAUDE.md`,
  `docs/tasks/slice-roadmap.md`, `docs/README.md`, `docs/tasks/slices/README.md`.
- Correction appended to `2026-11-23-GATE-1B-memory.md` (append-only).

## Known limitations

- The 454.5 s timing is machine-specific and should be re-measured on release hardware.
- The five-rollout memory run is instrumented and slow; use it for memory, not timing.
- Native memory and a declared SLO remain out of scope.

## Status

**Complete.** GATE-1B is fully green on a quiet machine with timing and memory evidence.
