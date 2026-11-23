# 04 — FSRS memory and review-behavior models

## Authoritative FSRS memory transition
The app's existing FSRS-6 Rust engine is authoritative. Do not fork or reimplement its S/D update logic. The audit reports pure `review`, `preview`, `retrievability`, `retrievability_at`; schedule state includes `NEW/LEARNING/REVIEW/RELEARNING` and step progression.

**Verified on 2026-11-22 (SLICE-00):** `fsrs_core` exposes exactly these operations on
`SchedulerEngine` (`ports/scheduler_engine.py:15`) and a pure `PlanningMath` port
(`ports/planning.py:17`) with `next_interval`, `retrievability_at`, and `fuzz_bounds`. The
library should inject these rather than copy formulas. `preview` forces fuzzing off; the
adapter should pass `fuzzing=False` for every simulated transition.

A reference forgetting curve used by FSRS-6 is:

`R(Δt,S) = (1 + F × Δt/S)^(-d)` where `d = w[20]`, `F = 0.9^(-1/d) − 1`.

The exact adapter must implement the app's elapsed study-day and same-day conventions, not independently derive a new wall-clock curve. Difficulty affects transitions and behavior-grade estimates; it is not in the simple R(t,S) equation above. An `exam_at` within the same study day may have limited resolution under current semantics: surface this explicitly.

### RSD
`RSD_i(T) = R_i(T | present state, **no intervening additional reviews**)` for a review-eligible card. This is a baseline prediction only. When simulating planned reviews, update the cloned card state after each outcome and calculate terminal `R_i(T)` from that state.

### One review-outcome model for every policy
`NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, and `FULLY_OPTIMIZED` must share one
grade/relearning model, one set of FSRS parameters, and one terminal-recall rule. Changing the
behavior model between policies invalidates the comparison. If only the generic fallback model
is available, every stochastic comparison carries the `uncalibrated` warning. Policy A is
deterministic; B, C, and D are sampled.

### No-new-card assumption
A NEW card may have null S/D. Its first exposure must use the engine's NEW transition with a simulated first rating and subsequent learning-step review cost. Without a supplied candidate pool + new-card behavior model, return unsupported for questions about how many new cards to add.

## Grade outcome distribution
For each attempted review at time `t`, draw exactly one `g∈{Again,Hard,Good,Easy}` from a state-conditional distribution:

`p_g = P(g | state, step, S, D, R(t), previous ratings/lapses, elapsed, preset/context)`.

For an initial REVIEW-state fallback:
- `P(Again) ≈ 1 − R(t)` **if** grade Again corresponds to recall failure under user's grading protocol.
- For `g∈{Hard,Good,Easy}`, `P(g) = R(t) × q_g(context)` with `Σ q_g = 1`.
- For NEW/LEARNING/RELEARNING, use separate empirical first-rating / step-transition models; do **not** force REVIEW retrievability on all states.
- Smooth/shrink sparse cells toward a global or per-state prior; never issue zeros solely because a grade did not appear in a small sample.
- If no usable data, document generic fallback and mark outputs `uncalibrated`; do not represent defaults as the user's observed probabilities.

**Verified fallback (2026-11-22):** `ForecastService._choose_rating`
(`fsrs-full/.../application/forecast_service.py:1251`) implements exactly this REVIEW
fallback (`P(Again)=1−R`, then a global H/G/E split) plus separate NEW and step-transition
samplers. Its `SimulationProfile` defaults come from `fsrs 6.6.2`. `extract_profile` exists
(`adapters/fsrs/simulation.py:259`) but is **not wired in the app**, so the current capability
is a global, state-aware fallback — not a personalized conditional model.

### Extraction/fitting
1. Build learning rows with **pre-review** state, S/D, actual elapsed, relevant hash and rating.
   Order them with `sort_observations` by `(review_time, sequence, log_id)` and split resets
   with `split_reset_episodes`; a duplicate non-null `log_id` is rejected (F-10).
2. Exclude or segment discontinuous history; reconstruct historical R only if `w[20]` matches or can be recovered. `calibrate_grade_model` **excludes post-reset episodes by default** (`exclude_post_reset=True`) and reports a `reset_boundaries_detected` warning with the excluded count; exploratory mode can keep them explicitly (F-01/F-10).
3. Use chronological train/validation/test partitions to prevent future-state leakage.
4. Fit a small calibrated model before adding complex features; evaluate log loss, Brier score, reliability plots, effective sample sizes, class frequency and out-of-distribution regions.
5. Maintain separate model artifacts with version, source history window, scope, hash, missingness/coverage diagnostics. State-aware model must normalize probabilities and defend against malformed values.
6. Avoid pooling data across users without explicit product-level permission and data governance. Prefer per-user histories; sparse-data fallback is transparent.

## Relearning: transitions and cost
The deterministic FSRS step machine sets which future opportunities arise after each grade; stochastic behavior decides how many further attempts are needed. Model it as an **event sequence**, not just `1 + expected extra attempts`. The expected cost formula is a useful heuristic:

`E[C_i(now)] ≈ 1 + P(Again | i,now) × E[future attempts to completion | failure]`.

But the optimizer's simulated daily ledger must count **each actual sampled attempt**. Schedule learning/relearning when due; on blackouts carry forward appropriately; incomplete paths near exam consume the attempts already made and still affect terminal state.

When validating the relearning-cost estimator, compare predicted and observed distributions of episode lengths, time-to-graduation, incomplete episodes (censored), and number of attempts per day. If the preset has no relearning steps, no obligatory additional attempts are added.

## Review duration/time model
- Attempt budget is universal and exact; time budget is optional and needs duration predictions.
- Use `duration_ms` only where recorded; estimate per-state/grade/card complexity distributions, with outlier caps and uncertainty.
- Learning *new* material may require initial reading/encoding time outside rated attempts; if not modeled, mark the new-card analysis incomplete.
- If user specifies 5 hours/day and there are no usable duration observations, either use an explicitly accepted fallback with warning or report `unsupported`; never silently treat 5 hours as 500 attempts.

## Probability and model uncertainty
Separate:
1. **Aleatoric outcome uncertainty:** random grades, relearning paths and time use under a fixed model.
2. **Monte Carlo estimation error:** uncertainty from finite trajectories when estimating an expectation (SE/CI).
3. **Epistemic/model uncertainty:** uncertain FSRS calibration and fitted grade/cost model, notably for off-policy reviews.
4. **Utility uncertainty:** card recall might not map to exam question performance.

Use nested sensitivity analyses or model ensembles where warranted; a percentile of terminal recall across simulated paths is not by itself a confidence interval for the expected benefit.

## Causal caution
A failed observed retrieval can cause FSRS to revise its estimate of stability downward. This does not imply the act of testing physically damaged memory. Evaluating the **causal treatment benefit** of an extra review is more ambitious than extrapolating an observational FSRS transition. State clearly that ΔR is conditional on the fitted simulator and require prospective comparisons for real-world improvement claims.
