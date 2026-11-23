---
title: "ADR-0020 — Validation strategy"
status: "Open"
date: "2026-11-22"
---

# ADR-0020 — Validation strategy

- **Status:** Open
- **Date:** 2026-11-22
- **Proposal added:** 2026-11-23. This is decision material, not an accepted choice.

## Context

Simulation alone cannot prove real recall gain. GATE-1B is a synthetic 25k benchmark with paired
seeds; it establishes feasibility and uncertainty, not real-world benefit. The audited library
was empty, F-01 remains open, and no prospective recall checks exist.

## Decision needed

Define how the optimizer will be validated against real near-exam recall, including items
outside the training history, whether a randomized comparison is feasible, and how off-policy
extrapolation is reported.

## Options

### Option 1 — Offline simulation only (current)

Use synthetic and shadow comparisons; make no real-world recall-gain claim.

- No ethical or operational risk; no evidence of real benefit.
- Suitable for library correctness, not product claims.

### Option 2 — Prospective shadow evaluation

Run the optimizer beside normal scheduling without changing what the user reviews. Compare
predicted and observed near-exam recall/retention at scheduled checkpoints.

- Tests calibration and ranking without withholding normal reviews.
- Confounded by the normal schedule; cannot isolate the optimizer's causal effect.
- Needs an app-owned data collection and privacy decision.

### Option 3 — Opt-in randomized comparison

Randomize eligible users/cards between the optimizer policy and regular FSRS, with a
pre-registered endpoint.

- Strongest causal evidence if feasible.
- Requires consent, ethics/privacy review, contamination control, sample-size planning, and a
  stopping rule; may be impractical for a single-user app.

### Option 4 — Staged hybrid (recommended)

Offline correctness → shadow calibration → opt-in randomized or quasi-experimental evaluation
only where feasible. Report each stage separately and never upgrade a claim beyond the evidence.

## Recommendation (proposal, not accepted)

Adopt the staged hybrid. Do not claim real recall gain from simulation alone. Separate model
calibration, simulation error, and prospective validation in every report; report negative and
null results.

## Decision questions for the owner

1. What is the primary endpoint: near-exam recall, retention, or exam score proxy?
2. Is any randomized or quasi-experimental comparison feasible and ethical?
3. What sample size and duration are required for a claim?
4. How are items outside training history identified and protected?
5. Who owns the prospective dataset, consent, and retention policy?
6. What stopping rule and negative-result reporting apply?

## Library implications

No library change is required. The library already records seeds, model provenance, snapshot
fingerprints, and uncertainty; the app owns prospective collection and any randomization.
Reports must not relabel synthetic calibration as real validation.

## Consequences of leaving this open

The library can be used and evaluated offline, but no real-world benefit claim is authorized.
GATE-1B remains the strongest current evidence and is explicitly synthetic.
