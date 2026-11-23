# 07 — Planning scenarios and worked examples

All numbers in this file are **scenario inputs or illustrative output shapes**, not results from a populated card library or a run of an implemented optimizer.

## Reference scenario S01: 25,000 cards, 12 days, 10 active days
- Current/snapshot date: 2026-11-22 (illustrative example anchored to the discussion).
- Exam: `2026-12-04T09:00:00-07:00` (America/Denver, explicit instant).
- Study dates: 2026-11-22 through 2026-12-01 inclusive (10 allowed calendar dates).
- Blackouts: 2026-12-02 and 2026-12-03; exam date has no review actions.
- 25,000 eligible existing flashcards and their state/presets; `new_card_policy=none` in the first experiment.
- 500 **actual rating submissions** per allowed day, including learning and relearning. Total nominal capacity = 5,000 submissions.
- If adding `daily_time_cap=5h`, both constraints apply; 500 attempts are not presumed to take five hours.
- Objective: maximize `E[number of existing eligible cards recalled at exam]`; equal weight per card.
- Policies: `NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, `FULLY_OPTIMIZED`, all from the same snapshot and scenario; primary `E_D − E_B` (ADR-0029).

**Correct output:** a prioritized per-day **provisional** schedule for B, C, and D; fallback candidates; predicted daily attempt distribution; expected terminal recalled cards per policy; all five comparisons; uncertainty; capacity allowed versus used. Future failed reviews can consume more attempts and thus change future cards selected. Replan on actual outcomes.

### Illustrative four-policy output (not empirical)

The numbers below come from the FE DE ERRATAS 001 illustration. They are **not** benchmark
expectations, acceptance thresholds, or a claim that D wins.

| Policy | Illustrative expected recall |
|---|---:|
| A — `NO_REVIEWS` | 17,000 |
| B — `REGULAR_FSRS` | 18,200 |
| C — `FSRS_PLUS_OPTIMIZED` | 18,350 |
| D — `FULLY_OPTIMIZED` | 18,700 |

With those fictitious values: regular benefit `E_B−E_A=+1,200`; supplementation
`E_C−E_B=+150`; primary optimizer benefit `E_D−E_B=+500`; total `E_D−E_A=+1,700`; replacing
rather than supplementing `E_D−E_C=+350`. Negative values are reported the same way.

## S02: only 5 hours daily
- Replace/augment attempt budget with `daily_time_cap_seconds=18000`.
- Need a duration distribution based on actual `duration_ms`, separated by state/grade/context if history supports it; clearly warn on fallback.
- Report expected reviews achievable, predicted time ranges, terminal gain and card plan. Never convert 5h to 500 attempts without data.

## S03: smallest useful workload
- Study dates as S01; candidate caps from 0 to 500 attempts/day in increments (e.g., 50) then local refinement.
- User defines “noticeable” as an absolute expected improvement — over `REGULAR_FSRS` by default
  (`E_D − E_B`), or over `NO_REVIEWS` if explicitly named — or incremental efficiency (e.g., at
  least 25 extra expected recalled cards per 100 additional attempts). These are **illustrative
  configurable thresholds**.
- Compare policies at each budget with held-out simulations; show frontier and uncertainty.
- Return smallest evaluated workload meeting the threshold per policy. If no option meets it, report unattainable under declared bounds.

## S04: compare 300 vs 500 attempts/day
- Hold card snapshot, exam, days, behavior model, objective and search/evaluation settings fixed; vary only cap.
- Compute paired model-based differences for `REGULAR_FSRS` and `FULLY_OPTIMIZED`, and their
  gap, plus incremental expected gain per extra attempt. Report capacity used as well as allowed.
- Do not announce equality without a test against the user's chosen materiality tolerance and model uncertainty.

## S05: should I continue learning new cards?
- Supply `new_card_pool` of candidate IDs/items and their first-learning behavior/cost assumptions.
- Test policy `none`, `up_to_20/day`, `up_to_50/day`, or optimizer-controlled allocation; numbers are examples.
- Include initial exposure time, all first-learning attempts and future repeats against the same caps as existing cards.
- If the eligible set for exam recall is extended with new cards, report the comparison denominator consistently for every policy: **existing-only result** and **existing + introduced-new result** separately. Otherwise apparent gain can be an artifact of enlarging the denominator.

## S06: study availability changes after three days
- Day 1–3 actual reviews occurred and are in authoritative logs; 2 additional days are newly blacked out.
- Preserve all completed actions, actual card S/D, consumed attempts and time, previous new-card introductions.
- Re-run from day 4 under new dates; return difference from previous forecast and revised next-card recommendation.
- Old planned actions against changed cards are stale. No retroactive changes or double charging.

## S07: review rates do not guarantee actual learning
- A card may repeatedly receive Again, use five attempts and still be in RELEARNING by end of allowed day.
- Each attempt consumes the budget; pending steps carry over to the next available day, if within exam horizon.
- A last-day failure cannot force attempts on blackout dates. Exam R is computed from the actual simulated terminal state regardless of unfinished learning.

## S08: all review slots already committed / no available days
- Available attempts are zero or the day set is empty.
- The library returns the `NO_REVIEWS` projection and empty plan when objective is forward evaluation; for positive inverse targets returns infeasible/unsupported details (no attempts possible).
- Avoid crashing, assigning out-of-calendar reviews or manufacturing a plan.

## User-controlled variables and effect
| Variable | What user may change | Downstream effect |
|---|---|---|
| Exam datetime | Exact instant | Horizon and RSD |
| Days and blackout set | Allowed/forbidden study dates | Action feasibility and memory spacing |
| Attempt cap | Per day, total | Number of available submissions including fails |
| Time cap | Hours/day or total | Realistic workload, requires duration model |
| New-card policy | None/limit/optimize | Addition of candidate items and learning costs |
| Scope/importance | Decks, tags, card IDs, optional weights | Eligible set and objective units |
| Desired target | Count/percent/minimum gain | Inverse workload search and feasibility |
| Replanning | Static/daily/after review | Plan volatility and responsiveness |
| Alternative policies | `NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, `FULLY_OPTIMIZED` | Which comparison and which delta are reported |
| Solver fidelity | Seed, simulations, runtime budget | Precision, speed and convergence |

## Output interpretation example
A fictitious comparison reports A=18,000, B=18,200, C=18,350, D=18,700 expected recalled
cards. Report `Δ_optimizer = +500 over REGULAR_FSRS` (500/18,200 = +2.75%, denominator named),
plus `+200` regular benefit over no reviews, `+150` supplementation, `+700` total optimization
over no reviews, and `+350` replacing rather than supplementing. Include separate predictive
and estimation intervals. Do **not** report these as observed facts or guarantee the entire
25k collection will be recalled. Always state the policy set and whether a new-card pool was
included.
