---
title: "ADR-0018 — Compute budget and performance envelope"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0018 — Compute budget and performance envelope

- **Status:** Accepted (2026-11-23; work-unit budget + optional time guard)
- **Proposal added:** 2026-11-23. The decision below is the owner's choice.

## Decision (2026-11-23)

**Deterministic work-unit budget as the primary cap, plus an optional wall-clock guard, both
configured by the app.**

- `work_unit_budget` caps simulated review attempts. The same cap applies to every rollout so
  paired policy comparisons stay fair and reproducible; a run that hits it stops that rollout
  early and is marked partial.
- `deadline_seconds` is an optional wall-clock guard exposed as an app setting. It bounds the
  evaluation by stopping further rollouts once the deadline passes. A deadline-truncated result
  is explicitly not reproducible across machines and is labeled as such.
- Both settings default to `None`, preserving today's behavior. They live on the optimizer and
  policy-comparison options so the app can set them per job.
- Results report work used and allowed, the termination reason (`completed`,
  `work_unit_budget`, or `deadline`), whether the run was truncated, and `best_found`. A
  truncated result is never presented as a full search or a global optimum.
- The same budget policy applies to every stochastic policy (ADR-0029 fairness). The
  deterministic greedy engine explains that a stochastic search budget does not apply.

## Context

The benchmark is 25k cards over 10 study days with 500 attempts/day. The bounded Monte Carlo
engine evaluates finite ranking variants with separate search and evaluation seeds. Current
controls are rollout counts (`search_rollouts`, `evaluation_rollouts`) and seeds; there is no
wall-clock deadline or transition-count budget.

GATE-1B measured the 25k four-policy benchmark at roughly 391.7 s for the Monte Carlo primary
and 207.6 s for the legacy comparison on the development machine. That is a batch envelope, not
an interactive latency guarantee.

## Options

### Option 1 — Fixed rollout counts only (current)

Document the default counts and machine envelope; callers raise them for release evidence.

- Reproducible for a seed and options; simple.
- Runtime varies with hardware and card population; no hard stop.
- An interactive caller can accidentally request an expensive search.

### Option 2 — Wall-clock deadline

Stop when a deadline is reached and return a partial result with
`status=partial`, `best_found=True`, and a termination reason.

- Bounds latency on any machine.
- Makes exact reproducibility conditional on the machine and load; must not claim the same
  result as an unbounded run.
- Needs clear semantics for work already in progress.

### Option 3 — Deterministic work-unit budget

Cap candidate evaluations/transitions (and rollouts) rather than seconds; optionally add a
wall-clock guard.

- Reproducible partial results across machines.
- Requires instrumenting the simulator/search with a work counter.
- Budget units must be documented and tested.

### Option 4 — Hybrid (recommended)

Use deterministic work units as the primary budget, plus an optional wall-clock guard for
interactive use. Always report `best_found`, budget used, termination reason, and whether the
result was truncated. Keep batch and interactive profiles separate.

## Recommendation (proposal, not accepted)

Adopt a deterministic work-unit budget with explicit rollout counts, and add a wall-clock guard
only for interactive callers. Do not present a truncated result as globally optimal. Publish a
batch profile (GATE-1B envelope) and an interactive profile with a much smaller search.

## Decision questions for the owner

1. What are the target batch and interactive runtimes?
2. What memory ceiling is acceptable for 25k cards?
3. Is a wall-clock-truncated result acceptable, or must results be reproducible by work units?
4. What is the default candidate shortlist and rollout count?
5. How should partial results be labeled in the app?
6. Which hardware/profile defines the published envelope?

## Library implications

`OptimizerOptions` already carries rollout counts and seeds; `OptimizationBudgetExceeded` and
`best_found` exist. A work-unit counter and optional deadline would be additive. The four-policy
comparison must apply the same budget policy to every stochastic policy so ADR-0029 fairness
holds.

## Consequences of leaving this open

Default runs remain bounded by rollout counts but have no declared latency or memory envelope;
interactive use must stay conservative, and release claims must cite measured commands and
hardware.
