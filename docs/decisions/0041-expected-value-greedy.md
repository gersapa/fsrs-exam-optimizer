---
title: "ADR-0041 — Expected-value greedy valuation"
status: "Accepted"
date: "2026-11-24"
---

# ADR-0041 — Expected-value greedy valuation

- **Status:** Accepted (2026-11-24)
- **Supersedes:** the *implementation* clause of
  [ADR-0009](0009-baseline-comparisons.md) that described greedy as marginal gain per expected
  attempt while the engine valued only a deterministic `Good` outcome. ADR-0009 itself remains
  accepted and historical.
- **Companions:** ADR-0029 (four-policy evaluation), ADR-0006 (all-attempt budget).

## Context

The greedy engine (`greedy_v1`) valued every planned attempt as a deterministic `Good` outcome
and never received a `GradeModel`. Its ranking, predicted recall, and reported marginal gain
therefore ignored Again/Hard/Good/Easy probabilities. This contradicted the library's own
documented heuristic:

- ADR-0009: "greedy marginal gain per **expected** attempt".
- [`05_MONTE_CARLO_ENGINE.md`](../architecture/05_MONTE_CARLO_ENGINE.md): immediate marginal
  gain `MG_i(t) = Σ_g P(g|i,t)·R_i(T|g) − R_i(T|no review)`, efficiency `MG / E[attempts]`.

The same Good-only scorer drove Monte Carlo's internal `GreedyGainPolicy`, so a personalized
grade model changed MC's sampled trajectories but not its candidate valuation. In the app, a
user who enabled personalization with the greedy optimizer received a plan labelled as
personalized while the greedy schedule was unchanged.

Measured on the generic profile (fixture scenario, synthetic REVIEW cards), Good-path gains
overstated expected gains by roughly 20–35%, and per-expected-attempt ranking reversals were
possible at the capacity margin. A full per-attempt branching tree was evaluated and rejected:
relearning loops make it exponential, and a 25k-card plan exceeded the 180 s performance
guard by a wide margin.

## Decision

1. **Expected-value greedy replaces `greedy_v1` in place.** No dual engine or opt-in switch.
   The engine identity becomes `greedy_v2`; historical `greedy_v1` run IDs are not
   reproducible from this version.

2. **Valuation grades the first attempt and follows the deterministic Good continuation.**
   For each legal `(card, start day)`:
   - integrate Again/Hard/Good/Easy from the supplied grade model;
   - follow the deterministic `Good` path from each outcome for follow-up workload and terminal
     recall, so an `Again` outcome pays its relearning attempts and is not credited as a
     best-case success;
   - value = `(E[terminal recall] − no-review recall) × weight`;
   - cost = expected attempts (root plus modeled follow-up attempts).

   Later failures are not branched again; that limitation is disclosed. The expectation is
   deterministic, integrated exactly over the retained first-attempt distribution, and uses no
   sampling or seed.

3. **Rank by expected gain per expected attempt; reserve the deterministic Good plan.**
   Candidates sort by `E[gain] / E[attempts]`. The published daily plan, planned-action list,
   and daily/total caps continue to reserve the integer Good-path attempts (ADR-0006).
   Diagnostics report `planned_attempts` and `expected_attempts` separately; expected attempts
   may exceed the reservation because failures can add follow-ups.

4. **Predictions are expectations.** `Predictions.estimate_kind` becomes
   `expected_gain_proxy`; a selected card contributes its expected terminal recall, not its
   Good-path final recall. `deterministic_estimate` stays true.

5. **`CardMemoryState.last_rating` is an optional additive snapshot field.** It supplies the
   plan-time `previous_rating` for LEARNING/RELEARNING cards. When absent, the grade model uses
   its documented `None`/Again-conditioned row and the result warns with the affected count.
   The field is omitted when absent, so existing snapshot fingerprints are unchanged. It is
   forbidden on NEW cards.

6. **Monte Carlo adds an `expected_gain` rank mode.** `gain`, `lowest_recall`, and
   `lowest_stability` keep their existing deterministic-Good semantics; MC searches the new
   mode alongside them. MC provenance reports the real grade-model identity and includes it in
   its run ID; the hard-coded `fallback_profile` quality label is removed.

7. **No silent ignore.** `optimize_schedule(..., optimizer="greedy", grade_model=...)` consumes
   the model. The package version advances to `0.2.0`; `SCHEMA_VERSION` stays `0.1.0` because
   the contract changes are additive.

## Alternatives considered

- **Sample grades inside greedy.** Rejected: turns a deterministic baseline into a noisy
  estimate, makes run IDs seed-dependent, and duplicates Monte Carlo.
- **Exact full episode tree.** Rejected after measurement: relearning loops explode the tree
  (hundreds to thousands of nodes per card-day), and 25k cards × 10 days exceeded the 180 s
  release guard. The chosen first-attempt integration is the documented heuristic and keeps
  the plan tractable.
- **Denominator = planned Good-path attempts.** Rejected: it hides the failure workload that
  the expected valuation is meant to expose.
- **Warning or automatic MC switch in the app only.** Rejected as the primary fix: warnings do
  not correct the valuation, and MC's selector also used Good-only gain.
- **Required `last_rating` / schema bump.** Rejected: it would break existing snapshot exports
  and require an app migration before the optimizer could run.

## Consequences

- Greedy plans, predicted recall, priorities, warnings, diagnostics, quality, and run IDs
  change. `engine_id="greedy_v2"`, `estimate_kind="expected_gain_proxy"`.
- The app must re-pin this library, pass the selected grade model for both optimizers, and
  should populate `last_rating` from the latest `review_logs.rating` for learning cards;
  omission remains compatible but emits a warning.
- Monte Carlo search now evaluates four rank modes instead of three; GATE-1B timings change and
  are a new engine result, not a reproduction.
- Expected attempts are a workload estimate, not a capacity guarantee; results disclose that
  distinction.
- Old slice records remain historical; ADR-0009's text is not rewritten.

## Files and tests

- `src/fsrs_exam_optimizer/domain/expectation.py` — valuation and legal-instant helpers.
- `src/fsrs_exam_optimizer/optimizers/greedy.py` — expected ranking, Good-path reservation,
  provenance.
- `src/fsrs_exam_optimizer/api.py` — greedy consumes the resolved grade model.
- `src/fsrs_exam_optimizer/contracts/models.py` — `last_rating`, estimate kind.
- `src/fsrs_exam_optimizer/policies/greedy_gain.py`, `full_optimized.py`,
  `fsrs_plus_optimized.py` — `expected_gain` mode and grade-model threading.
- `src/fsrs_exam_optimizer/optimizers/monte_carlo.py` — mode search and provenance.
- Tests: `tests/unit/test_expectation.py`, `test_greedy.py`, `test_fsrs_plus.py`,
  `test_monte_carlo.py`, `tests/contract/test_snapshot_roundtrip.py`,
  `tests/contract/test_json_schemas.py`, `tests/performance/test_25k_benchmark.py`.
