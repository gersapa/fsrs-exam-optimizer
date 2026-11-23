---
title: "ADR-0017 — Weighted high-yield objective"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0017 — Weighted high-yield objective

- **Status:** Accepted (2026-11-23; Option 1)
- **Proposal added:** 2026-11-23. The decision below is the owner's choice.

## Decision (2026-11-23)

**Option 1 — no weighting in v0.** Every eligible card keeps weight `1`; results are raw
expected recalled cards and no high-yield claim is authorized.

- The weighted-selection plumbing stays in place for future development: per-card
  `CardMemoryState.weight`, the scenario default, weighted aggregation, and the enforced rule
  that a zero-weight card never consumes an attempt.
- Option 2 (explicit, auditable caller-supplied weights) is the future path once a trusted
  source exists. Option 3 (performance-estimated yield) waits for reset-safe data and
  ADR-0019/0020 evidence.
- The application's 1–5 `card_priorities` must never be treated as objective weights.

## Context

The objective is `E[Σ w_i · R_i(T)]`. The default `w = 1` yields expected raw recalled
cards. A USMLE concept-importance weighting needs a source, a selection method, and a
denominator that stays identical across all four policies (ADR-0029).

The plumbing already exists: `CardMemoryState.weight` overrides
`Objective.default_card_weight` (`domain/objective.py::card_weight`), the baseline and simulator
report weighted and unweighted totals separately, and selection now uses weighted marginal gain
(2026-11-23). What is undecided is **where high-yield weights come from** and whether weighted
units may be presented as cards.

The application's `card_priorities.priority` (1–5) is a UI ordering aid, not a calibrated
objective weight. The audit did not establish a concept-importance source.

## Constraints

- Weighted value must not be labelled as a number of actual cards. Units, normalization, and
  the denominator must be explicit in the result.
- Zero weight means outside the objective even if the card is selectable; selectors must never
  spend an attempt on it.
- All four policies must use the same weights and denominator; changing weights between
  policies invalidates `E_D − E_B`.
- Weights must not be inferred from the app's 1–5 priority unless a separate ADR defines and
  validates that mapping.

## Options

### Option 1 — No weighting in v0 (current default)

Keep `w = 1` for every eligible card and report raw expected recalled cards. High-yield claims
are explicitly unsupported; the weight fields remain available for future callers.

- No source, normalization, or denominator ambiguity.
- Users cannot ask the optimizer to favor exam-critical material.

### Option 2 — Explicit caller-supplied weights

The app or user supplies per-card, per-deck, or per-tag weights with a recorded source and
scope. The library normalizes and reports weighted units, the denominator, and the number of
zero-weight cards excluded.

- Defensible and auditable; the source is visible in provenance.
- Requires an app-side weight source and UI/semantics for reviewing weights; weighted units are
  not raw cards.

### Option 3 — Performance-estimated yield weights

Estimate concept yield from historical exam/performance data and feed it as weights.

- Potentially the most useful ranking.
- Requires real, reset-safe data and a prospective validation plan (ADR-0019/0020); high
  fabricated-gain risk if the source is weak.

## Evaluation

| Criterion | Option 1 | Option 2 | Option 3 |
|---|---|---|---|
| Claim safety | Highest | High with explicit units | Low until validated |
| Data requirement | None | A supplied weight source | Real outcome data |
| Fair four-policy comparison | Current | Yes, shared weights | Yes, if the same source is used |
| Implementation cost | None | Low (source plumbing + provenance) | High (model fitting) |
| High-yield usefulness | None | Medium | High if calibrated |

## Recommendation (proposal, not accepted)

Keep **Option 1** as the default. Adopt **Option 2** when the owner has an explicit,
auditable weight source (for example, a user-entered exam blueprint mapping). Do not label
weighted results as card counts. Option 3 waits for reset-safe data and prospective evidence;
never derive weights silently from `card_priorities`.

## Decision questions for the owner

1. Is high-yield weighting needed for the first release at all?
2. What is the weight source, and who owns it (card, deck, tag, or blueprint)?
3. What normalization is acceptable, and what denominator is reported?
4. Are zero-weight cards excluded from planning and from the eligible denominator, or only
   from the objective?
5. May weighted units be shown as a percentage of a weighted baseline only?
6. If weights change, must a plan be marked stale?

## Library implications

No change while Option 1 is in force. Option 2 adds a documented weight source/provenance
field and contract examples; the selection path already honors weights. Option 3 adds a fitted
yield model and needs ADR-0019/0020 evidence.

## Consequences of leaving this open

The default remains raw expected recalled cards. Weighted selection is supported mechanically
but no high-yield claim is authorized, and the app's 1–5 priorities must not stand in for
objective weights.
