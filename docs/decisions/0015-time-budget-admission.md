---
title: "ADR-0015 — Time-budget admission"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0015 — Time-budget admission

- **Status:** Accepted (2026-11-23; keep unsupported in v0)
- **Proposal added:** 2026-11-23. The decision below is the owner's choice.

## Decision (2026-11-23)

**Keep time caps unsupported in v0; revisit the feature later.**

- Attempt-based planning remains the only supported hard budget. A scenario that supplies
  `daily_time_cap_seconds` or `total_time_cap_seconds` fails closed with
  `UnsupportedCapability` in every engine and the simulator; it is never silently converted
  into an attempt-only cap.
- `ProgressLedger.seconds_used_by_study_day` is recorded but does not constrain a plan and
  carries an explicit ignored-seconds warning.
- A future time admission slice is **left for review**. It requires a verified review-duration
  model, a declared admission rule (recommended: sequential stop-before-next plus a
  conservative guard), and answers to the decision questions below. No code is authorized
  until then.

## Context

The current simulator rejects `daily_time_cap_seconds` and `total_time_cap_seconds` with
`UnsupportedCapability`. `ProgressLedger.seconds_used_by_study_day` is recorded but does not
constrain a plan. There is still no verified duration distribution for reviews or
learning/relearning attempts.

A time budget is harder than an attempt budget because cost is known only after the grade and
the transition. Admission must be conservative without pretending a completed review took zero
time.

## Options

### Option 1 — Conservative upper-quantile admission

Before an attempt, require an estimated upper bound (for example a high quantile of the cost
distribution) to fit the remaining daily and total time. If it does not fit, stop the day.

- Never violates the realized cap if the upper bound is valid.
- May leave usable capacity unused and can stop early on uncertain estimates.
- Needs a defensible duration model and quantile choice.

### Option 2 — Deterministic estimate with a runtime guard

Admit using a point estimate; if the realized duration would exceed the cap, stop before the
next attempt and record the attempted-but-not-completed state according to a declared rule.

- Uses capacity more fully in expectation.
- Requires an explicit semantics for an attempt that starts but cannot finish; that is a real
  user-facing event, not a simulation detail.
- Risk of cap violation if the guard is applied after the cost is already incurred.

### Option 3 — Sequential stop-before-next

Process actions in order and admit the next attempt only if its modeled cost fits; otherwise
stop the day. No precomputed schedule is treated as guaranteed.

- Simple and honest for an advisory plan.
- Still needs a cost model; without one, must fail closed.
- May interact with learning/relearning steps that cannot be deferred.

### Option 4 — Hybrid (recommended when a model exists)

Use a deterministic estimate for ordering/admission, a conservative guard for the hard cap,
and an explicit fallback flag when no duration model exists. Never silently convert a time cap
into an attempt-only cap.

## Recommendation (proposal, not accepted)

Keep time caps **unsupported by default** in v0. Enable them only after a duration model is
verified, using sequential stop-before-next admission plus a conservative guard. If a scenario
requests time caps without a model and without an explicit fallback, return
`UnsupportedCapability`. This preserves the current truthful behavior.

## Decision questions for the owner

1. Is the time cap a hard user-facing limit or a planning target?
2. What duration model and upper quantile are acceptable?
3. What happens when an attempt starts but cannot complete within the cap?
4. Does a daily time cap or a total time cap take precedence when both are set?
5. Is a fallback mode allowed, and what does it disclose?
6. Should time used by abandoned/cancelled attempts count?

## Library implications

The simulator needs a duration/cost port and an admission policy; `PolicyResult` already has
`time_used_seconds`/`time_allowed_seconds`. `ProgressLedger.seconds_used_by_study_day` can then
reduce remaining time caps. Until this ADR is accepted, the current typed refusal is the safe
behavior.

## Consequences of leaving this open

Time-cap scenarios remain unsupported; attempt-based planning, rolling replanning, and the
four-policy comparison continue unchanged.
