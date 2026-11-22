---
title: "ADR-0016 — New-card model and goal denominator"
status: "Open"
date: "2026-11-22"
---

# ADR-0016 — New-card model and goal denominator

- **Status:** Open
- **Date:** 2026-11-22

## Required definitions

Candidate pool, first-exposure and encoding time, first-rating distribution, per-card
learning value, eligibility weighting, and whether the denominator counts existing cards only
or also introduced cards.

## Recommendation for v0

No new cards. Gate the feature until the pool and first-learning cost model are verified.
A request without them returns `unsupported`/`insufficient_data`, never fabricated gains.
