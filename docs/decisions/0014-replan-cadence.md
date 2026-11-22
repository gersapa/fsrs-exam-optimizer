---
title: "ADR-0014 — Replan cadence"
status: "Open"
date: "2026-11-22"
---

# ADR-0014 — Replan cadence

- **Status:** Open
- **Date:** 2026-11-22

## Options

Each actual rating, each study day, on manual request, or a hybrid of a cheap next-step
surrogate plus periodic full-horizon optimization.

## Recommendation

Hybrid when compute cost is nontrivial. Return the last safe eligible recommendation only
after re-checking card state and fingerprint.
