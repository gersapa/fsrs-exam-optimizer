# 08 — Testing, calibration, evaluation and acceptance criteria

## Required test layers

### 1. Domain/contract tests
- Validate valid/invalid `ExamScenario`, timezone, exam instant, blackout dates, per-day caps, negative/NaN values, enum and objective compatibility.
- Validate snapshot: unique cards, linked presets, 21 finite weights within actual engine bounds, correct NEW null-state semantics, no bogus timestamps, preserved cards after serialization.
- Verify generated plan's card IDs are in allowed scope and eligible; no suspended/deleted items by default.
- Verify all four policy identifiers exist, normalize their legacy aliases, and share one
  `PolicyComparison` contract; the primary comparison is `E_D − E_B`.
- Verify both `GreedyOptimizer` and `MonteCarloOptimizer` conform to the same interface and result schema (even when one reports unsupported features).

### 2. FSRS parity and same-day semantics
- For all four ratings and each app state (NEW, LEARNING, REVIEW, RELEARNING), compare adapter to authoritative `fsrs_core` output at fixed state and timestamp.
- Include different presets, 0 elapsed engine days, study-day cutoff, DST, max interval, empty/multiple learning-step presets, leech policy and fuzz convention.
- Confirm simulated preview/review does **not** write to app database; original objects remain unchanged after thousands of transitions.
- Compare RSD at exam against existing RSD path for no-future-review cards where their day semantics align.

### 3. Simulation invariants: property-based where practical
- All simulated actions before exam and on allowed study dates only.
- Every simulated rating costs exactly one attempt; every extra relearning rating also costs one; 500/day hard cap never breached across any stochastic path.
- If a time cap is set, no completed attempt makes the realized consumption breach it under the documented admission rule.
- Remaining caps never negative; no double-checked real log IDs; no impossible time travel.
- Real memory snapshots and review logs unchanged after optimization.
- An empty cap yields empty plan and the correct `NO_REVIEWS` projection.
- A forced Again chain uses repeated resources; forced successes graduate according to current preset steps.
- New-card introduction consumes its own first-learning costs and cannot happen when `new_card_policy=none`.
- An interrupted/blackout learning step carries to next allowed date or remains unfinished at exam.
- Every policy starts from the same immutable snapshot; `NO_REVIEWS` performs no attempts;
  `FSRS_PLUS_OPTIMIZED` never displaces a mandatory `REGULAR_FSRS` review in its default form;
  `FULLY_OPTIMIZED` can ignore due priority.
- Policy comparisons compute all five differences correctly, including negative values, and
  report capacity allowed versus used.

### 4. Reproducibility
- Same frozen snapshot, params, behavior model, engine, seed and options produces equivalent action/ranking and summary stats.
- Changing seed changes simulated sampled outcomes but not input data; overall means should converge with increasing sample count in controlled toy cases.
- Search seed and held-out evaluation seed sets are distinct; evaluate model/policy selection bias.
- Serialization and schema migrations preserve deterministic interpretation; record environment/library versions.

### 5. Analytical toy problems
Construct tiny cases for independent checks:
- **One card, one review date, fixed grade:** pure engine output matches terminal expectation exactly.
- **Two cards, one slot:** choose the review with higher modeled marginal exam gain; not necessarily lowest RSD.
- **Two days, one card, repeat allowed:** examine interplay of early learning versus late refresh and known forced outcomes.
- **Two cards, relearning cost:** case where a high raw-gain card is worse under hard budget because it is prone to multiple attempts.
- **No additional reviews:** `ΣRSD` is the objective and no actions occur.
- **Optimal known small MDP:** enumerate all actions/outcomes for a tiny horizon, compare heuristic/MC results and convergence without claiming full-scale global optimum.
- **No benefit from extra action:** allowed cap need not be exhausted.

### 6. Behavior model calibration
- Chronological train/validation/test split; separate by state and step.
- Metrics: Brier, log loss, reliability curves and calibration intercept/slope for Again vs recall and the four-class distribution where meaningful.
- Coverage counts by `R` bin, difficulty, preset, interval, same-day state; flag off-policy sparse cells.
- Relearning episode length distribution and incomplete/censored episodes; measured versus predicted costs.
- Duration sample availability and fit (if 5h/day supported), by state/grade and missingness.
- Sensitive to historical manual parameter edits, resets, imported/retracted logs.

### 7. Policy comparisons
Policies: `NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, `FULLY_OPTIMIZED`; lowest-RSD
and greedy heuristics are additional diagnostics. Use identical snapshots, constraints,
behavior models and held-out evaluation draws, with properly paired differences where possible.
The primary result is `E_D − E_B`.

Required edge cases: no card due under regular FSRS but optimization still has value; regular
FSRS consumes the whole daily capacity (no supplementation); relearning displaces other cards;
fully optimized uses fewer than the maximum attempts; no study days; two policies tie; fully
optimized underperforms regular FSRS; fallback model is explicitly labelled; learning cards
without an ordinary RSD estimate are handled. Never assert that Monte Carlo must outperform the
simpler policies.

Expected-value greedy (ADR-0041) adds: fixed-GOOD equivalence with the deterministic Good plan;
fixed-AGAIN pessimism and charged follow-ups; a constructed Good-vs-expected ranking reversal;
`expected_attempts` reported separately from the reserved `planned_attempts`; the missing
`last_rating` warning and row-0 fallback; and grade-model identity in run IDs and quality. The
25k timing guard must be measured, not raised silently.

Report: policy recalls; all five differences with denominators; Monte Carlo standard error /
CI; realized attempts/time distributions; completed/new/relearning attempts by day; coverage;
solver runtime/memory; model risk warnings. A non-significant difference or worse MC outcome is
a valid result.

### 8. Performance and concurrency
- Target dataset: 25k eligible cards, 10 allowed days, 500 attempts/day, varied preset and learning states.
- Benchmark separate costs: extraction, model inference, candidate scoring, trajectory simulation, policy search, terminal aggregation and serialization.
- Evaluate 100/1k/10k trajectories or realistic compute budgets, with actual timing and memory use; set performance SLOs only after measurements.
- **Measured 2026-11-23 (Python allocation only, `tracemalloc`):** Gate-1 greedy 25k peak
  113.4 MiB; GATE-1B four-policy 25k one-rollout memory proxy 55.5 MiB; five-rollout memory
  profile 61.7 MiB. Native Rust memory is outside `tracemalloc`'s view, so these are floors,
  not total process memory. A clean GATE-1B run passed staggered 454.5 s (< 600) and legacy
  190.5 s (< 240); the instrumented five-rollout memory run is not a timing measurement.
- Test cancellation/checkpointing at app worker layer, stale fingerprint detection and safe result discard.
- Large snapshots extracted by chunks; no DB access per simulated review; OS/CPU resource usage bounded.

## Statistical integrity
**Three different uncertainty products:**
1. Monte Carlo CI for *estimated policy expected reward*.
2. Predictive interval for future realized outcome under the current model.
3. Sensitivity/uncertainty due to poorly identified behavioral/memory model parameters.

A 5th–95th percentile interval of trajectories is a predictive interval, **not** automatically a 90% CI for the estimated mean. On policy comparisons use held-out evaluation trajectories and paired difference uncertainty.

## Validation against real learning
Counterfactual reviews are not in historical logs. Simulation gains are model-dependent, particularly at unusually early/late review times. To substantiate improved recall, conduct future prospective comparisons, ideally randomizing eligible cards or study blocks across alternative policies and testing retrieval near exam time. Avoid inferring causal benefit from observational data alone. For medical exam readiness, card recall and solving new clinical vignettes are different endpoints.

## Release gates
| Gate | Objective acceptance |
|---|---|
| G0 Data | Real profile read-only coverage report and snapshot contract validated |
| G1 FSRS | Pure transition/retrievability parity, no writes, exact calendar tests |
| G2 Simulator | All hard caps and learning/relearning transitions pass forced-path tests |
| G3 Policies | Four policies share one contract; A is deterministic; B, C, and D are compared with paired held-out trajectories; primary `E_D − E_B`; replacements of the D engine do not change the comparison API |
| G4 Orchestrators | Scenario frontier and inverse search results are consistent/feasible; new-card errors graceful |
| G5 Integration | Real reviews stay authoritative; stale plans are detected; normal modes unchanged |

Use test failures to block progression; do not paper over missing source evidence with a fictitious benchmark.
