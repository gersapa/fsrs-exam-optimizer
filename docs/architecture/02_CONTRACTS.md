# 02 — Versioned input/output contracts (proposed)

> Contract examples are **design proposals**, not implemented classes. An engineer should reconcile the exact types and the app's existing FSRS conventions before freezing API v1.
>
> **SLICE-01 status (2026-11-22):** `MemorySnapshot`, `CardMemoryState`, `PresetConfig`,
> `ExamScenario`, `ScheduleResult`, `BaselineForecast`, the typed errors, and
> `optimize_schedule`/`no_extra_reviews` are implemented in `src/fsrs_exam_optimizer/contracts/`.
> `MemorySnapshot` also has canonical `to_dict()`/`from_dict()` round-trip serialization at
> schema `0.1.0` (SLICE-03). `BaselineForecast` carries its own schema, deterministic run ID,
> explicit `baseline`/`denominator` labels, and full engine/model/parameter/snapshot provenance
> (SLICE-04). The remaining capabilities (`compare_scenarios`,
> `find_minimum_workload`, `optimize_new_card_allocation`, `rolling_replan`) are not
> implemented. Field names in code are additive-safe versions of this proposal; JSON Schema
> files do not exist yet.
>
> **Verified against both siblings on 2026-11-22 (SLICE-00).** The DTOs map to the current
> schema with four corrections: (1) `deck_id`/`tags` come from the `browser_cards` projection,
> not `cards`; (2) fuzz is a boolean (`presets.enable_fuzzing`), not a policy enum; (3) user
> card priority (`card_priorities.priority`, 1–5) is not an objective weight; (4) `source_kind`
> exists only on session items, so it is optional and unknown for stream reviews. NEW cards
> carry `step=0`, not `null`. See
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
`card_id` (stable opaque ID), `deck_id`, tags/scope metadata, `preset_id`, `state` enum `{NEW, LEARNING, REVIEW, RELEARNING}`, `step`, `stability`, `difficulty`, `due_at`, `last_review_at`, `created_at`, `reps`, `lapses`, override/retention source, suspended/buried/deleted flags (or pre-filtered), optional priority `weight`. Define null S/D for NEW; store timestamps as offset-aware UTC strings; do not invent RSD for new cards. `deck_id` and `tags` come from the application's `browser_cards` projection; `step` is `0` for NEW. A separate `user_priority` field may carry the app's 1–5 priority, but it is scope metadata — never the objective weight.

### `PresetConfig`
`preset_id`, `version`, `parameters: float[21]`, `parameter_hash`, `learning_steps_seconds`, `relearning_steps_seconds`, `desired_retention`, `max_interval_days`, `enable_fuzzing: bool`, `new_per_day`, `reviews_per_day`, possible card/deck/group retention overrides. Validate each card's `preset_id` resolves. Historical logs can include hash even where full old weights unavailable. `parameter_hash` is computed from the weights (sha256 prefix), not stored on the preset row.

### `ReviewObservation` (for model training only)
`card_id`, chronological `review_time`, `study_day`, `rating`, `state_before`, `step_before`, `state_after`, `step_after`, `stability_before/after`, `difficulty_before/after`, `elapsed_study_days`, `elapsed_engine_days`, `scheduled_interval_days/seconds`, optional `duration_ms`, `preset_version`, `parameters_hash`, `effective_desired_retention`, timezone/day-start metadata, optional source/session context. Model training must tolerate partial/old records. `source_kind` is available only when the log is linked to a `review_session_items` row; stream reviews have none, so treat it as unknown rather than imputing it.

### `ExamScenario`
- `scenario_id`, `exam_at` (timezone-aware instant), `plan_start_at`, `time_zone`, `day_start_hour`.
- `allowed_study_dates` or bounded rule plus explicit `blackout_dates`; canonicalize to a single exact allowed set; no implicit reviews on excluded days.
- `daily_attempt_cap`: one number or date→number map, `daily_time_cap_seconds` optional, `total_attempt_cap` optional, `total_time_cap_seconds` optional. All active caps enforced simultaneously.
- `scope`: included/excluded decks/tags/card IDs, eligible states, suspended/buried behavior.
- `new_card_policy`: `{mode: none|capped|optimizer_decides, maximum_per_day, candidate_pool_ref}`.
- `objective`: `maximize_expected_recall` initially; `minimize_workload_for_target` handled by orchestrator; optional weights and risk tolerance.
- `baseline`: explicit `no_extra_reviews` or `continue_standard_policy` or `supplied_reference_policy`.
- `replanning`: `{mode: static|rolling, trigger: review|day|manual, replan_budget}`.
- `solver_options` via engine-specific namespace; `seed`, simulation count, compute budget and optional deadline.

### `ProgressLedger` (rolling replanning)
- `completed_action_ids` or actual submitted review IDs, `attempts_used_by_study_day`, `seconds_used_by_study_day`, `committed_new_cards_by_day`, `last_real_review_time`, `current_snapshot_fingerprint`, `existing_plan_id`.
- Must be sourced from actual review logs or a strongly consistent app ledger; no simulated action increments the real ledger.
- Idempotent reconciliation: same log ID cannot charge twice; no negative remaining capacities; historical/day locks cannot be modified by optimizing.

## Schedule result
`ScheduleResult` includes:
- `schema_version`, `run_id`, `scenario_id`, `snapshot_fingerprint`, `engine_id`, `engine_version`, `memory_model_id/version`, `behavior_model_id`, seed, solver/simulation settings, timestamps.
- `status`: `feasible|infeasible|partial|unsupported|stale|insufficient_data` and structured reasons/warnings.
- `daily_plan: [DailyPlan]`, ordered by local allowed study date. Each `DailyPlan` has `study_date`, ordered `PlannedAction` card IDs, `action_type` (review/new), `priority`, suggested window (optional), `expected_attempts`, `predicted_attempt_quantiles`, `expected_seconds`, `remaining_budget`, and alternatives/fallback queue.
- `predictions`: no-extra-review baseline, optional standard-schedule baseline, optimized expected recalled cards at exam, `delta_expected_cards` (absolute and percent), mean per-card RSD, predictive distribution and epistemic sensitivity separately, `cards_not_selected`, daily expected marginal gain, expected recall by selected deck/tag if requested.
- `quality`: simulation count, standard error of mean paired improvement, evaluation confidence intervals, held-out calibration warnings, percentage of history out-of-distribution, runtime and termination reason.
- `diagnostics`: optional engine-specific scores, marginal-gain ranks, rejected candidates, policy comparisons. No sensitive card text.

### Planned action is advisory
A day plan cannot know its exact future successes/failures. It contains **intended actions and contingent/fallback policies**, not a guarantee that every listed card will be reached. On an unexpected failed card, relearning consumes space; lower-priority planned cards may be deferred. Expose this clearly.

A daily plan may list the same card more than once when a simulated learning or relearning
episode requires a follow-up attempt; actions within a day are ordered chronologically and
each listed attempt consumes one unit of the budget.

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
- Normalize priorities/weights: default every eligible card = 1; zero weight means outside objective even if selectable; weighted gains are not equivalent to raw card counts.

## API facade (illustrative)
```python
optimize_schedule(snapshot, scenario, *, optimizer='monte_carlo', options=None) -> ScheduleResult
compare_scenarios(snapshot, scenarios, *, optimizer='monte_carlo', options=None) -> ScenarioComparison
find_minimum_workload(snapshot, target, workload_bounds, *, optimizer='monte_carlo', options=None) -> WorkloadFrontier
optimize_new_card_allocation(snapshot, candidate_pool, scenario, *, optimizer='monte_carlo', options=None) -> AllocationResult
rolling_replan(snapshot, scenario, progress, *, optimizer='monte_carlo', options=None) -> ScheduleResult
```

## Compatibility requirements
- JSON-schema and protocol tests for v1; adapters tested against app exports.
- The `ScheduleOptimizer` interface cannot expose app database paths, card object ORM types, or HTTP request details.
- Additive output extensions only in minor versions; changed objective/attempt semantics is a breaking major version.
- Explicit result status instead of silently empty plans.

See [`../contracts/examples/scenario.json`](../contracts/examples/scenario.json) and [`../contracts/examples/result.json`](../contracts/examples/result.json) for illustrative payloads, and [`../contracts/README.md`](../contracts/README.md) for contract-asset rules.
