---
title: "GATE-1B-MEMORY — four-policy 25k memory measurement"
summary: "Measure the GATE-1B Monte Carlo Python allocation peak with a one-rollout proxy."
status: "Complete"
date: "2026-11-23"
---

# GATE-1B-MEMORY — four-policy 25k memory measurement

- **Date:** 2026-11-23
- **Objective:** Close the last recorded performance-evidence gap: GATE-1B timing existed but
  memory use did not.
- **ADRs / requirements:** ADR-0018, NFR-PERF-001, `08_VALIDATION` §8.
- **Scope:** one new `gate1b`-marked performance test; documentation and evidence.
- **Out of scope:** native Rust memory, a full five-rollout memory run, and any SLO.

## Method

`test_gate_1b_memory_envelope` runs the staggered-due 25k fixture through all four policies with
one evaluation rollout under `tracemalloc`, in a separate test so the timed GATE-1B benchmark is
not distorted. It asserts the four-policy contract (`_assert_common`) and a 4 GiB
pathological-regression ceiling.

## Result

- **Peak Python allocation: 55.6 MiB** (one-rollout memory proxy).
- `tracemalloc` sees Python allocations only; native Rust memory is outside its view. The value
  is a floor, not total process memory.
- The test passed (`1 passed` in the focused run).

Context: the Gate-1 greedy 25k workload measured 113.4 MiB earlier. GATE-1B allocates less
because its evaluation is dominated by per-rollout compact state and it used one rollout; the
five-rollout production run will allocate more in total but its peak is expected to be similar
because rollouts are sequential.

## Timing is unchanged and still environment-sensitive

This slice does not change selection or runtime. The earlier GATE-1B re-run remains on record:
the legacy all-due case passed (219.1 s), the staggered case exceeded its 600 s wall-clock guard
at 741.4 s with policy numbers identical to the recorded run.

## Files changed

- `tests/performance/test_four_policy_benchmark.py` — `test_gate_1b_memory_envelope`.
- `docs/architecture/08_VALIDATION.md`, `docs/testing.md`, `docs/tasks/slice-roadmap.md`,
  `CLAUDE.md`, `docs/README.md`, `docs/tasks/slices/README.md`.
- A `ProgressLedger` JSON Schema and example are staged in the working tree from the next
  contract increment and are not part of this evidence.

## Commands and actual results

```powershell
uv run ruff check .          # All checks passed!
uv run pytest tests/performance/test_four_policy_benchmark.py -m gate1b -k memory -s -q
                             # 1 passed; GATE-1B memory: peak Python allocation 55.6 MiB
```

## Known limitations

- One rollout is a proxy, not the five-rollout production memory profile.
- Native memory is unmeasured; a process-level RSS measurement remains a future option.
- No performance SLO is declared from these numbers.

## Status

**Complete.** Timing and Python memory have both been measured for GATE-1B.

**Correction (2026-11-23, clean release run):** the staggered wall-clock failure recorded here
was environment-sensitive. A quiet-machine run passed all three GATE-1B tests — staggered
454.5 s (< 600), legacy 190.5 s (< 240), memory proxy 55.5 MiB — and a five-rollout memory
profile measured 61.7 MiB, with identical policy numbers. See
[`GATE-1B-RELEASE-RUN`](2026-11-23-GATE-1B-release-run.md).
