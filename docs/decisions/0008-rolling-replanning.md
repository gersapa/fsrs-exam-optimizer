---
title: "ADR-0008 — Rolling replanning from actual reviews only"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0008 — Rolling replanning from actual reviews only

- **Status:** Accepted
- **Date:** 2026-11-22

## Context

Simulated outcomes diverge from reality. A plan must adapt to completed reviews without
rewriting history.

## Decision

`rolling_replan` receives a refreshed snapshot and a progress ledger sourced from actual
review logs. It recalculates future decisions and unspent budgets only. All past actions,
attempts, and time usage are immutable. Stale planned actions for changed cards are discarded.

## Consequences

- The progress ledger must be idempotent; the same log ID cannot be charged twice.
- No simulated action may increment real usage.
- Plan staleness is detected by snapshot fingerprint and eligibility re-checks.
