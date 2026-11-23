---
title: "Four-policy implementation plan — POLICY-01 through GATE-1B and downstream"
summary: "Detailed, ordered work packages derived from an independent repo audit after ADR-0029."
status: "Active"
date: "2026-11-22"
---

# Four-policy implementation plan

**Basis.** Independent planning audit at optimizer `master` `e0518f2` (clean tree), app checkout
`58336d6`, `fsrs-full` `70d897e` (0.4.0). This plan implements
[ADR-0029](../decisions/0029-four-policy-evaluation.md) / FE DE ERRATAS 001 without rewriting
working components. It is the execution detail behind
[`slice-roadmap.md`](slice-roadmap.md) and [`transition-plan.md`](transition-plan.md).

**Status.** Specifications and docs are reconciled; POLICY-01 is implemented. No B/C/D
evaluator or Monte Carlo exists yet.

## 1. Verified current state

| Implemented | Specified, missing |
|---|---|
| Neutral DTOs/errors, snapshot JSON round-trip | `REGULAR_FSRS` selection adapter |
| `optimize_schedule` (greedy only), `no_extra_reviews` | `FSRS_PLUS_OPTIMIZED` composition |
| FSRS adapter with parity; fuzz forced off | `FULLY_OPTIMIZED` simulator policy |
| Policy A evaluator (`no_extra_reviews`) | Monte Carlo search, calibration pipeline |
| Greedy Policy-D prototype with episode budgets | `tests/statistical`, JSON Schemas |
| Event simulator, policy/grade ports, fallback grade model | B/C/D comparison evaluation |
| POLICY-01 IDs, aliases, comparison DTOs, five deltas, `compare_policies` shell | — |

**Verified drift (2026-11-22):**

- The application checkout is `58336d6` (`chore/retire-exam-revision`); `exam_revision` imports
  and `modules/planning` are gone. `CLAUDE.md`, `00_INVARIANTS.md`, `11_DEPENDENCY_MAP.md`, and
  ADR-0027 still pin `37ba588`. Do **not** silently re-pin: re-verify interfaces at the new
  commit and record a new ADR/pin correction (APP-PIN-01).
- `CLAUDE.md` still says `tests/property` does not exist; it does. Only `tests/statistical` is
  missing (fixed by this plan).
- `docs/contracts/examples/scenario.json` now carries forward-looking `policies`; the current
  `ExamScenario.to_dict()` does not. `policy_comparison.json` is keyed by policy, while
  `02_CONTRACTS.md` requires canonical order. POLICY-01 must pick the contract shape.
- `10_IMPLEMENTATION_PLAN.md` lists behavior models before the simulator, while SLICE-06
  delivered the simulator first with a fallback. Historical order is retained; this plan
  supersedes it for execution.
- `README.md` repository layout omits integration/property/performance tests.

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
- **D7 = B/C accepted.** Keep the verified `37ba588` pin for library work; record the
  `58336d6` drift; run APP-PIN-01 before any Phase 2 adapter work. Any re-pin is a new ADR.
- **D5 = A accepted (2026-11-22).** Separate `POLICY_SCHEMA_VERSION = "0.2.0"`; snapshot and
  schedule remain `0.1.0`. Policy selection is a `compare_policies` argument, **not** an
  `ExamScenario` field. Comparison run IDs include the ordered policy list; legacy
  `optimize_schedule`/`no_extra_reviews` run IDs are unchanged. Implementation: POLICY-01.

| ID | Decision | Status / recommended default | Blocks |
|---|---|---|---|
| D1 | `REGULAR_FSRS` fidelity | **A accepted**: learning-first, due-first, randomization off, no new, no pre-due, global scenario caps; deviations documented. B deferred. | POLICY-02 |
| D2 | Matched-workload basis | Equal allowed capacity, report used; label any matched-used variant | GATE-1B |
| D3 | Paired randomness | **A accepted**: paired by rollout index with shared evaluation seed; also unpaired SE. B future. | POLICY-04/GATE-1B |
| D4 | Calibration path | SLICE-07A synthetic pipeline validation; real fit gated on F-01/data | SLICE-07 |
| D5 | Schema/selection location | **A accepted**: separate `POLICY_SCHEMA_VERSION = "0.2.0"`; snapshot stays `0.1.0`; policies are a `compare_policies` argument; comparison run ID includes the policy list | POLICY-01 |
| D6 | Benchmark fixture | Staggered-due 25k primary, legacy all-due fixture for comparability | GATE-1B |
| D7 | App pin | **B/C accepted**: keep `37ba588` authoritative; drift recorded; APP-PIN-01 before Phase 2; no silent re-pin | APP-PIN-01 / Phase 2 |
| D8 | C reserve variant | No reserve in default C; a named variant needs an ADR | POLICY-03 |
| D9 | GATE-1B rollouts | 50 evaluation rollouts as a starting point; finalize under ADR-0018 | GATE-1B |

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

### APP-PIN-01 — Re-verify the application pin (parallel, prerequisite for Phase 2)

- **Objective:** Re-run the SLICE-00/00R style interface verification at `fsrs_cards@58336d6`
  now that `exam_revision`/`modules/planning` are retired.
- **Deliverables:** updated verification record; ADR-0027 correction or successor; updated
  `CLAUDE.md`, `00_INVARIANTS.md`, `11_DEPENDENCY_MAP.md` pins **only after** owner approval.
- **Tests/commands:** read-only source inspection; `git -C fsrs_cards status`;
  `grep -rn exam_revision apps/api/src`; import/path checks; record exact commands.
- **Acceptance:** every audit path re-resolves; snapshot read path still valid; F-01 status
  rechecked; no source in the sibling modified.
- **Risk:** drift invalidates adapter assumptions. Mitigation: no app adapter work until done.
- **Rollback:** docs-only.

### POLICY-01 — Policy identity, comparison DTOs, five deltas, facade shell (COMPLETE)

Implemented 2026-11-22; evidence in
[`slices/2026-11-22-POLICY-01-policy-contract.md`](slices/2026-11-22-POLICY-01-policy-contract.md).
It delivered `PolicyId`/aliases, `POLICY_SCHEMA_VERSION = "0.2.0"`, `PolicyResult`,
`PolicyComparison`, the five deltas with paired/unpaired uncertainty, and a fail-closed
`compare_policies` registering only Policy A. No `ExamScenario.policies` field was added.
B/C/D registration remains in POLICY-02..04.

### POLICY-02 — `REGULAR_FSRS` adapter, policy view, scale index

- **Objective:** Policy B: learning-first, due-first, backlog-draining over the simulator,
  global caps, documented deviations; tractable at 25k.
- **Files:** extend `ports/policy.py` with `PolicyCandidate`/`PolicyView`; new
  `simulation/index.py`; index-backed view in `simulation/events.py`; new
  `policies/regular_fsrs.py`; new `evaluation/policy_runners.py`; register B in
  `evaluation/policy_comparison.py`; preserve `user_priority` in `domain/state.py`.
- **Algorithm:** select only cards due on/before today (no pre-due default), earliest due first,
  then priority/card ID; backlog drains; one review per card per day; no NEW; global scenario
  caps only (per-preset limits are not in `PresetConfig`; do not invent them). No eligible due
  card → `None`. Index maintains due heap/pending/reviewed sets; update on attempt/day rollover.
  Runner records attempts allowed/used, per-rollout values, SE, optional actions.
- **Tests:** unit ordering/backlog/no-prevue/no-NEW/caps/metadata; parity against
  `fsrs_core.application.queue_policy` due order where comparable; property invariants;
  integration A vs B; performance 25k index smoke; deviation report in the slice record.
- **Acceptance:** B yields a full `PolicyResult`, reproducible per seed; deviations documented;
  existing tests unchanged. **Dependencies:** POLICY-01. **Risks:** fidelity, scale, same-day
  convention, lost priority metadata. **Rollback:** unregister B; view addition optional.

### POLICY-03 — `FSRS_PLUS_OPTIMIZED` residual-capacity composition

- **Objective:** Mandatory B reviews first; optimizer extras only from residual capacity; no
  displacement; extras-off equals B.
- **Files:** new `policies/greedy_gain.py` (online positive-gain selector), new
  `policies/fsrs_plus_optimized.py`; register C; tests.
- **Algorithm:** C delegates to B; only when B has no due card does it choose a positive-gain
  extra, scored by deterministic Good-path terminal gain per attempt, with a daily shortlist.
  `FsrsPlusConfig(reserve_attempts=0, reserve_fraction=0.0)`; a reserve variant requires an ADR.
- **Tests:** unit B-first/no-due-only/extras-off identity/caps; property no displacement and
  calendar/budget invariants; integration A/B/C; performance shortlist smoke.
- **Acceptance:** `C(extras off)` byte-identical to B; no displacement. **Dependencies:**
  POLICY-02. **Risks:** scoring cost, obligation deferral, duplicate scoring logic.
  **Rollback:** unregister C.

### POLICY-04 — `FULLY_OPTIMIZED` greedy adapter and end-to-end comparison

- **Objective:** Register D, complete the default four-policy comparison, prove all five deltas
  and the required edge cases.
- **Files:** new `policies/full_optimized.py`; final assembly in
  `evaluation/policy_comparison.py`; tests unit/contract/integration/statistical/property.
- **Algorithm:** one snapshot/model/calendar/scenario; A once; B/C/D with shared evaluation
  seeds and paired-by-index differences; unpaired SE retained; equal allowed capacity and
  per-policy used; negative results retained; time caps/new cards raise before running.
  `optimize_schedule` unchanged.
- **Required edge cases:** no due under B but D has value; B consumes all capacity; relearning
  displacement; D underuses; no days; tie; D loses; fallback label; learning cards without RSD.
- **Acceptance:** default returns four results + five comparisons; primary named; capacity
  allowed/used; no overclaim. **Dependencies:** POLICY-03. **Risks:** weak greedy, pairing
  misunderstanding, runtime. **Rollback:** registry back to A/B/C; greedy scheduling unchanged.

### GATE-1B — Four-policy 25k/10-day benchmark evidence

- **Objective:** First valid four-policy comparison under paired conditions.
- **Files:** `tests/performance/test_four_policy_benchmark.py`; new
  `docs/tasks/slices/2026-11-22-GATE-1B-four-policy-benchmark.md`; updates to testing, roadmap,
  transition plan, CLAUDE/README.
- **Fixtures:** staggered-due 25k (primary, mixed states, due dates across the 10 days) and the
  legacy all-due fixture (comparability). Same snapshot/presets/exam/calendar/caps/model/terminal
  rule/seed policy.
- **Report:** A/B/C/D recall, five deltas + 95% intervals, attempts allowed/used, per-day usage,
  runtime, memory, warnings, pairing method, fingerprints, run IDs; zero writes.
- **Acceptance:** all four feasible; five comparisons including negatives; primary names B as
  denominator; capacity allowed/used; output/commands recorded; no superiority claim.
- **Dependencies:** POLICY-04. **Risks:** runtime, benchmark validity, B idling, MC noise.
  **Rollback:** evidence/test only.

### SLICE-07A — Synthetic calibration pipeline validation (parallel after POLICY-01)

- **Objective:** Build the calibration pipeline without pretending to fit the user: observations,
  chronological splits, Brier/log-loss/reliability/coverage, artifacts, fitted `GradeModel`.
- **Files:** `contracts/models.py` (`ReviewObservation`, `CalibrationReport`), new `behavior/`,
  fitted-model factory in `adapters/grade_model.py`, unit/statistical tests.
- **Acceptance:** recovers known synthetic probabilities within tolerance; labels
  `synthetic_calibration`/`not_personalized`; injectable into comparisons without API change.
- **Gate:** real fit (SLICE-07B) only after F-01 and a populated read-only DB; ADR-0019/0020.

### SLICE-08 — Monte Carlo search for `FULLY_OPTIMIZED`

- **Objective:** Replace greedy D behind the unchanged API; separate search/evaluation seeds;
  truthful `best_found`.
- **Files:** new `optimizers/monte_carlo.py`; additive `OptimizerOptions` fields; engine
  selection in `api.py`/comparison; tests unit/contract/statistical/performance.
- **Acceptance:** G3: four policies share one contract; A deterministic; B/C/D paired held-out;
  primary `E_D − E_B`; swapping D's engine changes no API; best-found recorded; D may lose.
- **Dependencies:** GATE-1B, ADR-0018. **Rollback:** greedy remains default; unregister MC.

### SLICE-09 / SLICE-10 — Policy-aware orchestration and rolling replanning

- **SLICE-09:** `compare_scenarios(..., policies=...)`, per-policy frontier/inverse workload with
  `E_D − E_B` default and named denominators, new-card allocation still typed-unsupported until
  ADR-0016 + pool/model.
- **SLICE-10:** `rolling_replan` with `ProgressLedger`, future-only changes, idempotent log-ID
  reconciliation, stale-plan discard, policy-aware results. Live mode still needs F-01/F-02.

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

`tests/statistical` does not exist until POLICY-04; do not report it as passing before then.

## 5. Dependency and order

| Order | Package | Depends on | Gate/evidence |
|---|---|---|---|
| 0 | APP-PIN-01 | owner approval for re-pin | Verification record; ADR-0027 correction |
| 1 | POLICY-01 | SLICE-06 | Contract + unit |
| 2 | POLICY-02 | POLICY-01 | B feasible/reproducible |
| 3 | POLICY-03 | POLICY-02 | No-displacement invariant |
| 4 | POLICY-04 | POLICY-03 | Four results + five deltas |
| 5 | GATE-1B | POLICY-04 | Paired four-policy evidence |
| 6 | SLICE-08 | GATE-1B, ADR-0018 | G3 |
| 7 | SLICE-07A | POLICY-01 | Synthetic pipeline |
| 8 | SLICE-07B | F-01, data, ADR-0019/20 | Real calibration/G0 |
| 9 | SLICE-09 | POLICY-04, GATE-1B | G4 |
| 10 | SLICE-10 | SLICE-09, app ledger | G4/G5 partial |
| Parallel | App read-only adapter | APP-PIN-01 | Phase 2 / Gate 2 |

Do not start SLICE-08 before GATE-1B. Do not claim a policy advantage before GATE-1B.
SLICE-07A may run after POLICY-01; SLICE-07B waits for F-01 and data.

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

1. Start POLICY-02: policy view/candidate metadata, indexed simulator access, and the
   `REGULAR_FSRS` due/backlog adapter under D1-A.
2. Run APP-PIN-01 in parallel before any app adapter work.
3. Keep D1-B (fuller app fidelity) and D3-B (keyed CRN) deferred as documented; revisit only on
   the triggers in §2.1.
4. Do not start POLICY-03 before POLICY-02's no-displacement baseline is proven.
