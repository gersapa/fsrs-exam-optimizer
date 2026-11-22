---
title: "ADR-0002 — Replaceable ScheduleOptimizer; Monte Carlo first"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0002 — Replaceable `ScheduleOptimizer`; Monte Carlo first

- **Status:** Accepted (design direction; not implemented)
- **Date:** 2026-11-22

## Context

Monte Carlo is the first strategy, but the product must not be locked to it. Greedy, DP, or
learned policies may be added or compared later.

## Decision

Define a single `ScheduleOptimizer` port. Greedy and Monte Carlo implement the same typed
result. Orchestration depends on the port, never on an engine class name. Engines decline
unsupported features with a typed `UnsupportedCapability`.

## Consequences

- Engine selection is configuration, not a code branch in orchestration.
- Contract tests must pass with at least two implementations.
- Algorithm-specific options live in an engine-specific namespace.
