---
title: "ADR-0003 — Existing FSRS-6 is authoritative through an adapter"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0003 — Existing FSRS-6 is authoritative through an adapter

- **Status:** Accepted
- **Date:** 2026-11-22

## Context

The application already depends on `fsrs_core` from `D:\_Projects\Kuremo\fsrs-full` for S/D,
state/step, elapsed-day handling, and next memory state. A second implementation would drift.

## Decision

Wrap the existing pure engine through a `MemoryModel` port. The library owns no FSRS formulas.
Parity is measured against the verified `fsrs-full` checkout (`master` @ `6c2670a` as of
2026-11-22).

## Consequences

- Every transition used in simulation must match the sibling engine for all ratings, states,
  and relevant elapsed-day cases.
- Upgrading the sibling requires re-running parity tests.
- No online or generic FSRS-6 is an integration target.
