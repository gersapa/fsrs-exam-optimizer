# 10 — Implementation sequence and deliverables

**Project phase:** documentation approved → offline proof of concept → scientific validation → optional live integration. Do not begin by changing FSRS Cards review logic or adding UI.

## Phase 0 — Confirm boundaries and audit source
- Verify checked-out branch/package layout and FSRS engine interfaces against source-agent audit.
- Decide standalone package distribution/name, memory port adapter location, policy definitions, workload units, date conventions and initial solver contract. Log ADRs.
- Inspect *populated* local profile read-only: counts, model support, step configuration, optional durations, reset/history issues.
- Deliver: evidence log, contracts v0 draft, no-write fixture, risk register.
- **Exit:** all DTOs map to existing app data or carry an explicit modeling fallback/unsupported status.

## Phase 1 — Independent library skeleton and adapters
- Create pip-installable package with neutral DTOs, `ScheduleOptimizer`, `MemoryModel`, `GradeModel`, `CostModel`, schema validation and typed errors.
- App-side batch snapshot/history extractor; hash/source watermark; no ORM leaked into library.
- Wrap existing FSRS-6 `review`, `preview`, `retrievability_at` with app calendar, effective retention, no-fuzz deterministic convention (ADR-0012; the labeled fuzz preview is a separate path).
- Deliver: parity tests, contract tests, read-only extraction smoke test.
- **Exit:** no DB writes and FSRS parity for all four ratings and relevant states.

## Phase 2 — Baselines and minimum vertical slice
- Implement `NO_REVIEWS` expected recall evaluator (legacy alias `NO_EXTRA_REVIEWS`).
- Implement due-order/lowest-RSD heuristic scheduler with exact hard budget accounting and proper preview.
- Implement per-day plan DTO and summaries; test tiny known examples.
- Deliver: first offline schedule for sample synthetic card population, not a claimed optimized solution.
- **Exit:** feasible schedule, correct no-review projection, day/time restrictions proven.

## Phase 2b — Four-policy framework (ADR-0029)
- Add `PolicyId`, `PolicyComparison`, the five comparison calculations, and `compare_policies`.
- Implement `REGULAR_FSRS` selection adapter over the event simulator; verify its selection
  rules against the app or document every deviation. Count all attempts; legacy per-preset
  limits are not the global budget.
- Implement `FSRS_PLUS_OPTIMIZED` as mandatory regular reviews first, optimizer extras only
  from residual capacity; reserving capacity is a separate named variant.
- Wire the expected-value greedy engine as an initial `FULLY_OPTIMIZED` policy; Monte Carlo policy search remains the bounded alternative (ADR-0041).
- Run `GATE-1B`: the 25k/10-day four-policy benchmark with paired seeds, uncertainty, and
  capacity allowed versus used.
- **Exit:** all four policies start from one snapshot under identical conditions; all five
  comparisons computed, including negative results.

## Phase 3 — Behavior and relearning models
- Extract observations and reconstruct relearning episodes.
- Start REVIEW grade fallback with `Again≈1−R`, smoothed successful H/G/E split; state-specific NEW/LEARNING/RELEARNING distributions.
- Add optional duration model; fit/calibrate from real logged durations when available.
- Store model versions and diagnostics separately from raw observations; time-based holdout.
- Deliver: model report, calibration curves, training coverage and warnings.
- **Exit:** valid normalized distributions and repeat-attempt behavior on actual held-out history.

## Phase 4 — Stochastic event simulator
- Simulate entire horizon including minute learning steps, blackouts, sampled grades/durations, attempt/time budgets and due normalization.
- Check terminal RSD by cloned state and compare with the exact `NO_REVIEWS` projection.
- Use seeded RNG and bounded memory; build synthetic edge-case regression corpus.
- Deliver: deterministic simulation harness and reproducibility/properties tests.
- **Exit:** all event invariants pass; no persistence, no over-budget paths.

## Phase 5 — Replaceable scheduling optimizer
- Implement expected-value greedy gain-per-expected-attempt as an initial `FULLY_OPTIMIZED` policy using the same public interface (ADR-0041).
- Implement Monte Carlo policy search (candidate shortlist + rollouts/lookahead/search, held-out policy evaluation) for `FULLY_OPTIMIZED`.
- Compare B, C, and D (plus heuristics) under paired/common models and separate search/eval seeds; report all five differences, primary `E_D − E_B`.
- Deliver: policy comparison table with statistical intervals and compute profiling.
- **Exit:** behavior under compute budget is measurable; truthful `best_found`, not asserted global optimum; D is allowed to lose.

## Phase 6 — Library orchestration
- `compare_policies` and `compare_scenarios` (each scenario retains explicit policy results).
- Workload frontier per policy, including `REGULAR_FSRS` versus `FULLY_OPTIMIZED` and the
  workload saved at matched expected recall.
- `find_minimum_workload` for declared recall targets versus a named policy/delta.
- `optimize_new_card_allocation` only if candidate pool and first-learning time/cost model exist; keep denominators comparable across policies.
- `rolling_replan` from real progress ledger and new snapshot; choose daily vs after-each-review strategies.
- **Status 2026-11-23:** implemented through SLICE-18. Scenario comparison and the evaluated
  frontier are policy-aware; allocation is typed unsupported; rolling replanning is future-only,
  stale-safe, and returns a `PolicyComparison` (ADR-0030). The twelve JSON-emitting DTOs have
  schemas, `ExamScenario` round-trips, compute budgets and profiles exist, and the fuzz preview
  is implemented. CI runs the fast gate.
- Deliver: full API docs, examples, stable schema v1 candidate and comparison harness.
- **Exit:** engine swap requires no orchestration changes; scenario queries work and errors are explicit.

## Phase 7 — Optional app integration
- Choose review submission mode, interaction with daily claims and one-active-session/plan staleness by ADR.
- Add opt-in planner UI and app-managed job for expensive runs; source fingerprint, progress/cancel, cache/expiry.
- Real reviews use existing submission service. Auto or manual replan triggers after actual changes.
- Deliver: e2e test through preview → next card → real submitted review → refreshed plan; user documentation.
- **Exit:** normal review modes unaffected, no stale plan can execute, global real budget enforced.

## Phase 8 — Prospective evaluation
- Conduct independent near-exam recall checks / randomized comparison where feasible.
- Calibrate RSD/outcome models; report sensitivity to off-policy extrapolation and user workload behavior.
- Deliver: evidence-based gain claims, not solely simulated ones.

## Suggested coding agent task decomposition
1. Define/approve interface and schemas before code.
2. Implement snapshot FSRS adapter with parity and no-write tests.
3. Implement explicit policy framework and `NO_REVIEWS`/`REGULAR_FSRS` evaluators.
4. Fit behavior profiles from read-only logs (or label the fallback).
5. Build strict event simulator.
6. Implement `FSRS_PLUS_OPTIMIZED` composition and the expected-value greedy `FULLY_OPTIMIZED` engine.
7. Build MC policy search and held-out four-policy evaluator.
8. Add orchestration and rolling replanning.
9. Integrate app only after explicit design decisions.

## Decision/acceptance tracking
Each change includes: intent, references to these docs, files changed, test commands/results, known caveats, output comparisons, and ADR updates. Don't claim the optimizer exists or is superior until tests/evaluations demonstrate it. A single benchmark on defaults does not prove real-world recall gain.
