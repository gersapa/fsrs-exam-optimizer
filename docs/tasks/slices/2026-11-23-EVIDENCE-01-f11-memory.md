---
title: "EVIDENCE-01 — F-11 dual retrievability parity and the 25k memory envelope"
summary: "Close F-11 and record the first Python memory measurement for the 25k workload."
status: "Complete"
date: "2026-11-23"
---

# EVIDENCE-01 — F-11 dual retrievability parity and the 25k memory envelope

- **Date:** 2026-11-23
- **Objective:** Close the recorded F-11 parity gap and the missing memory measurement without
  changing runtime behavior.
- **ADRs / requirements:** ADR-0003 (authoritative FSRS adapter), NFR-PERF-001,
  `08_VALIDATION` §8, F-11.
- **Workstream:** ADR decisions and objective weighting (ownership register).
- **Scope:** parity tests and the Gate-1 performance test; documentation and evidence.
- **Out of scope:** GATE-1B Monte Carlo memory measurement, native Rust memory, and any
  optimization or behavior change.

## F-11 — dual retrievability paths

`fsrs-full` 0.4.0 caches `factor` in `retrievability` and recomputes it in
`retrievability_at`. A new parity test compares both engine paths and both adapter paths over a
grid of stabilities (`0.5 … 1000`) and elapsed days (`0 … 365`) for REVIEW cards. All four
values agree to `1e-12`. F-11 is closed at this commit; the APP-PIN records remain historical
and are not rewritten.

## Memory measurement

`test_25k_benchmark_memory_envelope` runs the Gate-1 25k baseline + greedy workload under
`tracemalloc` in a separate slow test so the runtime gate is not distorted.

- Peak Python allocation: **113.4 MiB**.
- Ceiling: 4 GiB, a pathological-regression guard, not a performance promise.
- `tracemalloc` sees Python allocations only; native Rust memory is outside its view.
- GATE-1B (four-policy Monte Carlo) memory is still unmeasured; this closes the Gate-1 25k
  workload only.

## Files changed

- `tests/parity/test_fsrs_adapter.py` — `test_dual_retrievability_paths_agree_across_a_grid`.
- `tests/performance/test_25k_benchmark.py` — separate memory-envelope test with a printed peak.
- `docs/tasks/slice-roadmap.md`, `CLAUDE.md`, `docs/testing.md`, `docs/README.md`,
  `docs/tasks/slices/README.md` — status and index updates.

## Commands and actual results

```powershell
uv run ruff check .          # All checks passed!
uv run pytest tests/parity/test_fsrs_adapter.py -q          # 29 passed
uv run pytest tests/performance/test_25k_benchmark.py -m slow -s -q
                             # timing 21.6s; peak Python allocation 113.4 MiB
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                             # 498 passed
uv run pytest tests/performance -m slow   # 6 passed, 2 deselected
```

## Known limitations

- GATE-1B Monte Carlo memory remains unmeasured; measuring it requires another long benchmark
  run and is best combined with a clean re-run of its timing guard.
- The memory test duplicates the workload; the slow suite is now about two minutes.
- The 4 GiB ceiling is deliberately loose and is not a hardware envelope promise.

## Status

**Complete.** F-11 is closed; the Gate-1 memory gap is measured. Next unblocked candidates:
JSON Schema assets for the v1 DTOs, and the fuzz sensitivity preview if the engine exposes a
seedable draw.
