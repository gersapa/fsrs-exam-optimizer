# Changelog

All notable changes to `fsrs-exam-optimizer` are recorded here. The package is pre-1.0; the
public contracts are versioned separately (`SCHEMA_VERSION` 0.1.0, `POLICY_SCHEMA_VERSION`
0.2.0, orchestration/calibration 0.1.0).

## FSRS Cards review build

- Synthetic start-date and start/workload searches extend their common starting
  snapshot when a candidate precedes the nominal revision window.
- Pre-start regular FSRS replay honors a per-date cap map when the caller has not
  supplied a separate pre-start cap. The wire schema stays at 0.1.0.

## [0.3.0] — 2026-11-29

Revision Simulator engine.

### Engines
- New `revision/` subpackage: an adaptive-greedy revision planner that ranks cards by
  expected exam-day recall per attempt, protects Tier A/B/C floors over a multi-day attempt
  budget, searches protection timing and reserve with SOO or a full scan, and models missed
  study days with paired-seed rollouts.
- Backward searches: lowest daily workload, latest revision start, catch-up workload, maximum
  new-card intake, and the start/workload frontier.
- Per-card comparison traces with exact rating timelines, and opt-in Vital/High-Yield
  relearning reassessment (off by default).
- Optional process-parallel scoring; serial by default. The pool dispatches only score-cache
  misses: 6,000 cards / 5 days went 54.7 s -> 33.0 s on 4 workers, 20,000 / 4 days 175.6 s ->
  89.9 s, with identical payloads at 1, 4, and 8 workers.

### Contracts
- `RevisionRequest`, `RevisionTierSpec`, `SyntheticRevisionCollection`, `RevisionOptions`,
  `RevisionSearchRequest`, and the plan/forecast/search/card result DTOs, at
  `revision_simulation/0.1.0` with two JSON Schemas and examples.
- `build_synthetic_snapshot` and `default_fsrs6_preset` make a plan possible without
  application data.

### API
- `run_revision_simulation(request, *, workers, ...)` and `plan_revision(request, ...)` are now
  public. `workers` is required: the application owns its process budget, and results are
  identical for any count. The library supplies no option values — every `RevisionOptions`
  field, tier field, deck weight, strategy list, projection instant and card sample size is
  required; `None` is only an explicit sentinel.

### Evidence
- The reference 24-card fixture reproduces the prototype exactly: `expected_recalls ==
  6.0435` for seven Tier A cards at a 5.95 target.

## [0.2.0] — 2026-11-24

Greedy becomes an expected-value engine.

### Engines and policies
- The greedy engine (`greedy_v2`) now integrates the supplied grade model over
  Again/Hard/Good/Easy for the first attempt and follows the deterministic Good continuation,
  so failure follow-ups contribute attempts and terminal recall. Candidates rank by expected
  gain per **expected** attempt; the integer day plan and daily/total caps reserve the
  Good-path attempts.
- `optimize_schedule(..., optimizer="greedy", grade_model=...)` now consumes the model instead
  of silently ignoring it. Predictions are expectations (`estimate_kind="expected_gain_proxy"`),
  and warnings, diagnostics, quality, and the run ID report expected attempts and the actual
  grade-model identity.
- `GreedyGainPolicy` gains an `expected_gain` rank mode; Monte Carlo searches it alongside
  `gain`, `lowest_recall`, and `lowest_stability`. Monte Carlo quality no longer hard-codes
  `fallback_profile`, and its run ID includes the grade model.
- `CardMemoryState.last_rating` is an optional additive snapshot field used as the
  plan-time previous rating for LEARNING/RELEARNING cards; it is omitted when absent so
  existing snapshot fingerprints are unchanged.

### Contracts
- `deterministic_good_proxy` remains accepted in the `estimate_kind` schema enum for
  historical payloads; new greedy results emit `expected_gain_proxy`.
- `memory_snapshot.schema.json` gains the optional `last_rating` property. `SCHEMA_VERSION`
  remains `0.1.0` because the change is additive.

### Known limitations
- The expectation grades the first attempt and assumes a Good continuation afterwards; later
  failures are left to the simulator. This is disclosed in results.
- Historical `greedy_v1` run IDs and plans are not reproducible from this version; that engine
  identity is replaced in place.

## [0.1.0] — 2026-11-23

First complete offline release candidate.

### Contracts and engines
- Neutral, versioned DTOs and typed errors; no app, ORM, or `exam_revision` dependency.
- Authoritative FSRS-6 adapter over `fsrs-full` 0.4.1 (`5e3910e`); parity covers every state
  and rating, calendar/DST, both retrievability paths, and seeded fuzz draws.
- Greedy and bounded Monte Carlo optimization engines behind `ScheduleOptimizer`.

### Policies and orchestration
- Four-policy evaluation: `NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`,
  `FULLY_OPTIMIZED`; all five comparisons, primary `E_D − E_B`.
- Scenario comparison, inverse-workload frontier, and rolling replanning with a versioned
  `ProgressLedger`.
- New-card allocation and time-budget admission remain typed unsupported by decision
  (ADR-0016/ADR-0015).

### Evidence and correctness
- GATE-1B four-policy 25k benchmark; clean release run passed staggered 454.5 s and legacy
  190.5 s, with 55.5 MiB (one-rollout proxy) and 61.7 MiB (five-rollout) Python memory.
- Deterministic work-unit budget and optional wall-clock guard with partial-result labels
  (ADR-0018); published batch/interactive starting profiles.
- Fuzz sensitivity preview with a seedable draw, separate from the primary comparison
  (ADR-0012).
- Canonical review-log ordering and reset-episode exclusion in calibration (F-10/F-01
  guardrail).
- JSON Schemas for all twelve JSON-emitting DTOs; full `ExamScenario` JSON round-trip.

### Known limitations
- Synthetic and uncalibrated only; no real fitted grade model.
- No app adapter in this repository. CI is a fast gate; performance and GATE-1B remain manual
  release checks.
- Fuzz preview requires `fsrs-full>=0.4.1,<0.5`.
- GATE-1B timing is environment-sensitive; the clean release run passed, but re-measure on
  release hardware.
- No license file is declared yet.
