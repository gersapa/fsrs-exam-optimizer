---
title: "ADR-0014 — Replan cadence"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0014 — Replan cadence

- **Status:** Accepted (2026-11-23; Option 4 hybrid)
- **Proposal added:** 2026-11-23. The decision below is the owner's choice.

## Decision (2026-11-23)

**Option 4 — cheap next-card decisions with periodic full replans.**

- After each real rating: update the ledger, re-check eligibility and snapshot freshness, and
  choose the next card with a cheap surrogate (existing plan order, greedy gain, or Policy B
  ordering). The next card never waits for a full Monte Carlo search.
- Run a full `rolling_replan` asynchronously at study-day start, on an explicit user request,
  after a material snapshot/scenario change, and/or after a bounded number of attempts.
- If a full replan is running, serve the last safe plan only after re-validation; if it is
  stale or the budget is exhausted, fall back to ordinary due scheduling.
- Explicit service targets (next-card latency, full-replan budget/timeout, maximum plan age)
  are app-side settings to be fixed before SLICE-11. The library remains cadence-agnostic and
  runs no background service.

## Context

`rolling_replan` accepts a refreshed snapshot and a `ProgressLedger`, then re-evaluates the
requested policies on the remaining horizon. Its cost is not uniform:

- a deterministic `NO_REVIEWS` projection or greedy next-card surrogate is cheap;
- `REGULAR_FSRS`/`FSRS_PLUS_OPTIMIZED` require simulation rollouts;
- `FULLY_OPTIMIZED` uses bounded Monte Carlo search plus held-out evaluation, and the 25k
  GATE-1B run took minutes, not milliseconds.

The application presents one active card at a time. Replanning after every rating would give
the freshest plan but cannot synchronously run a full 25k Monte Carlo search between two
ratings. Replanning only once per day is cheaper but can be stale after an unexpected lapse,
scope change, or budget change.

## Options

### Option 1 — After every real rating

Run a full `rolling_replan` after each submitted review.

- Highest freshness; the next card always reflects the latest memory state and ledger.
- Highest compute and latency; likely unacceptable for 25k cards with Monte Carlo.
- Failure mode: slow or unavailable optimizer blocks the next card unless a fallback is used.

### Option 2 — Once per study day

Run a full plan at the start of each study day; use the stored order for that day.

- Predictable batch cost; simple operations; easy to cache and explain.
- A lapse, early finish, suspension, or cap change can invalidate the afternoon plan.
- The app must still re-check eligibility and fingerprint before every offered card.

### Option 3 — Manual only

The user explicitly requests a plan or replan.

- Minimum compute and full user control; useful for preview and debugging.
- Highest staleness risk and poorest adaptation to real outcomes.

### Option 4 — Hybrid (recommended)

Use a cheap deterministic next-card decision between full replans:

- after each rating, update the ledger and re-check eligibility/fingerprint;
- choose the next card with a cheap surrogate (existing plan order, greedy gain, or Policy B
  ordering) rather than a full Monte Carlo search;
- run full `rolling_replan` asynchronously at study-day start, on an explicit user request, on
  a material scenario/snapshot change, or after a bounded number of attempts;
- if a full replan is running, keep serving the last safe plan only after re-validation; if it
  is stale or the budget is exhausted, fall back to ordinary due scheduling.

This separates **next-action latency** from **plan quality**. It matches ADR-0013 Option 1
(advisory, app-owned ledger) and remains compatible with a later explicit optimizer session.

## Evaluation

| Criterion | Every rating | Daily | Manual | Hybrid |
|---|---|---|---|---|
| Plan freshness | Highest | Medium | Lowest | High |
| Compute per rating | Highest | Low | None | Low surrogate |
| Full-search latency on critical path | Yes | No | No | No |
| Handles unexpected lapses | Yes | Delayed | No | Yes, surrogate |
| Implementation complexity | Medium | Low | Low | Medium |
| Stale-plan risk | Low | Medium | High | Low with re-checks |

## Recommendation (proposal, not accepted)

Adopt the **hybrid** cadence. Set explicit service-level targets before implementation:

- next-card surrogate target latency (for example, well under the interaction budget);
- full replan budget and timeout, with cancellation;
- maximum plan age and the fallback path;
- whether the full replan is triggered by day start, N attempts, material change, or a mix.

A full Monte Carlo replan must never be required to answer the next-card request. If no fresh
full plan exists, the app should serve a validated cheap decision or the ordinary queue.

## Decision questions for the owner

1. What is the acceptable next-card latency and the acceptable full-replan latency?
2. Which triggers require a full replan: every study day, every N attempts, material change,
   manual request, or a combination?
3. Should the full replan run only in an app-managed background job?
4. What is the maximum age of a served plan before it is treated as stale?
5. Which policy supplies the cheap surrogate between full replans?
6. If the optimizer is unavailable, does the app fall back to ordinary due scheduling or hold?
7. How are stale or superseded recommendations surfaced to the user?

## Library implications

No library change is required. `rolling_replan` already accepts any cadence, `ProgressLedger`
round-trips through JSON, and each `PolicyResult` carries an advisory `daily_schedule`. The app
owns scheduling, caching, cancellation, and the fallback path. The library must not run an
autonomous background service.

## Consequences of leaving this open

The app can run read-only shadow comparisons and a manual/day-start preview, but cannot make a
production cadence claim or measure end-to-end freshness. ADR-0013 live mode and SLICE-11
remain blocked on the combined decision.
