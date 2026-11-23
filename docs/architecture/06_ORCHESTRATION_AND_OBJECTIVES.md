# 06 — Orchestration: many planning questions, one interchangeable engine

## Answer: is everything based on the same Monte Carlo optimizer?
**As an architectural pattern, yes:** planning questions call the same contracts — the four-policy
evaluator, the event simulator, and the replaceable `ScheduleOptimizer` for Policy D. Monte
Carlo is the initial D engine, not the interface. The *orchestration strategy* (policy
comparison, scenario sweep, inverse search, etc.) is distinct from the engine. Some future
objectives may require capabilities the first engine does not support; return typed errors
instead of promising universal optimization.

## Five modes of service

### 0. Policy comparison: `compare_policies`
Evaluate `NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, and `FULLY_OPTIMIZED` on one
snapshot and scenario under identical conditions (ADR-0029). Report each expected recall,
attempts allowed and used, optional time, uncertainty, provenance, and all five differences;
primary `E_D − E_B`. This is the decision-support default, not an optional extra.

### 1. Forward: `optimize_schedule`
Inputs: fixed snapshot, exam instant, eligible dates, caps, optional new-card policy, weighting and target policy. Run the selected policy/engine to obtain a day plan and expected final recall. `FULLY_OPTIMIZED` is the optimizer mode; `REGULAR_FSRS` produces the reference plan. Recompute after real reviews for rolling mode.

### 2. Scenario comparison: `compare_scenarios`
Same snapshot, alternative caps (e.g., 300/500), blackout days, hours, new-card allowance. Evaluate the requested policies per scenario; use comparable model artifacts and held-out evaluation draws. Report each policy's recall, comparisons, workload used, gap with uncertainty and any scenario-specific model limitations.

### 3. Inverse workload: `find_minimum_workload`
Define a **target** such as:
- `E_D − E_B >= 500` cards, or `E_D − E_A >= 500`;
- relative improvement with the denominator named (usually `E_B`);
- `E_D >= K`;
- optional conservative criterion: lower confidence bound on the paired gain exceeds target.
Report the minimum workload separately per policy; also report workload saved by D at matched expected recall.

Search across feasible per-day/total attempt or time capacities. At each candidate budget invoke the same scheduling engine. Maintain a recall-workload frontier and report the smallest *evaluated feasible budget* meeting the declared target plus a bracket/uncertainty, not an unsupported exact mathematical minimum. Model-estimated gains can be noisy/nonmonotonic under approximate search: use increasing grids, replicate evaluations, monotone frontier envelope and local refinement; do not blindly binary-search unless monotonicity and solver convergence have been demonstrated. Report unattainable targets.

### 4. New-card allocation: `optimize_new_card_allocation`
Candidate new cards are not present as already learned S/D histories. Model explicit first-learning exposure, required 3+ learning attempts if actual rules imply them, optional initial study/encoding time, and later reviews. Compare no-new policy against capped new-card policies over the same horizon. Decision variables may include number and identity of new cards per day; opportunity cost is fewer reviews of existing cards. If there is no candidate pool or first-learning/cost model, return `unsupported` with reason.

## Diminishing returns and "noticeable" benefit
For capacities `B = {0,100,200,300,400,500,...}` attempts/day (or equivalent time limits), compute the recall frontier `F(B)` for both `REGULAR_FSRS` and `FULLY_OPTIMIZED`. Incremental modeled gain for ΔB is `F(B+ΔB)-F(B)`; the policy gap is `F_D(B) − F_B(B)`. A **noticeable** threshold must be user-defined: absolute cards gained, percentage of `E_B`, or gain per 100 additional attempts, plus optional reliability threshold. Never declare 300/day optimal merely because a plot looks flat. Quantify uncertainty in differences and plausible model sensitivity.

A cap is a maximum, not a required count. For a fixed permitted capacity, the optimizer may stop early if more review attempts offer no positive model-based expected benefit, while noting simulator/model uncertainty.

## Objectives versus constraints versus decision variables
| Type | Examples |
|---|---|
| Objective | maximize expected (possibly weighted) exam-day recall; minimize workload subject to improvement; explore Pareto frontier; optionally risk-sensitive objective |
| Hard constraints | exam date, allowed/blackout days, daily/total attempt caps, daily/total time caps, selected cards/decks, opt-in new-card limits, single active real card |
| Optimizer decisions | policy (`A`–`D`), card ID, review day/time/order, repeat schedule, whether/when to introduce a new candidate, stopping |
| Fixed/estimated environment | current FSRS states and presets, historical observations, grade and duration model, future outcome randomness |

Initial default: equally weighted existing cards, maximum expected raw recalled card count. High-yield tag weighting is an optional later feature and must be explicitly enabled; gains then are **weighted units**, not equivalent to raw count of cards.

## Policy clarity (ADR-0029)
The four policies are distinct interventions with fixed names:
1. `NO_REVIEWS`: freeze the present states and project to exam. This is the simple `sum RSD`
   projection; it does *not* assume due cards are reviewed.
2. `REGULAR_FSRS`: simulate the application's ordinary scheduling priorities with a specified
   budget and grade model. This is the reference for the primary comparison.
3. `FSRS_PLUS_OPTIMIZED`: regular-FSRS reviews first; optimizer reviews only from residual
   capacity. Reserving capacity is a separate named variant, never the default.
4. `FULLY_OPTIMIZED`: the optimizer controls the whole budget, ignoring due priority.

Primary metric: `E_D − E_B`. Report `E_B − E_A`, `E_C − E_B`, `E_D − E_A`, and `E_D − E_C` too.
Never write "do nothing (continue current schedule)"; A and B are materially different. D may
lose to B or C and that result is valid.

## Outputs for user planning
- Four-policy comparison with all five differences; primary `E_D − E_B` and its uncertainty.
- Daily order and reserve/fallback queue rather than an unrealistic immutable ten-day exact list.
- Attempts, predicted seconds, ranges and actual remaining cap by study date; capacity allowed versus used.
- Expected policy recalls and deltas, percent delta with denominator, calibration warnings.
- Unreviewed cards count and optional prioritization coverage by deck/tag.
- Frontier plots of budget/time versus expected count and marginal gain for B and D.
- Comparison of new-card policy alternatives.
- Future plans conditioned on outcomes; rolling replanning after actual history update. `rolling_replan` reconciles actual attempt usage, never rewrites history, and returns all four policies for the remaining horizon (SLICE-10, ADR-0030).

## Risk-aware alternatives (not default)
`maximize E[recall] − λ × workload`, maximize lower quantile, or chance constraint `P(total_recalled >= K) ≥ p` require additional semantics, distribution or validation; define separately as future capabilities. Do not covertly substitute a high-retention metric for total recalled-card count.
