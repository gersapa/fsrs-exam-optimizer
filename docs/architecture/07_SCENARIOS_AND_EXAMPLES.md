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
- Baseline 1: no extra reviews. Benchmark policies include normal due-order and lowest exam-date RSD.

**Correct output:** a prioritized per-day **provisional** schedule, fallback candidates, predicted daily attempt distribution, expected terminal recalled cards, baseline count, delta, and uncertainties. Future failed reviews can consume more attempts and thus change future cards selected. Replan on actual outcomes.

## S02: only 5 hours daily
- Replace/augment attempt budget with `daily_time_cap_seconds=18000`.
- Need a duration distribution based on actual `duration_ms`, separated by state/grade/context if history supports it; clearly warn on fallback.
- Report expected reviews achievable, predicted time ranges, terminal gain and card plan. Never convert 5h to 500 attempts without data.

## S03: smallest useful workload
- Study dates as S01; candidate caps from 0 to 500 attempts/day in increments (e.g., 50) then local refinement.
- User defines “noticeable” as an absolute expected improvement (e.g., +250 cards) or incremental efficiency (e.g., at least 25 extra expected recalled cards per 100 additional attempts); these are **illustrative configurable thresholds**.
- Compare best-found policies at each budget with held-out simulations; show frontier and uncertainty.
- Return smallest evaluated workload meeting the threshold. If no option meets it, report unattainable under declared bounds.

## S04: compare 300 vs 500 attempts/day
- Hold card snapshot, exam, days, behavior model, objective and search/evaluation settings fixed; vary only cap.
- Compute paired model-based difference in expected final recall and incremental expected gain per extra attempt.
- Do not announce equality without a test against the user's chosen materiality tolerance and model uncertainty.

## S05: should I continue learning new cards?
- Supply `new_card_pool` of candidate IDs/items and their first-learning behavior/cost assumptions.
- Test policy `none`, `up_to_20/day`, `up_to_50/day`, or optimizer-controlled allocation; numbers are examples.
- Include initial exposure time, all first-learning attempts and future repeats against the same caps as existing cards.
- If the eligible set for exam recall is extended with new cards, report baseline and denominators consistently: **existing-only result** and **existing + introduced-new result** separately. Otherwise apparent gain can be an artifact of enlarging the denominator.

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
- The library returns the no-extra-review forecast and empty plan when objective is forward evaluation; for positive inverse targets returns infeasible/unsupported details (no attempts possible).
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
| Alternative baselines | No-extra, standard policy, supplied | Interpretation of delta |
| Solver fidelity | Seed, simulations, runtime budget | Precision, speed and convergence |

## Output interpretation example
If a fictitious run reported 18,000 expected recalled without additional reviews and 18,700 with the optimized schedule, report `+700 expected cards` and `+3.89% relative to baseline` (700/18,000), with separate predictive and estimation intervals. Do **not** report these as observed facts or necessarily guarantee the entire 25k collection will be recalled. Always state baseline type and whether new-card pool was included.
