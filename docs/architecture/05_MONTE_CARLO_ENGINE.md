# 05 — Monte Carlo event simulator and scheduling policy search

## Two distinct components
- **Stochastic simulator:** Given a current cloned state, a policy, and random draws, runs allowed days forward using real FSRS transitions and a behavior model. Produces terminal exam recall and realized attempt/time costs.
- **Policy optimizer:** Searches/chooses a policy or next action that performs well under simulated uncertain futures. Monte Carlo sampling alone does not determine an optimal schedule.

## Four policies behind one simulator (ADR-0029)

The simulator is shared by every stochastic policy; it does not contain policy-specific memory
logic.

| Policy | Simulator role |
|---|---|
| `NO_REVIEWS` | Not simulated; deterministic no-review projection |
| `REGULAR_FSRS` | Simulates the ordinary due/backlog selection adapter |
| `FSRS_PLUS_OPTIMIZED` | Simulates mandatory regular reviews first, then residual-capacity optimizer extras |
| `FULLY_OPTIMIZED` | Simulates the optimizer's whole-budget selection (bounded Monte Carlo search over finite ranking variants; greedy remains the fallback) |

Policy D's primary comparison is against `REGULAR_FSRS` (`E_D − E_B`), not against no reviews.
Policy A is retained for the total-benefit view.

### Bounded finite-policy search (SLICE-08)

The initial Monte Carlo implementation does not enumerate action trees. It evaluates a small
finite set of deterministic candidate-ranking variants:

- gain descending;
- lowest current terminal recall among positive-gain cards;
- lowest stability among positive-gain cards.

Search rollouts use a search seed; the selected variant is re-evaluated with independent
evaluation seeds and paired rollouts. Results record the chosen variant, candidate scores, both
seeds, and `best_found=True`. This is a bounded policy search, not a global optimum; Policy D
may lose to B or C. A future SLICE-08 extension can add rollout/lookahead search behind the same
engine id.

## Formal decision process
At decision time `t`, the full state includes all eligible cards' `(S,D,state,step,due,last_review,preset)`, remaining allowed calendar dates, daily/total attempts and time budgets, pending learning/relearning events, candidate new cards, and current completed real reviews.

Action examples: `review(card_id)` (when eligible and within limits), `introduce_new(card_id)` (only with a candidate pool), `stop_for_day`, `defer` or `wait_until(event_time)`. The optimizer controls action selection **not the sampled grade**. Environment step: sample rating, call pure FSRS transition, create next due event, debit attempt and sampled duration, update cloned state. Time moves monotonically; never simulate a review before last review or after exam.

Terminal reward: `sum_i w_i × R_i(exam_at | final_simulated_state_i)`. Tracking this expected conditional reward is lower-variance than sampling a separate Bernoulli for exam recall of every card.

## Event-loop requirements
1. Build a *priority/event queue* for minute-level learning/relearning steps, possible later planned reviews and day boundaries. Preserve app's study-day elapsed rules, timezone and DST.
2. On each allowed day, initialize remaining actual attempts and seconds (minus already observed usage when replanning). On blackout days **do not submit any review**; leave pending items to next allowed day if allowed.
3. Construct eligible candidate actions: active/relearning obligations, reviews the policy proposes (including pre-due), optional NEW. Respect suspension/deletion/burial rules; each real/simulated card is one active focus at any given decision.
4. If no capacity for another attempt, end the day; if no candidate, optionally stop with unused budget. A cap is a maximum, **not a quota**.
5. For `review(card)`: sample grade, consume one attempt, sample duration if time cap active, call authoritative FSRS review transition, apply due policy and configured fuzz convention, enqueue future steps; no persistent writes.
6. If time budget would be exceeded by a sampled attempt, define a conservative admission policy (e.g., require estimated upper-bound cost or terminate before attempt); never pretend a sampled completed review took zero time. Document whether runtime simulation uses preallocated cost or post-outcome truncation; ensure realized budgets are not violated.
7. On day end: record actual simulated used resources and day summaries; on exam instant: compute terminal expected recalled count across all cards and weights.
8. Emit diagnostic flags for last-day incomplete relearning, inability to meet preemptive steps and model extrapolation.

## Reference pseudocode
```python
for rollout in range(num_rollouts):
    state = clone(snapshot)             # no database
    budget = clone_remaining_budget(progress, scenario)
    queue = make_due_event_queue(state, scenario)
    rng = rng_for_rollout(seed, rollout)
    while now < scenario.exam_at:
        now = next_allowed_decision_time(now, queue, scenario.calendar)
        if now is None: break
        actions = policy.propose(state, queue, budget, now)
        action = pick_feasible_action(actions, state, budget, now)
        if action is None:
            now = advance_time_or_day(now, queue, scenario)
            continue
        grade = grade_model.sample(action, state, now, rng)
        duration = cost_model.sample(action, grade, state, now, rng)
        if not budget.can_admit(1, duration, now):
            now = advance_time_or_day(now, queue, scenario)
            continue
        outcome = memory_model.review(state[action.card_id], grade, now,
                                      preset_for(action.card_id), calendar)
        budget.consume(1, duration, now)
        state.apply(outcome)
        queue.update(action.card_id, outcome.next_due)
    reward[rollout] = sum(weight[i] * memory_model.retrievability_at(
        state[i], exam_at, preset_for(i), calendar) for i in eligible_ids)
return aggregate(reward, budget_usage, daily_actions)
```
Pseudocode intentionally omits implementation details like tie-breaks and same-day queue transitions; actual tests must prove parity with the app.

## Candidate selection and practical tractability
With 25k cards, 10 days, and 500 attempts/day, exhaustive action-tree search is impossible. Recommended staged approach:
- **Phase A:** `NO_REVIEWS`, `REGULAR_FSRS`, due-order and greedy `ΔR / E[cost]` reference policies.
- **Phase B:** candidate-pruning/shortlisting across RSD, stability, difficulty, immediate benefit, cost, due and diversity; ensure some exploration and avoid permanently hiding cards from search.
- **Phase C:** receding-horizon rollout/lookahead or policy search over candidate ranking parameters, beam search or cross-entropy search; score policies by matched-seed rollouts. `FULLY_OPTIMIZED` is the carrier of this policy; `FSRS_PLUS_OPTIMIZED` is a composition variant.
- **Phase D:** replan daily or after reviews; full expensive search offline, cheap incremental decision between full searches. **Implemented (SLICE-10):** `rolling_replan` reconciles consumed attempts from a `ProgressLedger`, advances the start instant, and re-evaluates the four policies on only the remaining horizon (ADR-0030).

### Immediate marginal gain (heuristic only)
`MG_i(t) = Σ_g P(g|i,t) R_i(T|review at t gives g) − R_i(T|no extra review)`.
`Efficiency_i(t) = MG_i(t) / E[attempts consumed]` if denominators > 0.
These exclude many downstream opportunity costs unless rolled out. Use for candidate ordering, not as definitive global optimality proof.

**Implemented (ADR-0041):** the greedy engine (`greedy_v2`) integrates the first attempt over
the grade model and follows the deterministic `Good` continuation from each outcome, so failure
follow-ups contribute expected attempts and terminal recall. Candidates rank by expected gain
per **expected** attempt; the integer day plan and caps reserve the Good-path attempts. Monte
Carlo's `expected_gain` rank mode uses the one-step `MG` form for online selection. Neither
branches later failures again; results disclose that limitation.

## Fair policy comparisons
- Simulate policies from the **same input snapshot**, model version, available dates, budgets and weights.
- Required set: `NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, `FULLY_OPTIMIZED`; lowest-RSD and greedy heuristics are additional diagnostics. Report all five comparisons and the primary `E_D − E_B`.
- Use paired/common random-number strategies where they genuinely align stochastic events (e.g., keyed per-card event draws); do not assume a naïve RNG sequence produces meaningful pairing when policies review different cards/orders.
- Avoid tuning and evaluating the chosen policy on the same random trajectories: separate search seeds from held-out evaluation seeds, and report both.
- Add confidence intervals for **paired differences**, not just each policy mean.
- An MC policy may lose; report that honestly.

## Replanning consistency
- Existing completed real reviews and used capacity are locked. Only future decisions are optimizable.
- Reconcile a unique log ID so that real attempts are not double-counted; update state using actual persisted FSRS result, not a sampled copy.
- If inputs change during solver run, mark plan stale by source fingerprint; never silently apply it.
- Precompute a conditional fallback queue for failures; if actual outcomes diverge, recalculate and show revised priorities.
- One active card UI rule remains independent of batch optimization.

## Speed and budgets
A basic rollout with 5,000 attempts and 1,000 trajectories produces up to ~5 million review transitions, plus card-state updates and terminal RSD evaluation. This is **an upper-bound illustrative calculation**, not a validated runtime. Control costs with compact state arrays, cached FSRS preview where safe, bulk terminal evaluation, streaming statistics, candidate shortlist, process workers and explicit compute limits. Benchmark actual machine and Python↔Rust overhead before setting latency promises. Cancellation/progress belong to app/job integration layer.

**Implemented compute ceilings (ADR-0018, 2026-11-23):** `work_unit_budget` caps simulated
review attempts per rollout and is deterministic; the same cap applies to every rollout and
policy so paired comparisons stay fair. `deadline_seconds` is an optional wall-clock guard,
shared across one policy comparison; it stops further rollouts and, once expired, stops a
rollout before its next attempt. A hit yields `status=partial`, a declared termination reason,
`truncated=True`, and work-used/allowed fields. A deadline-truncated result is explicitly not
reproducible across machines. The deterministic greedy engine reports that a stochastic search
budget does not apply. Defaults remain `None`, preserving earlier behavior.

### Published starting profiles

`profiles.py` exposes `BATCH_COMPUTE_PROFILE` and `INTERACTIVE_COMPUTE_PROFILE` as **starting
points, not SLOs**:

| Profile | Rollouts | Work-unit cap | Deadline | Use |
|---|---|---|---|---|
| Batch | 5 evaluation, 1 search | none | none | GATE-1B shape; reproducible release evidence |
| Interactive | 1 evaluation, 1 search | 500 attempts/rollout | 30 s per comparison | App preview; a hit returns a labeled partial result |

They construct `PolicyComparisonOptions`/`OptimizerOptions` directly:
`BATCH_COMPUTE_PROFILE.comparison_options(evaluation_seed=7)`. Tune the numbers from measured
envelopes on the target machine; the GATE-1B record is the current batch reference, and the
interactive values are not yet measured as an SLO.

## Fuzz, max interval, due handling
The primary comparison path keeps `fuzz=off`: simulated due dates are deterministic and
comparable across policies (ADR-0012). A separate, explicitly labeled
`compare_policies_fuzz_preview` path samples one seedable `fuzz_draw` per simulated attempt
from an independent RNG, perturbs due dates only, and is reproducible for the same
`fuzz_seed`. It requires `fsrs-full` 0.4.1+ (the engine accepts the injected draw) and fails
with `UnsupportedCapability` otherwise. A preview result carries `fuzz_preview=true`,
`fuzz_seed`, and a warning; it is never the primary result. Reuse actual due-policy
normalization, max intervals and 0-day elapsed handling.

## Optimizer acceptance invariants
For *every* rollout: no persistent writes, monotonic simulation time, no impossible ratings, no invalid card IDs, no review on blackouts/after exam, no attempt cap exceeded, no negative resources, no future time traveled, and each submission costs exactly one attempt. Cross-policy rankings are statistical conclusions, not deterministic claims.
