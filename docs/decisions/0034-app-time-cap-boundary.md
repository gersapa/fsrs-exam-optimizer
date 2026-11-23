---
title: "ADR-0034 — App boundary for time caps in v0"
status: "Accepted"
date: "2026-11-23"
---

# ADR-0034 — App boundary for time caps in v0

- **Status:** Accepted (owner decision, 2026-11-23)
- **Relates to:** ADR-0015 (time caps unsupported in v0), ADR-0018 (work-unit budget plus
  optional compute deadline), and the app's ADR-0182.

## Context

The app's completion-program ADR-0182 proposes exposing `daily_time_cap_seconds` and
`total_time_cap_seconds` in the planner and passing them into `ExamScenario`. The optimizer's
accepted ADR-0015 keeps **review-time budgets unsupported in v0**: every engine and the
simulator reject a scenario with either review-time cap using `UnsupportedCapability`, because
there is no verified review-duration model or admission rule.

The optimizer does have a separate ADR-0018 **compute** budget: a deterministic work-unit cap
and an optional wall-clock `deadline_seconds` that bounds evaluation. That is not a review-time
budget and must not be presented as one.

## Decision

In v0 the application planner does **not** expose review-time caps.

- `daily_time_cap_seconds` and `total_time_cap_seconds` are hidden from the planner/API surface.
  If a caller supplies them directly, the optimizer fails closed with `UnsupportedCapability`.
- The app may expose attempt caps, allowed/blackout dates, and the separate optimizer compute
  settings (`work_unit_budget`, `deadline_seconds`) if its track needs them. Those must be
  labeled as evaluation budget, not study-time budget.
- Do not relabel the compute deadline as a review-time cap or silently convert a time cap into
  an attempt-only cap.
- Review-time admission remains deferred under ADR-0015 until a verified duration model and a
  new admission ADR exist.

## Consequences

- App ADR-0182 must be corrected in `fsrs_cards` before track B implements the planner fields;
  this optimizer repository does not edit the sibling.
- No optimizer code change is required: the existing typed refusal is the contract.
- Users cannot set a study-time budget in the first release; they can still set attempt caps
  and, where exposed, the evaluation deadline.
- Time admission remains a future slice with its own decision and tests.

## Evidence

- Optimizer ADR-0015: review-time caps unsupported; `UnsupportedCapability` in the engines and
  simulator.
- Optimizer ADR-0018: work-unit budget and optional compute deadline are separate and labeled.
- App completion-program ADR-0182: planner time-cap fields; requires correction after this
  decision.
- Owner decision, 2026-11-23: "keep unsupported, hide fields."
