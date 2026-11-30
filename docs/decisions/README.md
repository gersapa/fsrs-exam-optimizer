# Architecture Decision Records

**Status:** Active register. **Date:** 2026-11-23.

Accepted decisions are historical. A correction is a new ADR, not an edit to an accepted one.
Open decisions are proposals; coding agents must not silently treat them as approved
behavior. This register supersedes `_source-12_ADRS_AND_OPEN_DECISIONS.md`, which is kept
only as provenance.

## Adopted design direction

| ID | Decision | Status | Rationale |
|---|---|---|---|
| [ADR-0001](0001-independent-installable-library.md) | Independent installable library with public versioned contracts | Accepted | The application can use other optimizers unchanged |
| [ADR-0002](0002-replaceable-schedule-optimizer.md) | Replaceable `ScheduleOptimizer`; Monte Carlo v1 | Accepted | MC is an initial strategy, not the whole library |
| [ADR-0003](0003-authoritative-fsrs-adapter.md) | Existing FSRS-6 is authoritative through an adapter | Accepted | Preserve parity; avoid a competing memory algorithm |
| [ADR-0004](0004-objective-expected-recalled-cards.md) | Optimize expected exam-day recalled card count by default | Accepted | Explicit, measurable objective |
| [ADR-0005](0005-read-only-simulation.md) | Read-only simulation; only the app writes real reviews | Accepted | Prevent artificial history and corrupted S/D |
| [ADR-0006](0006-all-attempt-budget.md) | Global cap counts every rating attempt, including learning/relearning | Accepted | The real 500/day resource constraint |
| [ADR-0007](0007-scenario-variables.md) | Days, blackouts, attempts, hours, target, and new-card allowance are scenario variables | Accepted | One engine serves many planning questions |
| [ADR-0008](0008-rolling-replanning.md) | Rolling replanning uses actual completed reviews; no retroactive changes | Accepted | Adapt to outcomes; respect immutable history |
| [ADR-0009](0009-baseline-comparisons.md) | Compare lowest-RSD, greedy gain/cost, and standard policy | Accepted | Verify the value of MC beyond simple heuristics |
| [ADR-0010](0010-no-migration-v0.md) | No database migration for the first offline v0 | Accepted | Existing logging is reportedly sufficient |
| [ADR-0012](0012-scheduling-fuzz.md) | Deterministic fuzz off for comparisons; a labeled sensitivity preview is a future slice | Accepted (2026-11-23) | Reproducible, comparable policy results |
| [ADR-0013](0013-live-submission-mode.md) | Advisory mode with an app-owned ledger first; a direct optimizer session is required later | Accepted (2026-11-23) | Lowest-risk path; explicit session is the later target |
| [ADR-0014](0014-replan-cadence.md) | Cheap next-card shortcut plus periodic full replans | Accepted (2026-11-23) | Freshness without blocking the next card |
| [ADR-0015](0015-time-budget-admission.md) | Time caps unsupported in v0; the admission feature is deferred for review | Accepted (2026-11-23) | No verified duration model; truthful refusal |
| [ADR-0016](0016-new-card-model.md) | No new-card introduction in v0; allocation stays typed unsupported | Accepted (2026-11-23) | No pool, first-learning model, or agreed denominator |
| [ADR-0017](0017-weighted-objective.md) | Equal weights (`w = 1`) in v0; explicit auditable weights are future work | Accepted (2026-11-23) | No trusted weight source yet |
| [ADR-0018](0018-compute-budget.md) | Deterministic work-unit budget plus an optional app-configured time guard | Accepted (2026-11-23) | Reproducible caps; honest partial results |
| [ADR-0019](0019-model-pooling-calibration.md) | Generic uncalibrated fallback now; per-user fitting deferred | Accepted (2026-11-23); per-user clause superseded by ADR-0037 | No reset-safe populated history at the time; no personal claim |
| [ADR-0020](0020-validation-strategy.md) | Staged evidence: offline, shadow, then optional randomized comparison | Accepted (2026-11-23) | Never overclaim from simulation |
| [ADR-0022](0022-exam-time-resolution.md) | Study-day resolution at the exam instant, disclosed in warnings | Accepted (2026-11-23) | Matches the authoritative engine; exact-time work deferred |
| [ADR-0036](0036-external-anki-corpus.md) | Same-user Anki history may calibrate the behavior model as a labelled external corpus | Accepted (2026-11-23) | External results stay labelled and exclude FSRS fitting; active app data is also populated (APP-DATA-01) |
| [ADR-0037](0037-real-profile-calibration.md) | Real per-user `fsrs_cards` behavior calibration, labelled `personalized_calibration`; no cross-user pooling | Accepted (2026-11-23) | Active profile is populated and reset-safe; single-user and sample-size limited |
| [ADR-0038](0038-app-optimizer-pin-c4eb449.md) | App optimizer checkout ref moved to `c4eb449`; the source pin `7673faf` is unchanged | Accepted (2026-11-23) | SLICE-07B, ANKI-03, and run-ID provenance are available to app CI |
| [ADR-0039](0039-personalization-opt-in.md) | Generic preset is the default; real per-user model requires explicit opt-in and a sufficiency disclosure | Accepted (2026-11-23) | New collections must not be silently personalized |
| [ADR-0040](0040-app-consumption-pin-c6ada86.md) | App consumes the opt-in and persists model provenance; optimizer ref `c6ada86` | Accepted (2026-11-24) | App master `9162b87`; default remains the generic preset |
| [ADR-0042](0042-gate1b-runtime-envelope.md) | GATE-1B wall-clock guards raised to 900 s / 360 s after expected-value greedy | Accepted (2026-11-24) | Guards remain regression ceilings, not targets |
| [ADR-0041](0041-expected-value-greedy.md) | Greedy ranks by expected gain per expected attempt over the grade model; `last_rating`; MC `expected_gain` mode | Accepted (2026-11-24) | Engine `greedy_v2`; `SCHEMA_VERSION` stays 0.1.0; first-attempt grading only |
| [ADR-0044](0044-revision-planning-engine.md) | Revision planner is a policy planner with one composite entry, not a `ScheduleOptimizer` | Accepted (2026-11-29) | New `revision/` subpackage; `revision_simulation/0.1.0` |
| [ADR-0045](0045-synthetic-revision-inputs.md) | Synthetic tier collections are a supported in-library input, never an app snapshot substitute | Accepted (2026-11-29) | Deterministic sampling and default preset are contract |
| [ADR-0046](0046-revision-simulator-page-handoff.md) | Revision Simulator page supersedes the app Exam Planner; app workstream owns removal | Accepted (2026-11-29) | No app edits in this repository |

## Open decisions to resolve before freezing API v1

| ID | Decision | Status |
|---|---|---|
| [ADR-0011](0011-baseline-definitions.md) | Baseline definitions | Superseded by ADR-0029 |
| [ADR-0043](0043-license-choice.md) | License choice for distribution | **Open — owner decision** |

**ADR-0043 (license) is the only open decision as of 2026-11-24.** Deferred follow-ups — time-budget admission, new-card
allocation, explicit weights, and exact exam-time resolution — are tracked in the roadmap and
their accepted ADRs; they are not open decisions. Per-user calibration is now enabled under
ADR-0037. The fuzz sensitivity preview and the app-side explicit optimizer session are
implemented.

## Repository-boundary decisions

| ID | Decision | Status |
|---|---|---|
| [ADR-0021](0021-package-placement.md) | Package placement, name (`fsrs-exam-optimizer` / `fsrs_exam_optimizer`), and version | Accepted |
| [ADR-0023](0023-local-sibling-integration.md) | Integrate with local `fsrs_cards` and `fsrs-full`; supersede `exam_revision` | Accepted |
| [ADR-0024](0024-reuse-fsrs-primitives.md) | Reuse `fsrs_core` behavior and planning primitives | Accepted |
| [ADR-0025](0025-snapshot-read-model.md) | Snapshot extraction read model (`browser_cards` + `cards`/`presets`) | Accepted |
| [ADR-0026](0026-terminal-recall-rule.md) | Terminal recall for NEW, LEARNING, and REVIEW states | Accepted |
| [ADR-0027](0027-sibling-pins-0-4-0.md) | Sibling pins updated to `fsrs-full` 0.4.0 | Accepted |
| [ADR-0028](0028-dependency-topology.md) | Dependency topology and the shared `fsrs-full` diamond | Accepted |
| [ADR-0029](0029-four-policy-evaluation.md) | Four-policy evaluation framework (`NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, `FULLY_OPTIMIZED`); primary `E_D − E_B` | Accepted |
| [ADR-0030](0030-rolling-replan-policy-aware.md) | `rolling_replan` returns the policy-aware `PolicyComparison` for the remaining horizon | Accepted |
| [ADR-0031](0031-sibling-pins-0-4-1.md) | Sibling pin updated to `fsrs-full` 0.4.1 (`5e3910e`); dependency floor `>=0.4.1` | Accepted (2026-11-23) |
| [ADR-0032](0032-app-pin-146c671.md) | App pin corrected to `fsrs_cards` `146c671`; supersedes the ADR-0027/0031 app-pin clause | Accepted (2026-11-23) |
| [ADR-0033](0033-app-pin-c3781ed.md) | App pin corrected to `fsrs_cards` `c3781ed` after F-01 landed; supersedes ADR-0032's pin value | Accepted (2026-11-23) |
| [ADR-0034](0034-app-time-cap-boundary.md) | App planner hides review-time caps in v0; compute deadline is separate | Accepted (2026-11-23) |
| [ADR-0035](0035-app-pin-7673faf.md) | App pin corrected to `fsrs_cards` `7673faf` after optimizer completion | Accepted (2026-11-23) |

> **Current pins:** ADR-0031 supersedes the `fsrs-full` pin values in ADR-0027 and the
> dependency floor in ADR-0021/ADR-0028. ADR-0035 supersedes the app source pin in ADR-0027,
> ADR-0031's app-pin clause, ADR-0032, and ADR-0033; ADR-0038/0040 move the app's optimizer
> checkout ref. Use `fsrs_cards@8975378` (source pin `7673faf`),
> `fsrs-exam-optimizer@8ac6ed0`, and `fsrs-full@5e3910e` (0.4.1). Those records remain
> historical.

## Maintenance rule

For any material decision, add an ADR record with status, context, alternatives, chosen
behavior, consequences, files/tests impacted, and revision date. Update contracts and
acceptance tests together. Do not retroactively claim a speculative choice was present in
application code.
