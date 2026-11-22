---
title: "ADR-0007 — Planning questions are scenario variables"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0007 — Planning questions are scenario variables

- **Status:** Accepted
- **Date:** 2026-11-22

## Context

Users ask different questions (forward plan, inverse workload, scenario comparison, new-card
allocation, replanning), but the underlying engine and contracts should stay the same.

## Decision

Exam instant, allowed days, blackout days, attempt/time caps, scope, objective, baseline,
replanning mode, and new-card allowance are explicit scenario fields. Orchestration composes
them; engines do not hard-code user policy.

## Consequences

- The same engine serves all public capabilities.
- Invalid combinations fail with typed errors, never silent defaults.
- New user questions become orchestration additions, not engine forks.
