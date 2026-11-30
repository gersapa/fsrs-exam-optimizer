# 02 — Versioned input/output contracts (proposed)

> Contract examples are **design proposals**, not implemented classes. An engineer should reconcile the exact types and the app's existing FSRS conventions before freezing API v1.
>
> **Implementation status (SLICE-01–06, 2026-11-22):** `MemorySnapshot`, `CardMemoryState`, `PresetConfig`,
> `ExamScenario`, `ScheduleResult`, `BaselineForecast`, the typed errors, and
> `optimize_schedule`/`no_extra_reviews` are implemented in `src/fsrs_exam_optimizer/contracts/`.
> `MemorySnapshot` also has canonical `to_dict()`/`from_dict()` round-trip serialization at
> schema `0.1.0` (SLICE-03). `BaselineForecast` carries its own schema, deterministic run ID,
> explicit `baseline`/`denominator` labels, and full engine/model/parameter/snapshot provenance
> (SLICE-04). `SimulationResult` and the `GradeModel`/`Policy` ports are implemented for
> simulation (SLICE-06). **POLICY-01–04, GATE-1B, SLICE-08, SLICE-07A, SLICE-09, and SLICE-10
> (2026-11-23)** implement policy identity/comparison, all four policies, bounded Monte Carlo
> Policy D, synthetic and labelled external calibration DTOs (ANKI-02, ADR-0036), scenario
> comparison, and an evaluated workload frontier. The default `compare_policies` returns all four results and five comparisons;
> `optimize_new_card_allocation` is typed unsupported. `POLICY_SCHEMA_VERSION` is `0.2.0`.
> `rolling_replan` returns a policy-aware `PolicyComparison` under ADR-0030. Field names in code are additive-safe versions
> of this proposal; JSON Schemas for the twelve core JSON-emitting DTOs (snapshot, scenario,
> schedule result, baseline, policy comparison, ledger, scenario comparison, workload frontier,
> allocation, calibration report, review observation, and simulation result) plus the
> exploratory `DurationModelReport` and the app `exam_calibration_observations/1` export
> schema exist under
> [`../contracts/schemas/`](../contracts/schemas/) and are
> validated by `tests/contract/test_json_schemas.py` (SLICE-12/12A/12B/12C/12D). Policy
> selection remains a `compare_policies` argument; `ExamScenario` retains its legacy optional
> `baseline` field.
>
> **Verified against both siblings on 2026-11-22 (SLICE-00).** The DTOs map to the current
> schema with four corrections: (1) `deck_id`/`tags` come from the `browser_cards` projection,
> not `cards`; (2) fuzz is a boolean (`presets.enable_fuzzing`), not a policy enum; (3) user
> card priority (`card_priorities.priority`, 1–5) is not an objective weight; (4) `source_kind`
> exists only on session items, so it is optional and unknown for stream reviews. NEW cards
> carry `step=0`, not `null`. **Re-verified against `fsrs-full` 0.4.1 (`5e3910e`) on
> 2026-11-23 (ADR-0031); the 0.4.0 observations remain historical.** See
> [`../tasks/slices/2026-11-22-SLICE-00-verification.md`](../tasks/slices/2026-11-22-SLICE-00-verification.md).

## Essential DTOs

### `MemorySnapshot`
- `schema_version`: semver or integer schema version.
- `snapshot_id`, `created_at`, `source_fingerprint`, `source_revision`/`watermark`, user/scoped collection ID (opaque), `eligible_card_count`.
- `cards: list[CardMemoryState]`; entire eligible scope or stable paginated/chunked stream normalized by adapter.
- `presets: map[preset_id, PresetConfig]` with the exact 21 FSRS weights, study and relearning steps, max interval, fuzzing policy and per-preset desired retention.
- `calendar`: IANA timezone, local day-start hour, study-day semantics.
- `behavior_model_ref` and optional `review_observations` or behavior-model features; avoid shipping raw card content to engine.
- Optional `candidate_new_cards` in a separate pool with known eligibility and costs (do not treat unseen material as pre-learned).

### `CardMemoryState`
`card_id` (stable opaque ID), `deck_id`, tags/scope metadata, `preset_id`, `state` enum `{NEW, LEARNING, REVIEW, RELEARNING}`, `step`, `stability`, `difficulty`, `due_at`, `last_review_at`, optional `last_rating`, `created_at`, `reps`, `lapses`, override/retention source, suspended/buried/deleted flags (or pre-filtered), optional priority `weight`. Define null S/D for NEW; store timestamps as offset-aware UTC strings; do not invent RSD for new cards. `last_rating` is the previous submitted rating, used by the grade model for LEARNING/RELEARNING plan-time rows; it is omitted when unknown and forbidden on NEW. `deck_id` and `tags` come from the application's `browser_cards` projection; `step` is `0` for NEW. A separate `user_priority` field may carry the app's 1–5 priority, but it is scope metadata — never the objective weight.

### `PresetConfig`
`preset_id`, `version`, `parameters: float[21]`, `parameter_hash`, `learning_steps_seconds`, `relearning_steps_seconds`, `desired_retention`, `max_interval_days`, `enable_fuzzing: bool`, `new_per_day`, `reviews_per_day`, possible card/deck/group retention overrides. Validate each card's `preset_id` resolves. Historical logs can include hash even where full old weights unavailable. `parameter_hash` is computed from the weights (sha256 prefix), not stored on the preset row.

### `ReviewObservation` (for model training only)
`card_id`, chronological `review_time`, `study_day`, `rating`, `state_before`, `step_before`, `state_after`, `step_after`, `stability_before/after`, `difficulty_before/after`, `elapsed_study_days`, `elapsed_engine_days`, `scheduled_interval_days/seconds`, optional `duration_ms`, `preset_version`, `parameters_hash`, `effective_desired_retention`, timezone/day-start metadata, optional source/session context. It also carries the app's `sequence: int | None` and `log_id: str | None`. Adapters must order observations by `(review_time, sequence, log_id)` using `sort_observations` and segment resets with `split_reset_episodes` (F-10); a duplicate non-null `log_id` is rejected. Model training must tolerate partial/old records. `source_kind` is available only when the log is linked to a `review_session_items` row; stream reviews have none, so treat it as unknown rather than imputing it.

### Policy identifiers

`PolicyId` is a closed enum: `NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`,
`FULLY_OPTIMIZED`. Meanings are fixed by ADR-0029. `NO_EXTRA_REVIEWS` is a legacy alias of
`NO_REVIEWS`; `CONTINUE_STANDARD_POLICY` is the legacy label for `REGULAR_FSRS`. Aliases are
accepted at input boundaries and normalised before evaluation; they are never emitted as the
canonical name.

### `ExamScenario`
- `scenario_id`, `exam_at` (timezone-aware instant), `plan_start_at`, `time_zone`, `day_start_hour`.
- `allowed_study_dates` or bounded rule plus explicit `blackout_dates`; canonicalize to a single exact allowed set; no implicit reviews on excluded days.
- `daily_attempt_cap`: one number or date→number map, `daily_time_cap_seconds` optional, `total_attempt_cap` optional, `total_time_cap_seconds` optional. All active caps enforced simultaneously.
- `scope`: included/excluded decks, tags, and card IDs; suspended/buried behavior.
- `new_card_policy`: `{mode: none|capped|optimizer_decides, maximum_per_day, candidate_pool_ref}`.
- `objective`: `maximize_expected_recall` initially; `minimize_workload_for_target` handled by orchestrator; optional weights and risk tolerance.
- `optimizer`: the full `OptimizerOptions` block (`seed`, rollout counts, seeds, `work_unit_budget`, `deadline_seconds`). A legacy top-level `seed` alias is still emitted.
- `schema_version` (`0.1.0`) is part of the canonical payload. `to_dict()` / `from_dict()` round-trip every field, ignore unknown additive keys, and accept legacy payloads that omit `schema_version` or carry only the top-level seed.
- `policies`: **not an `ExamScenario` field (D5 accepted, 2026-11-22).** Policy selection is a
  `compare_policies` argument, so scenario serialization does not encode policies. The complete
  scenario payload changes run-ID/fingerprint inputs once (SLICE-15); it is stable afterwards.
  Legacy `baseline` (`no_extra_reviews`/`continue_standard_policy`/
  `supplied_reference_policy`) is accepted as a compatibility alias for a single-policy request.
- `replanning`: `{mode: static|rolling, trigger: review|day|manual, replan_budget}`.
- `solver_options` via engine-specific namespace; `seed`, search/evaluation rollout counts and
  seeds, simulation count, compute budget and optional deadline. `OptimizerOptions` carries
  `seed`, `search_rollouts`, `evaluation_rollouts`, `search_seed`, `evaluation_seed`,
  `work_unit_budget`, and `deadline_seconds`; the Monte Carlo engine records both seeds
  separately in diagnostics and quality. `work_unit_budget` is a deterministic per-rollout cap
  on simulated review attempts; `deadline_seconds` is an optional app-configured wall-clock
  guard. Both default to `None` (ADR-0018). A hit stops the rollout, sets
  `status=partial`, records `termination_reason` (`work_unit_budget` or `deadline`) and
  `truncated=True`, and never presents the result as a full search. A deadline-truncated
  result is machine-dependent and is labeled as such.

### `ProgressLedger` (rolling replanning)
- Implemented fields: `completed_review_ids`, `attempts_used_by_study_day`,
  `seconds_used_by_study_day`, `committed_new_cards_by_day`, `last_real_review_at`,
  `current_snapshot_fingerprint`, `existing_plan_id`.
- `to_dict()` carries `schema_version` and `from_dict()` validates it and parses ISO date keys;
  unknown additive keys are ignored, so an app can persist and reload the ledger. The payload
  has a JSON Schema at [`../contracts/schemas/progress_ledger.schema.json`](../contracts/schemas/progress_ledger.schema.json).
- Must be sourced from actual review logs or a strongly consistent app ledger; no simulated action increments the real ledger.
- Idempotent reconciliation: review IDs are canonicalized and must be unique; the same ledger
  reconciles to the same remaining caps; no negative remaining capacities; historical/day locks
  cannot be modified by optimizing.
- `seconds_used_by_study_day` is recorded but does not constrain a plan until ADR-0015 supplies
  a time model. Committed new cards are recorded with an explicit unsupported warning.

### `rolling_replan` (ADR-0008, ADR-0030)
`rolling_replan(snapshot, scenario, progress, *, policies=ALL_POLICIES, options=None,
replan_at=None, ...)` returns a `PolicyComparison` for the remaining horizon:
- rejects a ledger whose `current_snapshot_fingerprint` differs from the supplied snapshot with
  `StaleSnapshot`;
- advances `plan_start_at` to the latest of the scenario start, `last_real_review_at`, and the
  optional caller-supplied `replan_at`;
- drops elapsed study days and subtracts consumed attempts from remaining daily and total caps,
  clamping at zero;
- never replays completed reviews; memory comes from the refreshed snapshot;
- stamps `run_id` as `replan-<hash>` and folds the ledger fingerprint into the shared-conditions
  fingerprint;
- rejects duplicate IDs, usage on a non-effective study day, a review at/after the exam, and
  time budgets with typed errors.

The application selects the advisory policy and maps its `PolicyResult.daily_schedule` into its
plan view.

## Schedule result
`ScheduleResult` includes:
- `schema_version`, `run_id`, `scenario_id`, `snapshot_fingerprint`, `engine_id`, `engine_version`, `memory_model_id/version`, `behavior_model_id`, seed, solver/simulation settings, timestamps.
- `status`: `feasible|infeasible|partial|unsupported|stale|insufficient_data` and structured reasons/warnings.
- `daily_plan: [DailyPlan]`, ordered by local allowed study date. Each `DailyPlan` has `study_date`, ordered `PlannedAction` card IDs, `action_type` (review/new), `priority`, suggested window (optional), `expected_attempts`, `predicted_attempt_quantiles`, `expected_seconds`, `remaining_budget`, and alternatives/fallback queue.
- `predictions`: policy results and the five comparisons below, mean per-card RSD, predictive distribution and epistemic sensitivity separately, `cards_not_selected`, daily expected marginal gain, expected recall by selected deck/tag if requested. Legacy single-baseline fields may remain as additively labelled aliases.
- `quality`: simulation count, standard error of mean paired improvement, evaluation confidence intervals, held-out calibration warnings, percentage of history out-of-distribution, runtime and termination reason.
- `diagnostics`: optional engine-specific scores, marginal-gain ranks, rejected candidates, policy comparisons. No sensitive card text.

### Planned action is advisory
A day plan cannot know its exact future successes/failures. It contains **intended actions and contingent/fallback policies**, not a guarantee that every listed card will be reached. On an unexpected failed card, relearning consumes space; lower-priority planned cards may be deferred. Expose this clearly.

A daily plan may list the same card more than once when a simulated learning or relearning
episode requires a follow-up attempt; actions within a day are ordered chronologically and
each listed attempt consumes one unit of the budget.

## Policy comparison result (ADR-0029)

`compare_policies` returns `PolicyComparison` (`POLICY_SCHEMA_VERSION = "0.2.0"`):

- `schema_version`, `run_id`, `scenario_id`, `snapshot_fingerprint`, shared-conditions
  fingerprint, seed policy (search seed and evaluation seed separately), evaluation rollout
  count, pairing method. `run_id` includes the grade-model id/version as well as the memory
  model, so a fallback-model and a fitted-model comparison are distinct records.
- `policies`: ordered canonical list; `policy_results`: ordered tuple (serialized as a list).
- `comparisons`: all five names, each a value or `null` when one operand was not requested.
- `fuzz_preview` and `fuzz_seed`: identify the seedable fuzz sensitivity path. The primary
  comparison always has `fuzz_preview=false` and `fuzz_seed=null`; a preview is never presented
  as the primary result.

Each `PolicyResult` contains:

- `policy`, `status`, `warnings`;
- `expected_exam_recall` (weighted and unweighted), with uncertainty (`mc_standard_error`,
  confidence interval, sample count) for stochastic policies;
- `attempts_used` and `attempts_allowed`; `time_used` and `time_allowed` when a time model
  exists; `work_units_used` and `work_units_allowed` when a compute budget is set; actual
  workload is never assumed to equal capacity;
- optional `daily_schedule` / plan for B, C, and D;
- `rollout_recalls` when a stochastic evaluator supplies per-rollout values (used for paired
  comparison uncertainty);
- provenance: engine/model/grade-model ids and versions, seed(s), parameter hashes.

Each comparison contains the signed difference, its denominator for any relative form, and
uncertainty for paired evaluations. `NO_REVIEWS` is deterministic and has no Monte Carlo error.
All policies share the same snapshot, presets, eligible set, exam instant, calendar, caps,
grade model, and terminal-recall rule; paired/common random numbers are used where events
align. A negative difference is a valid result.

## Revision simulator result (`revision_simulation/0.1.0`, ADR-0044)

Synthetic inputs, not application data:

- `RevisionRequest` — `ExamScenario`, `SyntheticRevisionCollection` (exactly three
  `RevisionTierSpec` values plus a `PresetConfig`), `RevisionOptions`, the `PolicyId`
  strategies to compare, an optional `RevisionSearchRequest`, an optional `recall_at`, and
  `card_sample_per_tier`.
- `RevisionSimulationResult` — flat provenance (`run_id`, `scenario_id`,
  `snapshot_fingerprint`, `source_fingerprint`, `engine_id="revision_planner"`,
  `engine_version`, memory- and grade-model identifiers, `seed`), the evaluated strategies,
  the optional `RevisionPlan`, the optional `RevisionSearchOutcome`, the starting-recall and
  no-study projections, the optional card comparison, and standing warnings.
- Forecast DTOs — `RevisionForecast` per absence pattern, `RevisionTierForecast` per tier with
  `existing`/`new` `RevisionCohortForecast` values, optional `new_requirement` and
  `coverage_requirement`, and `RevisionAlternative` wrapping a `RevisionPolicy`.
- Search DTOs — `RevisionSearchPoint` (with `passed`, `expected_attempts_per_day`,
  `expected_new_starts`), `RevisionReverseSearch`, `RevisionCatchUpWorkload`,
  `RevisionSearchOutcome`.
- Card DTOs — `RevisionCardComparisonResult`, `RevisionCardSnapshot`,
  `RevisionCardStrategyTrace`, `RevisionCardTimeline`, `RevisionTimelineAttempt`.

Schemas: [`../contracts/schemas/revision_simulation_request.schema.json`](../contracts/schemas/revision_simulation_request.schema.json)
and [`../contracts/schemas/revision_simulation_result.schema.json`](../contracts/schemas/revision_simulation_result.schema.json),
with examples beside them. Floors, importance weights, and deck factors live on the tier specs;
`RevisionOptions` carries only mode, absence model, rollouts, seed, new-card controls,
relearning reassessment, and timing search.

## Validations and typed errors
- `InvalidScenario`: exam in past relative to start; conflicting date restrictions; negative/NaN capacity; empty allowed calendar when target positive; bad timezone.
- `InvalidMemorySnapshot`: duplicate IDs, missing preset, inconsistent steps/S/D state, non-monotonic timestamps, invalid weights.
- `InsufficientBehaviorData`: sample too small for requested personalized model; allow documented fallback or fail by flag.
- `UnsupportedCapability`: requested new-card optimization without pool or first-learning distribution; time cap without usable cost model and fallback disabled; optimizer does not implement objective.
- `StaleSnapshot`: fingerprint changed during run or before applying daily plan.
- `InfeasibleTarget`: minimum-workload target impossible within bounds, with attainable frontier estimate.
- `OptimizationBudgetExceeded`: solution may be partial with documented quality and seed.

## Temporal and scope precision
- Distinguish `exam_at` from local `exam_study_day`; RSD uses study-day convention where that is the authoritative engine input. Report approximation if arbitrary same-day exam time cannot be modeled more finely.
- Freeze card eligibility at snapshot start for batch simulation, but support rolling updates after real creation/deletion/re-tagging.
- Handling a NEW card: do not call the review-state FSRS retrieval formula on null S/D. Use the appropriate FSRS initialization transition after modeled first exposure.
- Optimize over eligible set only. Suspended/deleted cards are excluded by default. Buried cards are not silently reviewed; user-selected burial override must be explicit.
- Normalize priorities/weights: default every eligible card = 1; zero weight means outside objective even if selectable, so no policy may spend an attempt on it (it may still appear in coverage); weighted gains are not equivalent to raw card counts.

## API facade (illustrative)
```python
optimize_schedule(snapshot, scenario, *, optimizer='monte_carlo', options=None) -> ScheduleResult
compare_policies(snapshot, scenario, policies=ALL_FOUR, *, options=None) -> PolicyComparison
compare_policies_fuzz_preview(snapshot, scenario, policies=ALL_FOUR, *, fuzz_seed, options=None) -> PolicyComparison
compare_scenarios(snapshot, scenarios, *, optimizer='monte_carlo', options=None) -> ScenarioComparison
find_minimum_workload(snapshot, target, workload_bounds, *, optimizer='monte_carlo', options=None) -> WorkloadFrontier
optimize_new_card_allocation(snapshot, candidate_pool, scenario, *, optimizer='monte_carlo', options=None) -> AllocationResult
rolling_replan(snapshot, scenario, progress, *, policies=ALL_POLICIES, options=None) -> PolicyComparison
```

`compare_policies_fuzz_preview` is the ADR-0012 sensitivity path: it samples a seedable fuzz
draw per simulated attempt, is reproducible for the same `fuzz_seed`, and returns a
`PolicyComparison` with `fuzz_preview=true` and `fuzz_seed`; the primary `compare_policies`
remains unfuzzed. It requires an engine that accepts `fuzz_draw` (`fsrs-full` 0.4.1+) and
otherwise fails with `UnsupportedCapability`.

`BATCH_COMPUTE_PROFILE` and `INTERACTIVE_COMPUTE_PROFILE` publish starting rollout/work/deadline
settings and build `PolicyComparisonOptions` or `OptimizerOptions`. They are starting points,
not service-level objectives.

## Compatibility requirements
- JSON-schema and protocol tests for v1; adapters tested against app exports.
- The package ships `py.typed`; downstream mypy may import the public types without
  `ignore_missing_imports`.
- The `ScheduleOptimizer` interface cannot expose app database paths, card object ORM types, or HTTP request details.
- Additive output extensions only in minor versions; changed objective/attempt semantics is a breaking major version.
- The greedy engine emits `estimate_kind="expected_gain_proxy"` and `engine_id="greedy_v2"`;
  the schema keeps `deterministic_good_proxy` for historical payloads. The optional
  `last_rating` card field is additive; `SCHEMA_VERSION` stays `0.1.0` (ADR-0041).
- Policy identifiers and their semantics are contract, not implementation detail. New policy
  names require an ADR; aliases must not change meaning. `E_D − E_B` remains the primary
  comparison.
- Explicit result status instead of silently empty plans.

See [`../contracts/examples/scenario.json`](../contracts/examples/scenario.json) and [`../contracts/examples/result.json`](../contracts/examples/result.json) for illustrative payloads, and [`../contracts/README.md`](../contracts/README.md) for contract-asset rules.
