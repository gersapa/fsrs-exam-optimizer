---
title: "ADR-0013 — Live submission mode and budget authority"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0013 — Live submission mode and budget authority

- **Status:** Accepted (2026-11-23; Option 1 first, Option 2 required later)
- **Proposal added:** 2026-11-23. The decision below is the owner's choice.

## Decision (2026-11-23)

**Option 1 first — advisory plan with an app-owned ledger and the normal review path.**
**Option 2 is required later, not optional.**

- The first user-visible mode is advisory: the optimizer recommends the next card, the app
  keeps the normal queue, submission path, and one-active-card rule; the app owns the
  `ProgressLedger` and enforces the additional optimizer budget in its UI/session facade.
- No new API route, session `source_kind`, schema migration, or review-path change for the
  first mode. Every candidate is re-checked for eligibility and snapshot freshness before
  display.
- The owner requires a later direct way to run reviews through the optimizer — an explicit
  optimizer session or an equivalent app-owned mode, eventually with authoritative
  all-attempt budget accounting. That is Option 2 and must be designed and gated separately;
  advisory is the first step, not the final mode.
- The `fsrs_cards` re-pin, F-01, and an app workstream remain prerequisites for any live
  behavior; this library stays read-only.

## Context

The application retired `exam_revision` and now has a read-only optimizer adapter in progress.
The optimizer remains a library: it never writes cards, `due`, or review logs, and a plan is
advisory until the user submits through the app.

Live mode must decide two linked questions:

1. **Who selects the next card?** The normal app queue, an explicit optimizer session, or the
   existing ahead/filtered modes.
2. **Who owns the hard budget?** The app's per-preset daily limits, a new optimizer ledger, or a
   combination.

Current application constraints (verified at HEAD `2e86b2c`; see
[`APP-PIN-01`](../tasks/slices/2026-11-23-APP-PIN-01-reverification.md)):

- `ReviewService`/`POST /v1/reviews` is the only authoritative submission path; no optimizer code
  may write S/D or review logs.
- The HTTP schema has no caller-supplied review timestamp; live reviews use the actual `now`.
- Review session items carry `source_kind` in `normal|weighted|ahead|filtered`; there is no
  optimizer value.
- Preset daily limits (`reviews_per_day`, `new_per_day`) are enforced by the normal session
  flow; they do not count every learning/relearning attempt as a global optimizer budget.
- One-active-session and plan-staleness rules already exist.
- F-01 (reset/sequence collision) remains open and blocks behavior fitting/live claims, though
  the read-only adapter avoids it by reading current card state only.
- The app may be in a dirty integration state; this ADR does not depend on uncommitted code.

## Options

### Option 1 — Advisory plan with an app-owned ledger (recommended first)

The optimizer returns a plan; the app shows one next-card recommendation but keeps the normal
queue and normal submission flow. The app persists the `ProgressLedger` and enforces the
optimizer's daily/total attempt caps in the UI/session facade. Every candidate is re-checked for
eligibility and snapshot freshness immediately before display.

- No new API route, session `source_kind`, schema migration, or review-path change.
- Legacy per-preset limits still apply; the optimizer budget is an additional, app-owned guard.
- Lowest risk and fastest path to a preview. It does not give the optimizer authoritative
  control of the whole session, so measured workload may be lower than the simulated plan.

### Option 2 — Explicit optimizer session and app-owned budget authority

Add a new session `source_kind` (name to be decided) and a session-scoped budget authority that
counts every submitted attempt, including learning/relearning. The app persists the plan and
ledger; the optimizer supplies ordering, and `rolling_replan` runs after each real rating or at
the chosen cadence.

- Gives the optimizer authoritative selection and budget accounting within the session.
- Requires app schema/API changes, session lifecycle work, one-active-session integration,
  statistics/export handling, and a migration decision.
- Highest fidelity, highest integration and rollback cost. It should follow, not precede, a
  successful advisory preview.

### Option 3 — Constrained ahead/filtered adapter

Reuse existing `ahead`/`filtered` session kinds and their claim-bypass behavior to present
optimizer-selected cards.

- Avoids a new session kind and is the smallest selection change.
- Reuses semantics intended for other user actions; budget authority remains ambiguous, and
  plan staleness/claims behavior is harder to explain.
- Suitable only as a temporary bridge, not as the long-term budget model.

## Evaluation

| Criterion | Option 1 | Option 2 | Option 3 |
|---|---|---|---|
| Review path unchanged | Yes | No | Partly |
| Hard all-attempt budget authoritative | App-owned, additional | Yes | Unclear |
| Schema/API change | None | Yes | None |
| Optimizer controls order | No | Yes | Partly |
| Rollback | Feature flag | Session migration/flag | Flag, but semantics leak |
| F-01 dependency | No for read-only plans | Still open for live claims | Still open |

## Recommendation (proposal, not accepted)

Adopt **Option 1** for the first preview and keep **Option 2** as the live-cutover target after
a clean app adapter, a realistic shadow run, and calibration evidence. Do not use Option 3 as
the long-term model; if it is used as a bridge, label it explicitly and keep the app's normal
limits in force.

This recommendation does not authorize code changes. The owner must accept the option and the
budget authority before SLICE-11 or any review-path work.

## Decision questions for the owner

1. Is the first user-visible mode advisory-only, or should the optimizer control the session?
2. Does the optimizer's global attempt cap replace, supplement, or defer to preset daily limits?
3. If a new session kind is chosen, what is its name and does it appear in exports/statistics?
4. Is the progress ledger a new app-owned table, or can it be derived from existing logs?
5. What is the live submission cadence: after each rating, each study day, manual, or hybrid
   (ADR-0014)?
6. How are stale or ineligible recommendations surfaced: discard silently, show a typed warning,
   or replan immediately?

## Library implications

No library change is required for Option 1: the app owns the ledger, calls `rolling_replan`, and
uses the selected policy's `daily_schedule`. Option 2 also keeps the library read-only; the app
adapter maps session state into `ProgressLedger` and maps the chosen policy into its plan store.
The library still must not submit ratings or persist plans.

## Consequences of leaving this open

Live integration and any claim that the optimizer changes real review behavior remain blocked.
Read-only shadow comparison, scenario work, and advisory preview scaffolding can continue.
