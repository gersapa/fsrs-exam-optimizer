# 06 — Orchestration: many planning questions, one interchangeable engine

## Answer: is everything based on the same Monte Carlo optimizer?
**Yes as an architectural pattern:** all user-facing planning questions can call the **same scheduling-engine contract** with varied scenarios, objectives and constraints. In the initial implementation, that engine can be Monte Carlo rolling horizon. It is not necessary to build a new policy-search algorithm for each question. The *orchestration strategy* (scenario sweep, inverse search, etc.) is distinct from the engine. Some future objectives may require capabilities the first engine does not support; return typed errors instead of promising universal optimization.

## Four modes of service

### 1. Forward: `optimize_schedule`
Inputs: fixed snapshot, exam instant, eligible dates, caps, optional new-card policy, weighting and baseline. Run engine once to obtain a policy/day plan and estimated final expected recall. Recompute after real reviews for rolling mode.

### 2. Scenario comparison: `compare_scenarios`
Same snapshot, alternative caps (e.g., 300/500), blackout days, hours, new-card allowance. Call same engine per scenario; use comparable model artifacts and held-out evaluation draws. Report each total recall, baseline, delta, workload, gap with uncertainty and any scenario-specific model limitations.

### 3. Inverse workload: `find_minimum_workload`
Define a **target** such as:
- `delta_expected_cards >= 500` versus explicit baseline;
- `delta_percent_of_baseline >= 5%`;
- `final_expected_cards >= K`;
- optional conservative criterion: lower confidence bound on expected gain exceeds target.

Search across feasible per-day/total attempt or time capacities. At each candidate budget invoke the same scheduling engine. Maintain a recall-workload frontier and report the smallest *evaluated feasible budget* meeting the declared target plus a bracket/uncertainty, not an unsupported exact mathematical minimum. Model-estimated gains can be noisy/nonmonotonic under approximate search: use increasing grids, replicate evaluations, monotone frontier envelope and local refinement; do not blindly binary-search unless monotonicity and solver convergence have been demonstrated. Report unattainable targets.

### 4. New-card allocation: `optimize_new_card_allocation`
Candidate new cards are not present as already learned S/D histories. Model explicit first-learning exposure, required 3+ learning attempts if actual rules imply them, optional initial study/encoding time, and later reviews. Compare no-new policy against capped new-card policies over the same horizon. Decision variables may include number and identity of new cards per day; opportunity cost is fewer reviews of existing cards. If there is no candidate pool or first-learning/cost model, return `unsupported` with reason.

## Diminishing returns and "noticeable" benefit
For capacities `B = {0,100,200,300,400,500,...}` attempts/day (or equivalent time limits), compute the optimized recall frontier `F(B)`. Incremental modeled gain for ΔB is `F(B+ΔB)-F(B)`. A **noticeable** threshold must be user-defined: absolute cards gained, percentage of eligible cards/baseline, or gain per 100 additional attempts, plus optional reliability threshold. Never declare 300/day optimal merely because a plot looks flat. Quantify uncertainty in differences and plausible model sensitivity.

A cap is a maximum, not a required count. For a fixed permitted capacity, the optimizer may stop early if more review attempts offer no positive model-based expected benefit, while noting simulator/model uncertainty.

## Objectives versus constraints versus decision variables
| Type | Examples |
|---|---|
| Objective | maximize expected (possibly weighted) exam-day recall; minimize workload subject to improvement; explore Pareto frontier; optionally risk-sensitive objective |
| Hard constraints | exam date, allowed/blackout days, daily/total attempt caps, daily/total time caps, selected cards/decks, opt-in new-card limits, single active real card |
| Optimizer decisions | card ID, review day/time/order, repeat schedule, whether/when to introduce a new candidate, stopping |
| Fixed/estimated environment | current FSRS states and presets, historical observations, grade and duration model, future outcome randomness |

Initial default: equally weighted existing cards, maximum expected raw recalled card count. High-yield tag weighting is an optional later feature and must be explicitly enabled; gains then are **weighted units**, not equivalent to raw count of cards.

## Baseline clarity
Always label at least two distinguishable concepts:
1. `NO_EXTRA_REVIEWS`: freeze the present states and project to exam. This is the simple `sum RSD` baseline. It does *not* assume existing due cards magically get reviewed.
2. `CONTINUE_STANDARD_POLICY`: simulate the existing app's scheduling priorities with a specified budget and grades. This is a stochastic policy comparison, not no review.
3. `USER_PLAN` optional: supplied fixed planned actions.

Do not write "do nothing (continue current schedule)" because these are materially different baselines. Use separate result fields and explanatory text.

## Outputs for user planning
- Daily order and reserve/fallback queue rather than an unrealistic immutable ten-day exact list.
- Attempts, predicted seconds, ranges and actual remaining cap by study date.
- Expected baseline and optimized card count, delta, percent delta, calibration warnings.
- Unreviewed cards count and optional prioritization coverage by deck/tag.
- Frontier plots of budget/time versus expected count and marginal gain.
- Comparison of new-card policy alternatives.
- Future plans conditioned on outcomes; rolling replanning after actual history update.

## Risk-aware alternatives (not default)
`maximize E[recall] − λ × workload`, maximize lower quantile, or chance constraint `P(total_recalled >= K) ≥ p` require additional semantics, distribution or validation; define separately as future capabilities. Do not covertly substitute a high-retention metric for total recalled-card count.
