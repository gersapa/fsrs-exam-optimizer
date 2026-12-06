# Architecture

_Status: current reference — reviewed 2026-12-06._

## Objective

Maximize the **expected number of recalled cards at the exam instant** under a calendar,
time, and attempt budget. The engine projects FSRS-6 memory transitions and grade outcomes;
results are estimates with provenance, not guarantees.

## Inputs

| Type | What it carries |
|---|---|
| `MemorySnapshot` | A consistent, timestamped set of eligible cards and the presets they reference. Card, preset, and subject IDs are UUID strings. |
| `CardMemoryState` | One card's state (`NEW`, `LEARNING`, `REVIEW`, `RELEARNING`), stability, difficulty, due time, step, review counts, and selection metadata (`deck_id`, `tags`). `user_priority` is the tier input: 1 = Vital, 2 = High-Yield, 3 = Testable; `None` means Tier C. |
| `PresetConfig` | The 21 FSRS-6 parameters, desired retention, learning/relearning steps, maximum interval, fuzzing, and version. |
| `ExamScenario` | Aware exam and plan-start instants, IANA timezone, study-day rollover, allowed/blackout dates, daily and total attempt/time caps, `Scope`, `Objective`, `Replanning`, `OptimizerOptions`, and a required keyword-only `new_card_policy`. |
| `Options` | Protection mode (`protect_a`, `protect_ab`, `protect_ab_maximize_c`), tier floors, weights, seed, rollout counts, missed-day allowance, new-card tier rules, timing search, experimental per-tier relearning reassessment thresholds (Vital, High-Yield, Testable), and `follow_up_depth` for scoring follow-up branching (default `0`). |
| `Progress` | Actual attendance, misses, and workload already used. `Progress.from_committed(...)` builds it from committed observations and undone IDs. |

## Pipeline

1. `RevisionPlanner(snapshot, scenario, options)` builds an `FsrsCalendar` and an
   `FsrsMemoryModel` unless an alternative memory/grade model is injected.
2. `planner.plan()` evaluates protection policies and returns a `Plan`:
   `adaptive` and `day_one` alternatives (`policy`, `forecasts`, `passed_validation`), the
   eligible days, miss allowance, tier sizes, and provenance (`snapshot_fingerprint`,
   `candidates_evaluated`, `memory_version`, `grade_model_id`, `grade_model_version`).
3. `planner.session(day, policy, ...)` opens a one-card-at-a-time advisory session:
   `session.next()` returns an `Attempt` or `None`; `session.rate(attempt, rating, at=...)`
   applies the result in memory.
4. The **application** commits real reviews, applies undo, and rebuilds the planner from a
   fresh snapshot and reconciled `Progress` when it wants to replan.

## Memory and grade modeling

- `fsrs_adapter.FsrsCalendar` projects study days and review instants through `fsrs_core`.
- `fsrs_adapter.FsrsMemoryModel` applies FSRS-6 transitions (including learning/relearning
  steps and elapsed-day handling) through `fsrs_core`.
- `fsrs_adapter.default_fsrs6_preset(...)` returns a `PresetConfig` from the engine defaults.
- `grade_model.ProfileGradeModel` supplies fallback grade probabilities from `fsrs-full`'s
  documented profile defaults. A caller may inject another grade model via the protocol.
- `expectation.py` values attempts deterministically under the grade model;
  `objective.py` defines the terminal expected-recall objective. The scheduler's
  `_score` normally follows a deterministic Good tail after the first graded attempt;
  `Options.follow_up_depth` can branch up to two follow-up levels over all grades.
  `expected_episode` keeps its own deterministic Good continuation and is a separate
  valuation.

## Planner search

- **Forward comparison** — `compare_strategies(planner, optimized_policy=...)` evaluates
  `NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, and `FULLY_OPTIMIZED` with matched
  inputs and paired seed streams.
- **Reverse searches** — daily workload/cap (`find_daily_workload`), latest start
  (`find_revision_start`; `method` is `manual`, `automatic`, or `full_scan`), catch-up
  workload (`catch_up_workload`), maximum new-card intake (`max_new_intake`), and the
  start-date/workload frontier (`start_workload_frontier`). `search.automatic_daily_workload`
  and `search.scan_daily_workload` back the automatic and full-scan cap modes.
- Search results are `SearchPoint` values; inspect `passed`, `unavailable_reason`, and the
  status before treating the best tested point as a recommendation.

## Scheduler

`AdaptiveScheduler` is the low-level per-day, per-card scheduler over the neutral contracts.
`planner.session(...)` wraps it for advisory use with `strategy="fully_optimized"` by default.
The scheduler is deterministic for a given snapshot, policy, seed, and grade model.
`follow_up_depth` is fixed at construction because scores are cached per instance; it is
exposed read-only. At depth 0 the relearning-alternative comparison keeps the legacy one-step
`expected_rating_gain`; at depth 1-2 it uses the same branched expected-gain-per-attempt value
that ranks the adaptive queues. The scheduler also memoizes the normalized grade distribution
per `(card state, attempt instant)`, in addition to its recall and score LRU caches; the grade
model is treated as a pure function of the card, instant, preset, memory, and previous rating.

Future work: an analytic, hand-computed depth-1/2 golden (a tiny synthetic tree with explicit
expected recall and attempt counts) would anchor the branching semantics independently of the
implementation-mirroring reference tree.

## Caching, parallelism, determinism

- `rollout_cache.RolloutCache` stores bounded checkpoints of deterministic study-day prefixes
  within one search.
- `parallel_scoring.ParallelScoring` attaches to `scheduler.batch_scorer` and scores missing
  card batches in a persistent `ProcessPoolExecutor` using the `spawn` context. Each worker
  builds its own `FsrsCalendar`, `FsrsMemoryModel`, and `AdaptiveScheduler`. Parallelism
  starts only for batches of at least 256 uncached scores; `workers=1` and smaller batches
  use the in-process path. Output order and values match the serial path, and planner clones
  made during searches carry the attached scorer.
- `parallel_scoring.ScoreCache` is a bounded (200,000-entry), lock-protected cache keyed by
  scoring depth, card, and time window. `group_unseen=True` reuses scores for equivalent new
  cards; `time_independent_grades=True` broadens reuse when the grade model does not depend
  on time. Review-day reuse applies only when `follow_up_depth` is `0`.
- Seeds, snapshot fingerprints, engine version, grade-model id/version, and option values are
  the determinism inputs. `Plan` records the scoring depth alongside the model provenance;
  callers that persist results should also record the remaining `Options` values.

## Module map

| Module | Role |
|---|---|
| `models.py` | Versioned neutral DTOs, enums, validation, serialization. |
| `errors.py` | Typed public errors. |
| `fsrs_adapter.py` | The only runtime `fsrs_core` memory/calendar implementation. |
| `grade_model.py`, `grade_protocol.py` | Fallback grade model and the grade-model port. |
| `memory_protocol.py`, `calendar_protocol.py` | Injected memory and calendar ports. |
| `expectation.py`, `objective.py` | Deterministic attempt valuation and terminal objective. |
| `study_calendar.py`, `scope.py`, `state.py`, `synthetic.py` | Calendar projection, card scope, pure state application, synthetic interval conversion. |
| `orchestrator.py` | `RevisionPlanner`, policies, options, plan/session search. |
| `scheduler.py` | `AdaptiveScheduler` and `Attempt`. |
| `search.py` | Strategy comparison and reverse searches. |
| `parallel_scoring.py`, `rollout_cache.py` | Parallel scoring and shared-prefix checkpoints. |
| `inputs.py` | Deck-weight resolution and committed-review input. |
| `calibration_label.py` | Calibration provenance for grade-model forecasts. |

## Boundaries

- No UI, server, database, or persistence. The library never writes reviews or due dates.
- The simulator distribution is not part of this package.
- `fsrs_core` must be exactly 0.4.1; the package raises `ImportError` otherwise.
- No global-optimality claim: forecasts are expected values under a model, with uncertainty.
