---
title: "ADR-0016 — New-card model and goal denominator"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0016 — New-card model and goal denominator

- **Status:** Accepted (2026-11-23; Option 1)
- **Proposal added:** 2026-11-23. The decision below is the owner's choice.

## Decision (2026-11-23)

**Option 1 — no new cards in v0.**

- The optimizer schedules only cards that already have a memory state. NEW cards contribute
  `0.0`, are reported separately as unlearned, and are never introduced.
- `optimize_new_card_allocation` stays a typed `unsupported` result even when a candidate pool
  is supplied; no fabricated gains and no denominator change.
- Options 2 (capped introduction from an app-supplied pool with documented priors) and
  3 (full allocation) remain future work. Option 2 would need explicit pool provenance,
  displacement rules, and one denominator shared by all four policies; Option 3 additionally
  needs calibrated first-learning data.

## Context

The library currently implements `NewCardPolicy(mode="none")` only.
`optimize_new_card_allocation` returns a typed `AllocationResult(status=unsupported)` whether or
not a candidate pool is supplied. There is no verified first-learning model, no first-rating
distribution, and no agreed denominator for a goal that includes newly introduced cards.

This is not a scheduling detail. Introducing a card changes the population being optimized and
can manufacture apparent gains if the denominator changes between policies.

## Required definitions

Before any allocation is implemented, the owner must define:

- **Candidate pool:** source, eligibility, deck/tag scope, and whether the app or optimizer
  chooses candidates.
- **First exposure:** the learning/encoding action, its duration distribution, and whether it
  consumes one attempt or a learning episode.
- **First rating:** the distribution by card/deck/profile and how it is modeled when no history
  exists.
- **Per-card value:** equal weight or a configured weight, and whether new cards are valued
  differently from existing cards.
- **Denominator:** existing eligible cards only, or existing plus introduced cards, and how the
  four-policy comparison keeps it identical across A/B/C/D.
- **Bounds:** maximum new cards per day, interaction with preset `new_per_day`, and whether a
  new card can displace a due review.

## Options

### Option 1 — No new cards in v0 (recommended)

Keep `mode="none"` and the typed-unsupported allocation result. Existing-card planning,
four-policy comparison, scenario work, and rolling replanning remain valid.

- No fabricated gains; no denominator ambiguity; no new ports or data requirements.
- Users cannot ask the optimizer to introduce unseen material.

### Option 2 — Capped introduction with app-supplied pool and documented priors

Allow a fixed maximum number of new cards from a verified pool. Use a documented first-learning
duration and first-rating prior, not a personalized claim. The pool and priors are explicit in
scenario provenance.

- Provides limited new-card support without a full allocation search.
- Still needs denominator and displacement rules; gains remain model-dependent.

### Option 3 — Full allocation optimizer

Optimize which new cards to introduce and when, jointly with reviews.

- Highest potential value and highest model/data requirement.
- Requires all definitions above plus validation that the first-learning model is calibrated.
- Should follow, not precede, Option 2 and a populated read-only dataset.

## Evaluation

| Criterion | Option 1 | Option 2 | Option 3 |
|---|---|---|---|
| Fabricated-gain risk | None | Medium | High |
| Denominator complexity | None | Medium | High |
| Data/model requirement | None | First-learning priors | Calibrated first-learning model |
| Fair four-policy comparison | Current | Needs pool/denominator rules | Needs full joint assumptions |
| Implementation cost | None | Medium | High |

## Recommendation (proposal, not accepted)

Keep **Option 1** until a candidate pool and first-learning model are verified. If a limited
feature is needed, adopt Option 2 with explicit pool provenance and a fixed denominator, and
never present the result as a calibrated benefit. Option 3 waits for a populated dataset,
F-01 resolution, and first-learning calibration.

## Decision questions for the owner

1. Are new cards in scope for the first release at all?
2. Who owns the candidate pool and its eligibility rules?
3. What first-learning duration/rating model is acceptable, and from what data?
4. Does the objective denominator include introduced cards?
5. Can new cards displace due reviews, and under what cap?
6. How should a request without a pool/model fail: typed `unsupported`, or an explicit fallback?

## Library implications

No change while Option 1 is in force: `optimize_new_card_allocation` remains typed unsupported
and `NewCardPolicy` remains `none`. Option 2/3 would add a pool DTO, a first-learning behavior
port, denominator rules, and allocation tests; all four policies would need the same pool,
caps, and denominator to preserve ADR-0029 fairness.

## Consequences of leaving this open

New-card scenarios remain unsupported. Existing-card planning and policy comparison are
unaffected and must not silently introduce unseen material.
