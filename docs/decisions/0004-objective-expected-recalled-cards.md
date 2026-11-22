---
title: "ADR-0004 — Objective is expected exam-day recalled cards"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0004 — Objective is expected exam-day recalled cards

- **Status:** Accepted
- **Date:** 2026-11-22

## Context

Users need a measurable allocation objective under a fixed exam instant.

## Decision

The default objective is `J(π) = E_π[Σ wᵢ · Rᵢ(T)]` with default `wᵢ = 1`, so units are
expected cards recalled. The result also reports the per-card RSD distribution and the
confidence interval of the simulated mean.

## Consequences

- Weighted objectives are a separate open decision (ADR-0017).
- "Optimized" means best found within the search budget, never a certified global optimum.
- Model-based recall is not a claim about exam scores or clinical accuracy.
