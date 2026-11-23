---
title: "ADR-0022 — Time resolution at the exam instant"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0022 — Time resolution at the exam instant

- **Status:** Accepted (2026-11-23; Option 1)
- **Proposal added:** 2026-11-23. The decision below is the owner's choice.

## Decision (2026-11-23)

**Option 1 — study-day resolution for v0.**

- `terminal_recall` keeps the study-day convention: `retrievability_at` for REVIEW cards,
  engine retrievability for LEARNING/RELEARNING, and `0.0` for NEW.
- Results disclose the approximation with an `exam_time_resolution` warning; the exam clock
  time inside the study day is not modeled.
- Exact-clock retrievability (Option 2) and an exact-time sensitivity band (Option 3) are
  deferred until users show a decision-relevant sensitivity to the exam clock time.

## Context

The scenario has an exact timezone-aware `exam_at`, but the memory model and the application's
RSD primitive work in **study days**. `terminal_recall` uses:

- `retrievability_at(card, exam_at, preset)` for REVIEW cards, which resolves elapsed time by
  study-day rules;
- engine `retrievability` from simulated S/D for LEARNING/RELEARNING;
- `0.0` for NEW cards (ADR-0026).

The objective therefore uses day-level resolution at the exam instant. Reviews are never
scheduled at or after `exam_at`, and the study-day calendar excludes the exam day when its start
is at/after the exam.

## Options

### Option 1 — Study-day resolution (current)

Keep the day-level RSD/elapsed convention and report that `exam_at` is evaluated with the
study-day approximation.

- Matches the authoritative engine and the app's RSD semantics; no new model.
- May mis-rank cards when the exam clock time is far from the study-day boundary or when two
  cards have very different last-review times.

### Option 2 — Exact clock-instant retrievability

Add a primitive that computes retrievability at the exact `exam_at` using fractional elapsed
time, for every state where it is defined.

- Removes the day-level approximation for REVIEW cards.
- Must be validated against FSRS parity; the authoritative engine may not expose this primitive,
  and learning/relearning states still need a state-specific rule.
- Changes policy comparisons and run IDs; needs a schema/version decision.

### Option 3 — Hybrid with sensitivity reporting

Keep the study-day model for decisions but report an exact-time sensitivity band where the
engine can compute it, and label the approximation in results.

- Preserves parity and current decisions; exposes uncertainty.
- Adds diagnostics without changing selection; still needs a second computation path.

## Recommendation (proposal, not accepted)

Keep **Option 1** for v0. Document `exam_at` versus the exam study day, and report the
approximation in warnings/provenance. Consider Option 3 only if users show a decision-relevant
sensitivity to the exam clock time. Do not introduce a second memory model without parity
evidence.

## Decision questions for the owner

1. Is day-level resolution acceptable for the first release?
2. What error/sensitivity threshold would require an exact model?
3. Which card states need exact-time handling?
4. Should an exact-time sensitivity band be reported even if selection stays day-level?
5. Does a finer model change the primary `E_D − E_B` comparison or only diagnostics?

## Library implications

No change while Option 1 is in force. `terminal_recall` and `retrievability_at` remain the
authority. Option 2/3 would add a memory-model primitive, parity tests, provenance fields, and a
versioned change to comparison outputs.

## Consequences of leaving this open

All results remain day-level approximations at the exam instant; this must be disclosed, but it
does not block attempt-based planning, rolling replanning, or the four-policy comparison.
