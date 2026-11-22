# 12 — Architectural decision record (ADR) index and open questions

These are **proposed decisions drawn from the conversation** unless marked otherwise. Coding agents should not silently treat unresolved items as approved production behavior.

## Adopted design direction
| ID | Decision | Rationale |
|---|---|---|
| ADR-001 | Independent installable library with public versioned contracts | Main app can use other optimizers unchanged |
| ADR-002 | Replaceable `ScheduleOptimizer` interface; Monte Carlo v1 | MC is an initial strategy, not the whole library |
| ADR-003 | Existing FSRS-6 is authoritative through adapter | Preserve parity and avoid competing memory algorithm |
| ADR-004 | Optimize expected exam-day recalled *card count* by default | Explicit measurable objective |
| ADR-005 | Read-only simulation; only app writes real reviews | Prevent artificial history and corrupted S/D |
| ADR-006 | Global cap measures every rating attempt including learning/relearning | Real 500/day resource constraint |
| ADR-007 | Days, blackouts, attempts, hours, target and new-card allowance are scenario variables | Same engine serves many planning questions |
| ADR-008 | Rolling replanning uses actual completed reviews; no retroactive changes | Adapt to outcomes, respect immutable history |
| ADR-009 | Compare lowest-RSD, greedy gain/cost and standard policy | Verify the value of MC beyond simple heuristics |
| ADR-010 | No database migration for first offline v0 | Existing logging reportedly sufficient |

## Open decisions to resolve before freezing API

### ADR-011 — Baseline definitions [RECOMMENDATION]
- **Recommended:** `NO_EXTRA_REVIEWS` = no new attempts between snapshot and exam; separately report `CONTINUE_STANDARD_POLICY` = simulate normal review selection under specified capacity. Never conflate them.
- Requires: which baseline is prominent in UI and percentage denominator.

### ADR-012 — Scheduling fuzz [OPEN]
- Options: deterministic fuzz off for optimization/test parity; realistic sampling of app fuzz in environment; always simulate exact app fuzz seed.
- Recommendation: start deterministic off and add environment sensitivity; document deviation from real submission behavior.

### ADR-013 — Real submission mode and budget authority [OPEN; blocks live integration, not offline v0]
- Options: advisory stream mode with app ledger; new session `source_kind`; controlled ahead/filtered mode.
- Must decide interactions with per-preset caps, active sessions, plan staleness, stats and existing APIs. No silent bypass.

### ADR-014 — Replan cadence [OPEN]
- Options: each actual rating, each day, manually, or hybrid cheap next-step + periodic full horizon.
- Recommendation: hybrid when compute cost is nontrivial, while returning last safe eligible recommendation only after state check.

### ADR-015 — Time budget admission [OPEN]
- Decide how sampled cost fits a hard cap: conservative upper quantile, deterministic estimate + runtime guard, or sequential time scheduling with stopping before next attempt. Must ensure no realized cap violations in tests.

### ADR-016 — New-card model and goal denominator [OPEN]
- Define candidate pool, first exposure/encoding time, first-rating distribution, per-card learning value, eligibility weighting and whether result counts only existing or introduced cards.
- Initial v0 recommendation: **no new cards**, feature gated until inputs verified.

### ADR-017 — Weighted high-yield objective [OPEN]
- Default `w=1` yields expected raw recalled count. Optional USMLE concept importance weighting needs source/selection and result units; cannot falsely label weighted value as number of actual cards.

### ADR-018 — Compute budget/performance [OPEN]
- Set max trajectories, action candidates, memory/CPU and interactive latency after benchmarks; do not assume 1,000 trajectories is cheap at 25k cards.

### ADR-019 — Model pooling, calibration and default behavior [OPEN]
- Confirm whether per-user only fitting, global priors or opt-in pooled models are allowed; required historical sample size must be determined empirically. Fall back gracefully and disclose calibration.

### ADR-020 — Validation strategy [OPEN]
- Define prospective evaluation for real recall gains, including test items outside training and possible clinical vignette transfer, rather than claiming success from simulation.

### ADR-021 — Package location, language and distribution [OPEN]
- Proposed Python library reusing Rust FSRS through existing Python adapter. Determine package name, workspace placement, semver and dependency version pin after examining current monorepo.

### ADR-022 — Time resolution at exam [OPEN]
- Existing RSD targets a study day; exam has a clock instant. Decide whether day-level retrievability resolution is acceptable or whether a verified finer model is required, without violating FSRS parity.

## Documentation maintenance rule
For any material decision, add an ADR record including: `status`, context, alternatives, chosen behavior, consequences, files/tests impacted, and revision date. Update contracts and acceptance tests together. Do not retroactively claim a speculative choice was present in app code.
