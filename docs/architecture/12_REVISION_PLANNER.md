# 12 — Revision Planner

The revision planner turns synthetic tier specs and an `ExamScenario` into a **protection
policy** and paired-rollout forecasts of exam-day recall. It is a policy planner, not a
`ScheduleOptimizer`: see [ADR-0044](../decisions/0044-revision-planning-engine.md).

## Public surface

| Call | Returns | Use |
|---|---|---|
| `run_revision_simulation(request, *, workers, progress=None)` | `RevisionSimulationResult` | The composite the Revision Simulator page calls; `workers` is caller-supplied |
| `plan_revision(request, *, memory_model, calendar, grade_model)` | `RevisionPlan` | Planning only, no strategy comparison |
| `build_synthetic_snapshot(collection, scenario, *, seed)` | `MemorySnapshot` | Reuse the deterministic collection elsewhere |

`RevisionRequest` carries the scenario, the synthetic collection, the options, the strategies
to compare, an optional backward-search request, and an optional projection instant.

## Who decides the values

The library implements behaviour; it does not choose settings. Every field that changes a
number is required from the caller:

| Source | Required values |
|---|---|
| `ExamScenario` | exam instant, plan start, time zone, caps, blackouts, scope, new-card policy |
| `RevisionTierSpec` (×3) | studied, unseen, stability, difficulty, importance weight, recall target, new/c... goals, extra-new toggle |
| `SyntheticRevisionCollection` | preset, subject id, two deck ids, two deck weights |
| `RevisionOptions` | mode, absence fraction/pattern, joint-success threshold, attempt seconds, search and validation rollouts, seed, regular new intake, additional/allowed new tiers, new and coverage goals, fixed protection quota, timing search |
| `RevisionRequest` | strategies, projection instant (`recall_at`, may be explicit `null`), card sample size |

The per-tier card sample is required at every layer too: `RevisionCardComparison` has no
per-tier fallback.

`None` is only an explicit sentinel: no missed-day cap, no protection quota, every tier
allowed for new cards, or no backward search. Opt-in capabilities (relearning reassessment)
default to off and are inert until enabled. Tier C protection is derived from its target —
there is no separate boolean.

Three things are deliberately internal, because they are algorithm semantics rather than
settings: the 12-attempt Good-continuation bound in the scheduler, the refinement fractions
(0.25/0.5/0.75) and four finalists in the plan search, and the 256-card threshold that decides
whether a scoring batch is worth sending to a pool. They change a forecast only by changing
the engine version, and are recorded in ADR-0044.

Models are seams: `memory_model`, `calendar` and `grade_model` may be injected on
`run_revision_simulation` and `plan_revision`. Omitting them selects the authoritative FSRS-6
adapter and the ADR-0019 generic profile grade model; an application with a fitted or
calibrated model must pass it.

## Anatomy

| Module | Responsibility |
|---|---|
| `revision/synthetic.py` | Deterministic tier collection; `interval_ratio`; source fingerprint |
| `revision/scheduler.py` | `AdaptiveScheduler` ranks cards by expected exam-day recall gained per attempt; `Session` fills one study day |
| `revision/planner.py` | `RevisionPlanner`: protection floors, absence patterns, paired rollouts, SOO/full-scan timing search |
| `revision/search.py` | Four-strategy comparison and the five backward searches |
| `revision/cards.py` | Sampled per-card traces with exact rating timelines |
| `revision/scoring.py` | Optional process-pool scoring (serial by default) |
| `revision/simulation.py` | The composite runner and result assembly |

## Semantics worth knowing

- **Tiers.** Cards with `user_priority` 1/2/3 are Tier A/B/C. Tier A is always protected; Tier
  B whenever the mode is not `protect_a`; Tier C only with `protect_c` and a target.
- **Floors.** `floor = recall_target × studied cards in the tier`; the floor is met from the
  *existing* cohort only, so started new cards can never mask a shortfall.
- **Protection policy.** `RevisionPolicy(protection_start, reserve_fraction, workload_fraction,
  b_protection_start)` fixes the session ordinal at which each tier's reserved slots open, how
  much of the daily cap is reserved, and how much of the cap is used.
- **Objective per mode.** `protect_a` maximizes weighted recall of the discretionary tiers;
  `protect_ab` minimizes attempts subject to both floors; `protect_ab_maximize_c` maximizes
  Tier C's weighted recall.
- **Absence patterns.** `full`, `scattered`, and `final` missed-day patterns are simulated with
  the same seed stream so comparisons stay paired.
- **Strategies.** The four `PolicyId` values mean the same thing as in ADR-0029.
  `FSRS_PLUS_OPTIMIZED` serves ordinary due work first and gives residual capacity to the
  optimizer; `FULLY_OPTIMIZED` lets the optimizer own the budget.

## Determinism

Grades are drawn from `int.from_bytes(blake2b(f"{seed}:{card_id}:{attempt_index}")) / 2**64`
and interpreted over the normalised grade distribution. Previews never fuzz. Search uses
`seed + 0`; validation uses `seed + search_rollouts`. The synthetic collection uses one
`random.Random(seed)` in tier order.

## Parallelism

`workers` is a **required** argument with no library default: the calling application owns its
process budget and passes the count it is configured to use (`1` means serial). `workers > 1`
installs a `ProcessPoolExecutor` with the `spawn` context and a 256-card batch threshold.
Results must be identical for any worker count. A service must run the simulation in a
background job: spawning a pool inside a request handler multiplies processes, duplicates the
card snapshot, and leaks pools on disconnect.

The pool dispatches **cache misses only**. `AdaptiveScheduler.score` is an introspectable
`ScoreCache`, and `ParallelScoring.score` checks it before sending a batch; worker results are
written back so later sessions reuse them. This matters because a plan search re-scores the
same card at the same instant under many candidate policies — in a 6,000-card, 5-day run,
73% of lookups (373,262 of 511,639) are hits. An earlier version dispatched every card and
spent most of its time recomputing hits in workers: 4 workers ran at 0.84× serial.

Measured on this machine (8 logical cores, serial compared with 4 and 8 workers, identical
payloads):

| Scenario | Serial | 4 workers | 8 workers |
|---|---:|---:|---:|
| 6,000 cards / 5 days / cap 600 | 54.7 s | 33.0 s (1.66×) | 30.5 s (1.79×) |
| 20,000 cards / 4 days / cap 1,000 | 175.6 s | 89.9 s (1.95×) | not measured |

Keep small runs serial: below roughly 1,000 cards the spawn and pickle cost exceeds the
saving. On Windows the caller must be a real module with an `if __name__ == "__main__"` guard,
because `spawn` re-imports the main module.

## Performance envelope

The reference scenario — 40,000 cards, 30 days, 25 eligible days, 800 attempts/day, one paired
seed — measures roughly: no revision 0.3 s, regular FSRS 5 s, hybrid 19 s, fully optimized
~311 s single-run. Treat these as measured points, not targets; there is no interactive
latency promise for collections of that size.
