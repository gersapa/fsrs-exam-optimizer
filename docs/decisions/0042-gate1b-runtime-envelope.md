---
title: "ADR-0042 — GATE-1B runtime envelope after expected-value greedy"
status: "Accepted"
date: "2026-11-24"
---

# ADR-0042 — GATE-1B runtime envelope after expected-value greedy

- **Status:** Accepted (2026-11-24)
- **Context:** ADR-0041 (expected-value greedy `greedy_v2`), ADR-0018 (compute budget),
  NFR-PERF-001.
- **Decision owner:** project owner; release validation requested on 2026-11-24.

## Context

`greedy_v2` (ADR-0041) integrates the grade distribution over the first attempt and follows
the Good continuation from each outcome. That is intentionally more expensive than the old
deterministic-Good valuation. The 25k single-plan guard still passes (124.1 s isolated,
< 180 s), but the five-rollout GATE-1B comparison now takes longer:

| Gate test | Old guard | Measured (quiet machine, 2026-11-24) |
|---|---:|---:|
| Staggered 25k, 5 rollouts | 600 s | **810.1 s** |
| Legacy all-due 25k, 1 rollout | 240 s | **282.9 s** |
| GATE-1B memory proxy | 55.5 MiB historical | **56.0 MiB** |

An earlier 25k slow-suite run measured 204 s while another app session was running tests; the
isolated rerun was 124.1 s. The GATE-1B timings above were measured after the app worktree was
committed and quiet.

## Decision

Raise the two GATE-1B wall-clock guards to **900 s** (staggered) and **360 s** (legacy) so the
guard still catches pathological regressions without failing on the intended expected-value
semantics. These remain guards, not targets or SLOs. The 25k single-plan 180 s guard, the
memory ceiling, and all correctness/zero-write assertions are unchanged.

## Alternatives

1. **Keep the old guards and fail 0.2.0.** Rejected: the release would be blocked on an
   intentional semantics change, not a defect.
2. **Reduce GATE-1B rollouts.** Rejected: it weakens the paired uncertainty evidence.
3. **Optimize the repeated deterministic planning first.** Preferred but larger: cache or
   analytically solve the episode valuation, or separate deterministic planning from rollout
   simulation. Recorded as future work; see `FUTURE-GREEDY-EXACT-EPISODE` and the performance
   follow-up.

## Consequences

- 0.2.0 can be released with the expected-value engine and honest timing evidence.
- The guards no longer encode the pre-0.2.0 runtime. A future optimization should tighten
  them again when it lands.
- Any machine-dependent timing remains a guard; correctness, memory, and reproducibility
  tests are unchanged.
