# API reference

_Status: current reference — reviewed 2026-12-06._

The public surface is `revision_planner.__all__` (37 names). Signatures below were checked
against the source on 2026-12-05; see
[`archive/2026-11-30-audit.md`](archive/2026-11-30-audit.md) for the original import.

## Entry points

```python
RevisionPlanner(snapshot, scenario, options, *, progress=None, memory=None, grades=None)
planner.plan(*, progress=None, trace_for_policy=None) -> Plan
planner.session(day, policy, cards=None, *, attempts_used=None, seconds_used=None,
                strategy="fully_optimized", now=None, session_end_at=None,
                revision_attempts=None) -> Session
session.next() -> Attempt | None
session.rate(attempt, rating, at=...) -> None
```

## Models and enums

| Name | Required arguments / notes |
|---|---|
| `CardState` | Enum: `NEW`, `LEARNING`, `REVIEW`, `RELEARNING`. |
| `Rating` | Enum: `AGAIN`, `HARD`, `GOOD`, `EASY`. |
| `MemorySnapshot` | `snapshot_id`, `subject_id`, `created_at`, `cards`, `presets`; optional `source_fingerprint`, `schema_version`. |
| `CardMemoryState` | `card_id`, `preset_id`, `state`, `created_at`; optional `deck_id`, `tags`, `user_priority`, FSRS fields. `user_priority` is the tier input: 1 = Vital, 2 = High-Yield, 3 = Testable; `None` means Tier C. |
| `PresetConfig` | `preset_id`, `parameters`, `desired_retention`; optional steps, maximum interval, fuzzing, version. |
| `ExamScenario` | `scenario_id`, `exam_at`, `plan_start_at`, `time_zone`; optional calendar/caps/scope/objective/replanning/optimizer; **required keyword-only `new_card_policy`**. |
| `NewCardPolicy` | `mode` (`none`, `capped`, `optimizer_decides`), `maximum_per_day`; optional `candidate_pool_ref`. |
| `Policy` | `protection_start`, `reserve_fraction`; optional `workload_fraction`, `b_protection_start`. |
| `Options` | `mode`, `a_floor` (may be `None` when Tier A has no existing cards); defaults for `b_floor=0.85`, weights `(9,5,2)`, rollouts `2/8`, seed `193`, `minimum_joint_success=1.0` (must be in `(0, 1]`), and the remaining tier/new-card/timing options. Populated protected tiers require a target; `protect_c` requires existing Tier C cards. Optional `reassess_vital_relearning`, `reassess_high_yield_relearning`, and `reassess_testable_relearning` flags (default off) with `*_relearning_after` thresholds; a true flag with threshold `0` reassesses immediately. `follow_up_depth` (0–2, default `0`) branches scoring follow-ups over all grades; `0` keeps the Good-only tail. |
| `Progress` | Attendance/miss/workload state; `Progress.from_committed(reviews, *, today, eligible_days, attended=(), missed=(), undone_ids=())`. |
| `MAX_FOLLOW_UP_DEPTH` | Public constant: the largest accepted `Options.follow_up_depth` (currently `2`). Consumers can use it to bound their own configuration instead of hardcoding the limit. |

## Results

- `Plan` — `adaptive`, `day_one`, `eligible_days`, `initial_miss_allowance`,
  `remaining_miss_allowance`, `tier_sizes`, `snapshot_fingerprint`, `candidates_evaluated`,
  `memory_version`, `grade_model_id`, `grade_model_version`, `follow_up_depth`.
- `Alternative` — `policy`, `forecasts`, `passed_validation`.
- `Forecast` — `pattern`, `extra_misses`, `rollouts`, `recalls`, `attempts`, `joint_success`,
  `shortfalls`, `tiers`, `weighted_recalls`, `weighted_new_recalls`, `rollout_recalls`, and
  `joint_success_with_c_target` (`float | None`): the fraction of rollouts that pass
  validation **and** meet the Tier C floor. It is `None` when Tier C is protected or has no
  target or cards.
- `TierForecast` — `existing`, `new`, `untouched_cards`, `eligible_cards`,
  `existing_protected`, `new_requirement`, `coverage_requirement`.
- `CohortForecast` — `cards`, `expected_recalls`, `target_cards`, `shortfall_cards`,
  `success_fraction`, `status`.

## Strategy comparison and reverse searches

```python
compare_strategies(planner, *, optimized_policy=None) -> StrategyComparison

find_daily_workload(planner, daily_caps, *, max_points=None, on_candidate=None, memoize=None,
                    date_overrides=None)
find_revision_start(planner, start_dates, daily_cap, *, pre_revision="no_study",
                    pre_revision_daily_cap=None, max_points=None, on_candidate=None,
                    memoize=None, method="manual", date_overrides=None)
catch_up_workload(planner, prior_daily_cap, daily_caps, *, max_points=None,
                  on_candidate=None, memoize=None)
max_new_intake(planner, new_caps=None, *, max_points=None, on_candidate=None, memoize=None)
start_workload_frontier(planner, start_dates, daily_caps, **search_options)
```

Strategy constants: `NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, `FULLY_OPTIMIZED`.
`find_revision_start(method=...)` accepts `manual`, `automatic`, or `full_scan`.

Reverse searches keep the caller's scheduling options. A Tier C recall target is a benchmark
for forward plans; for reverse searches it is also an acceptance threshold, so a candidate
passes only if its Tier C existing recall meets the target. Set `Options.protect_c=True` to
make Tier C a protected floor in both directions.

`SearchPoint` carries `minimum_joint_success` (copied from `Options.minimum_joint_success`,
default `1.0`). Its `passed` property requires both `passed_validation` and, when present,
`joint_success_with_c_target >= minimum_joint_success`, so the Tier C target gates reverse
search without changing scheduling.

`date_overrides` pins specific dates to their configured caps while the candidate cap applies
to the remaining days. `max_new_intake` no longer forces `maximize_new_starts`; set that
option on the planner when the search should prioritize new starts.

`plan()` evaluates the configured day-one policy directly when `fixed_protection_quota` is
set, and skips the protection-policy search when no tier floor applies. `evaluate_day_one()`
exposes that fixed-policy evaluation.

Advanced cap searches live in `revision_planner.search`:
`automatic_daily_workload(planner, ceiling, *, reference_cap=None, on_candidate=None,
memoize=None, date_overrides=None)` and `scan_daily_workload(planner, caps, *,
on_candidate=None, memoize=None, date_overrides=None)`.

## Parallel scoring

Not part of `__all__`; import from the module:

```python
from revision_planner.parallel_scoring import ParallelScoring, ScoreCache

ParallelScoring(scheduler, workers, *, group_unseen=False, cache=None,
                time_independent_grades=False)
```

`ParallelScoring` is a context manager. On enter it sets `scheduler.batch_scorer`; on exit it
clears it and shuts the pool down. `scheduler` is `planner.scheduler`.

```python
planner = RevisionPlanner(snapshot, scenario, options)
with ParallelScoring(planner.scheduler, workers=8):
    plan = planner.plan()
```

Behavior:

- `ProcessPoolExecutor` with the `spawn` context; one calendar/memory model per worker.
- Batches below 256 uncached scores, and `workers=1`, run in-process.
- Results preserve input order and match the serial path.
- `ScoreCache` is bounded at 200,000 entries and lock-protected; optional flags:
  `group_unseen`, `time_independent_grades`.

## Errors

All derive from `ExamOptimizerError`:

`InvalidScenario`, `InvalidMemorySnapshot`, `InsufficientBehaviorData`,
`UnsupportedCapability`, `StaleSnapshot`, `InfeasibleTarget`, `OptimizationBudgetExceeded`.

## Protocols and adapter

- Ports: `CalendarPort`, `MemoryModel`, `FuzzCapableMemoryModel`, `GradeModel`; helpers
  `Elapsed`, `supports_fuzz_draw`.
- `fsrs_adapter.FsrsCalendar`, `fsrs_adapter.FsrsMemoryModel`,
  `fsrs_adapter.default_fsrs6_preset(preset_id, *, desired_retention, ...)`.

## Example

```python
from revision_planner import RevisionPlanner, compare_strategies, find_daily_workload

planner = RevisionPlanner(snapshot, scenario, options)
plan = planner.plan()
forecast = plan.adaptive.forecasts[0]
comparison = compare_strategies(planner, optimized_policy=plan.adaptive.policy)
workload = find_daily_workload(planner, (0, 2, 4, 6))
```

A complete runnable version is `python -m revision_planner.example`.
