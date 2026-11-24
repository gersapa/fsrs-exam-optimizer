---
title: "Four-policy implementation plan — POLICY-01 through GATE-1B and downstream"
summary: "Detailed, ordered work packages derived from an independent repo audit after ADR-0029."
status: "Active"
date: "2026-11-22"
---

# Four-policy implementation plan

**Basis.** Independent planning audit at optimizer `master` `e0518f2` (clean tree), app checkout
`7673faf` (ADR-0035), `fsrs-full` `5e3910e` (0.4.1; re-pinned 2026-11-23, ADR-0031). This plan implements
[ADR-0029](../decisions/0029-four-policy-evaluation.md) / FE DE ERRATAS 001 without rewriting
working components. It is the execution detail behind
[`slice-roadmap.md`](slice-roadmap.md) and [`transition-plan.md`](transition-plan.md).

**Status.** Specifications and docs are reconciled; POLICY-01..04, GATE-1B, SLICE-08,
SLICE-07A, SLICE-09, SLICE-10, and APP-PIN-01/01A/01B/01C/01D are complete. Real calibration and
live/plan-aware queue mode remain.

## 1. Verified current state

| Implemented | Specified, missing |
|---|---|
| Neutral DTOs/errors, snapshot JSON round-trip | Real calibration (SLICE-07B, blocked) |
| `optimize_schedule` (greedy and Monte Carlo), `no_extra_reviews` | JSON Schemas |
| FSRS adapter with parity; fuzz forced off | Committed app adapter |
| Policy A evaluator (`no_extra_reviews`) | — |
| Event simulator, policy/grade ports, fallback grade model | — |
| POLICY-01..04 and five-delta comparison | — |
| GATE-1B paired four-policy 25k benchmark evidence | — |
| SLICE-08 bounded Monte Carlo Policy D | — |
| SLICE-07A synthetic calibration pipeline and artifact | — |
| SLICE-09 scenarios, evaluated frontier, typed allocation refusal | — |
| SLICE-10 progress-ledger rolling replan | — |

**Verified drift (2026-11-23; documentation issues resolved):**

- The application pin is **`7673faf`** (ADR-0035). `exam_revision` imports, dependency, and
  `modules/planning` are gone; the advisory adapter, plan store, manual rolling replan,
  staleness, advisory mode, explicit optimizer session, and reset-safe review sequences (F-01)
  are committed. The app depends on this library and `fsrs-full>=0.4.1,<0.5`.
- `CLAUDE.md` now records both `tests/property` and `tests/statistical` as present; the earlier
  "does not exist" text was removed.
- `docs/contracts/examples/scenario.json` and `policy_comparison.json` are now regenerated from
  current code and validated; the stale `policies` array and keyed comparison are gone.
- `10_IMPLEMENTATION_PLAN.md` lists behavior models before the simulator, while SLICE-06
  delivered the simulator first with a fallback. Historical order is retained; this plan
  supersedes it for execution.
- `README.md` now lists integration, property, performance, and statistical tests.

**Simulator gaps relevant to the next slices** (source-verified):

- `EventSimulator` rebuilds its candidate tuple by scanning every card on each policy call;
  a 25k × 500/day rollout would scan on the order of 10^8 cards. POLICY-02 adds an index.
- `PolicyContext` exposes only eligible IDs and capacities; Policy B needs due/state/step/
  priority/pending metadata.
- Extras are submitted at `day_start`; same-day due times are collapsed. This must remain a
  documented v0 study-day convention.
- `card_after` drops `user_priority`; `SimulationResult` lacks `attempts_allowed`, uncertainty,
  action traces, and policy provenance.
- There is no paired/common-random-number mechanism; one RNG stream per rollout.

## 2. Owner decisions required

**Decision status (2026-11-22):**

- **D1 = A accepted.** `REGULAR_FSRS` v0 uses the documented core subset. **D1-B is deferred**
  to future development (see §2.1), not rejected.
- **D3 = A accepted.** Paired by rollout index with a shared evaluation seed, plus unpaired SE.
  **D3-B is documented as the probable future strengthening** (see §2.1).
- **D7 = B/C accepted and corrected by ADR-0035.** The app pin is `7673faf`; `37ba588`,
  `7ac9307`, `146c671`, and `c3781ed` are historical. Any further re-pin is a new ADR and
  requires owner
  approval.
- **D5 = A accepted (2026-11-22).** Separate `POLICY_SCHEMA_VERSION = "0.2.0"`; snapshot and
  schedule remain `0.1.0`. Policy selection is a `compare_policies` argument, **not** an
  `ExamScenario` field. Comparison run IDs include the ordered policy list; legacy
  `optimize_schedule`/`no_extra_reviews` run IDs are unchanged. Implementation: POLICY-01.

| ID | Decision | Status / recommended default | Blocks |
|---|---|---|---|
| D1 | `REGULAR_FSRS` fidelity | **A accepted**: learning-first, due-first, randomization off, no new, no pre-due, global scenario caps; deviations documented. B deferred. | POLICY-02 |
| D2 | Matched-workload basis | Equal allowed capacity, report used; label any matched-used variant | GATE-1B |
| D3 | Paired randomness | **A accepted**: paired by rollout index with shared evaluation seed; also unpaired SE. B future. | POLICY-04/GATE-1B |
| D4 | Calibration path | SLICE-07A synthetic pipeline validation; SLICE-07B real per-user fit enabled (ADR-0037) | SLICE-07 |
| D5 | Schema/selection location | **A accepted**: separate `POLICY_SCHEMA_VERSION = "0.2.0"`; snapshot stays `0.1.0`; policies are a `compare_policies` argument; comparison run ID includes the policy list | POLICY-01 |
| D6 | Benchmark fixture | Staggered-due 25k primary, legacy all-due fixture for comparability | GATE-1B |
| D7 | App pin | **Corrected by ADR-0035**: pin `7673faf`; `37ba588`/`7ac9307`/`146c671`/`c3781ed` historical; no silent re-pin | APP-PIN-01E |
| D8 | C reserve variant | No reserve in default C; a named variant needs an ADR | POLICY-03 |
| D9 | GATE-1B rollouts | **5-rollout pilot used** because ~55 s/rollout at 25k; final release budget remains open under ADR-0018 | GATE-1B |

### 2.1 Deferred future options (documented, not v0)

**D1-B — fuller `REGULAR_FSRS` fidelity.** Reproduce more of the application's ordinary
scheduler: category and within-category order, randomization/exploration, per-preset new and
review limits, and ahead/filtered modes. This needs new neutral snapshot fields and app-adapter
work. It is the right follow-up if users need B to mirror the app's session modes exactly; it is
not needed for the documented v0 reference. Trigger: a product requirement for exact app-parity
comparisons, or a user-confirmed material difference between D1-A and the app.

**D3-B — keyed common random numbers.** Derive each draw from `(card_id, attempt ordinal, study
day, scenario seed)` so the same card/attempt can share a draw across policies. This reduces
paired-difference variance and is the likely statistical upgrade after GATE-1B. It changes the
simulator RNG plumbing and needs dedicated tests; it must still report unpaired SE and never
force identical outcomes for genuinely different review events. Trigger: GATE-1B intervals too
wide for the decision, or SLICE-08's statistical layer.

### 2.2 D5 — why this is a prerequisite, not a blocker

“Blocks POLICY-01” means POLICY-01 cannot be *finished* until the version/location choice is
fixed — it is the first slice that creates these DTOs. It does not mean a problem prevents
POLICY-01; once the choice is made, POLICY-01 proceeds normally.

Three separate questions are bundled in D5:

1. **Version number.** Keep the snapshot/schedule contract at `0.1.0` and give the new
   policy-result/comparison DTOs their own `POLICY_SCHEMA_VERSION = "0.2.0"`. D5-A and D5-D were
   alternatives, not a combined choice; **recommended: D5-A**, the simpler form of the same idea.
2. **Where policy selection lives.** The FE API passes `policies` to `compare_policies(...)`.
   **Recommended: keep it there** (and optionally an `optimize_schedule` option) rather than
   adding it to `ExamScenario`. A scenario is an exam/calendar/budget definition that can be
   reused for several policy sets; adding `policies` would change `scenario.to_dict()` and
   therefore every existing `run_id` (both greedy and baseline hash that payload), even for
   callers that never compare policies.
3. **Run IDs.** The comparison run ID must include the ordered policy list because results
   depend on it. Legacy `optimize_schedule`/`no_extra_reviews` run IDs should stay unchanged;
   they do not need a policy-set field. If the owner instead requires `ExamScenario.policies`,
   the alternatives are: accept and document run-ID churn under the new schema version; exclude
   the default policy set from the run-ID payload; or hash a separate canonical scenario
   projection.

If D5-A plus “policies as a `compare_policies` argument” is accepted, POLICY-01 adds the
`POLICY_SCHEMA_VERSION` constant and the new DTOs without touching `ExamScenario.to_dict()` or
existing run IDs. This is the recommended path.


## 3. Ordered work packages

### APP-PIN-01 — Re-verify the application pin (COMPLETE)

- **Status:** re-verified 2026-11-23 at `fsrs_cards@7ac9307`; pin later corrected to `146c671`
  by APP-PIN-01C (ADR-0032), to `c3781ed` by APP-PIN-01D (ADR-0033), and to `7673faf` by
  APP-PIN-01E (ADR-0035). Evidence in
  [`slices/2026-11-23-APP-PIN-01B-advisory-reverification.md`](slices/2026-11-23-APP-PIN-01B-advisory-reverification.md),
  [`slices/2026-11-23-APP-PIN-01C-pin-correction.md`](slices/2026-11-23-APP-PIN-01C-pin-correction.md),
  [`slices/2026-11-23-APP-PIN-01D-f01-pin-correction.md`](slices/2026-11-23-APP-PIN-01D-f01-pin-correction.md),
  and [`slices/2026-11-23-APP-PIN-01E-optimizer-completion.md`](slices/2026-11-23-APP-PIN-01E-optimizer-completion.md).
- **Objective:** Re-run the SLICE-00/00R style interface verification now that
  `exam_revision`/`modules/planning` are retired.
- **Deliverables:** updated verification record; `CLAUDE.md`, `00_INVARIANTS.md`, and
  `11_DEPENDENCY_MAP.md` record the current pin (`7673faf`).
- **Result:** interfaces hold; F-01 is resolved app-side; F-10 remains an enforced guardrail;
  the app tree is clean except one untracked workspace file; 24 targeted app tests pass.
- **Rollback:** docs-only.

### POLICY-01 — Policy identity, comparison DTOs, five deltas, facade shell (COMPLETE)

Implemented 2026-11-22; evidence in
[`slices/2026-11-22-POLICY-01-policy-contract.md`](slices/2026-11-22-POLICY-01-policy-contract.md).
It delivered `PolicyId`/aliases, `POLICY_SCHEMA_VERSION = "0.2.0"`, `PolicyResult`,
`PolicyComparison`, the five deltas with paired/unpaired uncertainty, and a fail-closed
`compare_policies` registering only Policy A. No `ExamScenario.policies` field was added.
B/C/D registration remains in POLICY-02..04.

### POLICY-02 — `REGULAR_FSRS` adapter, policy view, scale index (COMPLETE)

Implemented 2026-11-22; evidence in
[`slices/2026-11-22-POLICY-02-regular-fsrs.md`](slices/2026-11-22-POLICY-02-regular-fsrs.md).
It delivered `PolicyCandidate`/`PolicyView`, a per-day `CandidateIndex`, the
learning-first/due-first `RegularFsrsPolicy`, `SimulationResult.actions_by_day`, and
`SimulatedPolicyEvaluator`. The documented D1-A deviations (no per-preset limits, no
randomization, no pre-due/NEW, study-day due granularity) remain; D1-B is deferred.

### POLICY-03 — `FSRS_PLUS_OPTIMIZED` residual-capacity composition (COMPLETE)

Implemented 2026-11-22; evidence in
[`slices/2026-11-22-POLICY-03-fsrs-plus.md`](slices/2026-11-22-POLICY-03-fsrs-plus.md).
It delivered `GreedyGainPolicy` (one shortlist per day, positive deterministic Good gain only)
and `FsrsPlusOptimizedPolicy` (B first; extras only after the due queue empties; no reserve in
the default form). `extras_enabled=False` matches B's operational path, not its identifiers.

### POLICY-04 — `FULLY_OPTIMIZED` greedy adapter and end-to-end comparison (COMPLETE)

Implemented 2026-11-22; evidence in
[`slices/2026-11-22-POLICY-04-full-optimized.md`](slices/2026-11-22-POLICY-04-full-optimized.md).
It delivered `FullOptimizedPolicy`, the default four-policy comparison with all five deltas,
the required edge cases, and `tests/statistical/`. D is a one-step greedy engine; Monte Carlo
replacement remains SLICE-08.

### GATE-1B — Four-policy 25k/10-day benchmark evidence (COMPLETE)

Evidence: [`slices/2026-11-23-GATE-1B-four-policy-benchmark.md`](slices/2026-11-23-GATE-1B-four-policy-benchmark.md).
Five paired rollouts on the staggered primary fixture: A 21,665.44; B 21,937.02; C 22,126.42;
D 22,328.85; primary `E_D−E_B` +391.83 [383.66, 400.01], 251.7 s. The legacy all-due fixture at
one rollout is structural only. Limitations: synthetic data, uncalibrated grade model, greedy
Policy D, five-rollout pilot compute budget, no memory measurement.

### SLICE-07A — Synthetic calibration pipeline validation (COMPLETE)

Implemented 2026-11-23; evidence in
[`slices/2026-11-23-SLICE-07A-synthetic-calibration.md`](slices/2026-11-23-SLICE-07A-synthetic-calibration.md).
It adds `ReviewObservation`, chronological splits, a smoothed state/step grade fit, held-out
log-loss/Brier/reliability metrics, artifact round-trip, and explicit synthetic-only labelling.
`source="real"` was enabled by SLICE-07B (ADR-0037) after the active profile was verified as
populated and reset-safe.

### SLICE-08 — Monte Carlo policy search for `FULLY_OPTIMIZED` (COMPLETE)

Implemented 2026-11-23; evidence in
[`slices/2026-11-23-SLICE-08-monte-carlo.md`](slices/2026-11-23-SLICE-08-monte-carlo.md).
The bounded engine searches three ranking variants with a search seed, selects by mean recall,
then evaluates the selected variant with held-out evaluation seeds. `optimize_schedule`
supports `optimizer="monte_carlo"`; `compare_policies` uses it for Policy D. GATE-1B was re-run
(primary 391.7 s; same measured recall at that seed). It is a finite-policy search, not a global
optimum.

### SLICE-09 — Policy-aware orchestration (COMPLETE)

Implemented 2026-11-23; evidence in
[`slices/2026-11-23-SLICE-09-orchestration.md`](slices/2026-11-23-SLICE-09-orchestration.md).
It adds `compare_scenarios`, an ascending evaluated workload grid with `E_D−E_B` as the default
target, bracket/infeasible reporting, and a typed-unsupported new-card allocation. The frontier
is an evaluated grid, not a certified minimum.

### SLICE-10 — Rolling replanning with progress ledger (COMPLETE)

Implemented 2026-11-23; evidence in
[`slices/2026-11-23-SLICE-10-rolling-replan.md`](slices/2026-11-23-SLICE-10-rolling-replan.md).
`ProgressLedger` carries actual review IDs and consumed attempts; `rolling_replan` rejects stale
snapshots, advances the plan start, subtracts consumed capacity, and evaluates the four policies
on the remaining horizon. It returns `PolicyComparison` under ADR-0030. Time budgets and
committed new cards remain explicit unsupported/recorded-only cases.

## 4. Verification commands

From `D:\_Projects\fsrs-exam-optimizer`:

```powershell
uv sync
uv run ruff check .
uv run mypy src

# POLICY-01
uv run pytest tests/unit/test_policy_ids.py tests/unit/test_policy_comparison.py tests/contract/test_policy_contract.py tests/architecture -q
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property -q

# POLICY-02
uv run pytest tests/unit/test_regular_fsrs.py tests/parity/test_regular_fsrs_order.py tests/property/test_policy_invariants.py -q
uv run pytest tests/performance/test_policy_scale.py -m slow -q

# POLICY-03
uv run pytest tests/unit/test_fsrs_plus.py tests/unit/test_greedy_gain.py tests/integration/test_policy_comparison.py -q

# POLICY-04
uv run pytest tests/unit/test_compare_policies.py tests/contract/test_policy_contract.py tests/integration/test_policy_comparison.py tests/statistical/test_policy_comparison.py -q
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical -q

# GATE-1B
uv run pytest tests/performance/test_four_policy_benchmark.py -m slow -s --durations=5

# Later
uv run pytest tests/unit/test_calibration.py tests/statistical/test_calibration.py -q
uv run pytest tests/unit/test_monte_carlo.py tests/statistical/test_monte_carlo.py -q
```

`tests/statistical` exists and is part of the local gate; the earlier "does not exist" note is
historical.

## 5. Dependency and order

| Order | Package | Depends on | Gate/evidence |
|---|---|---|---|
| 0 | APP-PIN-01D | ADR-0033 | **Complete** — app pin corrected to `c3781ed`; F-01 resolved; 24 targeted tests pass |
| 1 | POLICY-01 | SLICE-06 | Contract + unit |
| 2 | POLICY-02 | POLICY-01 | B feasible/reproducible |
| 3 | POLICY-03 | POLICY-02 | No-displacement invariant |
| 4 | POLICY-04 | POLICY-03 | Four results + five deltas |
| 5 | GATE-1B | POLICY-04 | Paired four-policy evidence |
| 6 | SLICE-08 | GATE-1B, ADR-0018 | G3 |
| 7 | SLICE-07A | POLICY-01 | Synthetic pipeline |
| 8 | SLICE-07B | data, ADR-0019/20 | Real calibration/G0 |
| 9 | SLICE-09 | POLICY-04, GATE-1B | G4 |
| 10 | SLICE-10 | SLICE-09, app ledger | **Complete** — ADR-0008/0030; policy-aware, future-only, stale-safe |
| Parallel | App read-only adapter | APP-PIN-01 | Phase 2 / Gate 2 |

Do not start SLICE-08 before GATE-1B. Do not claim a policy advantage before GATE-1B.
SLICE-07A may run after POLICY-01; SLICE-07B waits for a populated, reset-safe database (F-01
is fixed app-side).

## 6. Gate definitions of done

- **POLICY-01:** canonical IDs/aliases; serializable comparison DTOs; five deltas unit-tested;
  default four fails closed naming missing policies; existing APIs unchanged.
- **POLICY-02:** B registered; due-first/backlog/no-NEW/global caps; documented deviations;
  due-order parity where comparable; property tests; 25k index smoke.
- **POLICY-03:** C registered; B-first; extras only residual; `extras off == B`; no displacement.
- **POLICY-04:** default four + five comparisons; A deterministic; B/C/D uncertainty; capacity
  allowed/used; negatives valid; edge cases pass; zero writes.
- **GATE-1B:** all four feasible; five deltas + CIs; primary `E_D − E_B` names B; runtime/memory/
  commands recorded; no superiority claim.
- **G3:** after SLICE-08; four policies share one contract; paired held-out; engine swap safe.
- **G4:** orchestration/frontier feasible and consistent per policy; rolling replan future-only,
  idempotent, stale-safe.

## 7. Immediate next actions

1. APP-PIN-01E is complete: the app pin is `7673faf` (ADR-0035) and F-01 is resolved
   app-side. SLICE-11 live/plan-aware queue mode still requires an app workstream;
   ADR-0013/0014 are accepted, so this is implementation sequencing, not an open decision.
2. Keep D1-B (fuller app fidelity) and D3-B (keyed CRN) deferred as documented; revisit only on
   the triggers in §2.1.
3. SLICE-07B real fit is **complete** (195 observations; test log loss 1.2373 / Brier 0.6849;
   ADR-0037).
4. SLICE-11 is live/plan-aware queue mode; the app adapter, advisory mode, and explicit
   optimizer session are already committed app-side.
