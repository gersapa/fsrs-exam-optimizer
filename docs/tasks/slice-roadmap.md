---
title: "Slice roadmap"
summary: "Current milestone, slice table, handoff order, and verification baseline."
status: "Active"
date: "2026-11-22"
---

# Slice roadmap

**Baseline:** repository after APP-CONSUMPTION-01, EXPORT-LOADER-01, LEARNING-CURVE-01,
REAL-SENSITIVITY-01, SLICE-07B, ANKI-03, GATE-1B-RELEASE-RUN, SLICE-17, SLICE-18, and
GREEDY-EXPECTED-VALUE-01 (2026-11-24).
`fsrs_cards` `master` is at `8975378`: source pin `7673faf` (ADR-0035) and optimizer checkout
ref `8ac6ed0` (ADR-0040), with the advisory optimizer integration, advisory mode, explicit
optimizer session, reset-safe review sequences (F-01), opt-in real model, and persisted
grade-model provenance committed. The app depends on `fsrs-exam-optimizer` (pinned at library
`8ac6ed0`) and `fsrs-full>=0.4.1,<0.5`. **`fsrs-full` is pinned at `5e3910e`
(0.4.1)** under ADR-0031; the dependency floor is `>=0.4.1,<0.5`, and the fuzz preview is
verified against it. Both siblings are `master`. See
[`../PROJECT-INITIALIZATION-REPORT.md`](../PROJECT-INITIALIZATION-REPORT.md) and
[`slices/2026-11-24-APP-CONSUMPTION-01.md`](slices/2026-11-24-APP-CONSUMPTION-01.md).

**Current milestone:** M5 orchestration and the advisory app integration are complete.
SLICE-07B real per-user `fsrs_cards` calibration is complete (ADR-0037), ANKI-03 added an
exploratory duration model, and the library now loads the app’s calibration export and
exposes the opt-in selection (EXPORT-LOADER-01, LEARNING-CURVE-01, ADR-0039). Next: the
app-side consumption slice in
[`APP-CONSUMPTION-HANDOFF.md`](APP-CONSUMPTION-HANDOFF.md), then SLICE-11 live/plan-aware
queue mode. The detailed plan is
[`four-policy-implementation-plan.md`](four-policy-implementation-plan.md).
A labelled **external** behavior calibration on the user's Anki corpus is also complete
(ANKI-01/ANKI-02, ADR-0036).
**Active workstreams:** none.
**Latest evidence:** REAL-SENSITIVITY-01
([`slices/2026-11-23-REAL-SENSITIVITY-01.md`](slices/2026-11-23-REAL-SENSITIVITY-01.md)):
a labelled pilot comparison on the app snapshot puts `E_D − E_B` at +1.7995 under the fallback
model and +0.2082 under the real fitted model (20 rollouts, 176 cards). It is a sensitivity
check only, not a primary or superiority claim. SLICE-07B
([`slices/2026-11-23-SLICE-07B-real-calibration.md`](slices/2026-11-23-SLICE-07B-real-calibration.md)):
real per-user calibration is enabled and ran read-only against the active app profile (195
observations; test log loss 1.2373 / Brier 0.6849; ADR-0037). App evidence:
APP-CONSUMPTION-01
([`slices/2026-11-24-APP-CONSUMPTION-01.md`](slices/2026-11-24-APP-CONSUMPTION-01.md)):
app `master` is `8975378`, the optimizer ref is `8ac6ed0`, the opt-in flag and persisted
provenance (schema 52) are committed, and 1321 backend / 1203 workbench tests pass. The
default remains the generic preset; personalized fits are explicit and sample-gated.
Library evidence: RELEASE-0.2.0
([`slices/2026-11-24-RELEASE-0.2.0.md`](slices/2026-11-24-RELEASE-0.2.0.md)):
665 fast and 6 slow tests pass; GATE-1B passes at staggered 810.1 s (< 900), legacy 282.9 s
(< 360), memory 56.0 MiB under ADR-0042. SLICE-17 built a clean wheel with `py.typed`,
no tests, and complete metadata; SLICE-18 added budget property invariants. ANKI-00 added a
read-only Anki coverage tool and measured 9,474 usable reviews since 2025-08 from the user's
collection. ANKI-01 added the revlog importer (10,862 observations since 2025-01-01; 23,542
full history), and ANKI-02 added the labelled external calibration path
(`external_corpus_calibration`, `personalized=false`): the 2025-01-01 window scored test log
loss 1.3226 / Brier 0.7075 versus 1.3678 / 0.7389 for full history. The external corpus is not
`fsrs_cards` personalization and does not fit FSRS transitions. APP-DATA-01 corrected the
recurring "0 bytes" claim: the active backend database `apps/api/data/library.sqlite` is
populated (193 review logs, 43 cards, 2026-11-01 → 2026-11-23); the empty file was the
root-level `data/library.sqlite` default. SLICE-07B enabled and ran real per-user calibration:
`personalized_calibration`, `personalized=true`, 195 observations (the live DB grew by two),
test log loss 1.2373 / Brier 0.6849, with a single-user/sample-size warning (ADR-0037).
ANKI-03 added an exploratory duration model (primary global median 24,000 ms; full history
10,861 ms) and did not enable time admission (ADR-0015). PERSONALIZATION-OPTIN-01 makes the
generic preset the explicit default (`CalibrationLabel.FALLBACK`) and adds
`select_grade_model` with a 300/60/30/50 sufficiency guardrail and a
`small_sample_opt_in` warning; app wiring is pending (ADR-0039). EXPORT-LOADER-01 parses the
app's `exam_calibration_observations/1` artifact, and LEARNING-CURVE-01 shows no plateau yet
on 214 observations (log loss 0.9213 → 1.1115 across prefixes; descriptive only).
GREEDY-EXPECTED-VALUE-01 (ADR-0041) replaces the deterministic-Good greedy valuation with
expected gain per expected attempt (`greedy_v2`), adds the optional `last_rating`, and adds
Monte Carlo's `expected_gain` rank mode. The 25k baseline+greedy benchmark measures 108.7 s.
665 non-performance tests pass.

## Milestones

| Milestone | Objective | Exit |
|---|---|---|
| M0 — Verify | Confirm sibling interfaces, DTO mapping, semantics, and data coverage | Phase 0 verification matrix approved |
| M1 — Foundations | Package skeleton, contracts, FSRS adapter, no-write proof | G0/G1 gates |
| M2 — Baseline | No-review evaluator and greedy scheduler | G2 partial |
| M2b — Policy framework | `NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, `FULLY_OPTIMIZED`, all five comparisons | GATE-1B; G3 partial |
| M3 — Stochastic | Behavior model and event simulator | G2 |
| M4 — Optimization | Monte Carlo engine and four-policy comparison | G3 |
| M5 — Orchestration | Scenarios, frontier, allocation, rolling replan | G4 |
| M6 — Integration | Optional live adapter in `fsrs_cards` | G5 |
| M7 — Validation | Prospective evidence | ADR-0020 satisfied |

## Slice table

| Slice | Objective | Requirements / ADRs | Status |
|---|---|---|---|
| SLICE-00 | Read-only Phase 0 verification of `fsrs_cards` and `fsrs-full`; confirm audit paths, semantics, and drift | ADR-0023/0027, R-001 | **Complete; re-verified (SLICE-00R)** |
| APP-PIN-01 | Re-verify the application interface at the current checkout (exam_revision retired) | ADR-0027/0023 | **Verified at `2e86b2c`; historical** |
| APP-PIN-01A | Re-verify the committed read-only adapter and Gate 2 tests | ADR-0027/0023/0030 | **Verified at `b877a99`; historical** |
| APP-PIN-01B | Re-verify the committed advisory integration and targeted tests | ADR-0027/0023/0030 | **Verified at `7ac9307`; historical** |
| APP-PIN-01C | Correct the stale app pin after the app adopted the optimizer and re-pinned siblings | ADR-0027/0031/0032 | **Complete — pin corrected to `146c671` (ADR-0032); historical** |
| APP-PIN-01D | Correct the pin and F-01 status after the reset-safe sequence fix landed | ADR-0032/0033 | **Complete — pin corrected to `c3781ed` (ADR-0033); F-01 resolved app-side; 24 targeted tests pass** |
| APP-PIN-01E | Re-verify the completed optimizer integration at the new app HEAD | ADR-0035 | **Complete — verified at `7673faf`; 25 targeted tests pass; pin corrected to `7673faf`** |
| APP-OPTIMIZER-PIN-C4EB449 | Move the app optimizer checkout ref after SLICE-07B/ANKI-03 | ADR-0038 | **Complete (2026-11-23; historical)**; `FSRS_EXAM_OPTIMIZER_REF=c4eb449`; 37 app tests pass; default model unchanged |
| PERSONALIZATION-OPTIN-01 | Fallback default, explicit personalized opt-in, sufficiency guardrail | ADR-0037/0039 | **Complete (library, 2026-11-23)**; app wiring pending |
| EXPORT-LOADER-01 | Loader for the app `exam_calibration_observations/1` export | ADR-0037, app ADR 0187 | **Complete (2026-11-23)**; schema, contract tests, no PII in metadata |
| LEARNING-CURVE-01 | Empirical learning curve for the grade model | REQ-BEH-001, ADR-0039 | **Complete (2026-11-23)**; 214 observations; no plateau within tolerance 0.01; descriptive only |
| APP-CONSUMPTION-01 | App opt-in, persisted grade-model provenance, UI notice, optimizer pin | ADR-0037/0039/0040 | **Complete (2026-11-24)**; app `8975378`; schema 52; 1321 backend + 1203 workbench tests; pin `8ac6ed0` |
| SLICE-01 | Read-only vertical slice: package skeleton (`fsrs-full>=0.4.0,<0.5`), DTOs, ports, typed errors, FSRS adapter, no-review evaluator, greedy baseline | REQ-API-001, REQ-MEM-001, REQ-SIM-001, REQ-OBJ-001, ADR-0001/0003/0005/0021/0024/0025/0026/0028 | **Complete** |
| SLICE-02 | Parity hardening: every state/rating, calendar/DST, empty step lists, maximum interval, and adversarial configs against 0.4.0 | REQ-MEM-001, ADR-0003/0027 | **Complete** |
| SLICE-03 | Snapshot contract round-trip and the no-write integration test (adapter-level import path) | REQ-SIM-001, NFR-DATA-001 | **Complete** |
| SLICE-04 | Baseline result with full provenance and the ADR-0026 terminal rule across all states | REQ-OBJ-001, ADR-0011/0026 | **Complete** |
| SLICE-05 | Greedy budget accounting including simulated learning/relearning attempts | REQ-BUD-001, ADR-0006/0009 | **Complete** |
| SLICE-06 | Stochastic event simulator with invariant/property tests | REQ-SIM-001, REQ-CAL-001 | **Complete** |
| POLICY-01 | Policy identifiers, `PolicyComparison` DTOs, five comparison calculations, legacy aliases, `compare_policies` facade shell | ADR-0029, REQ-API-006/OBJ-001 | **Complete** |
| POLICY-02 | `REGULAR_FSRS` due/backlog selection adapter verified against the app; global caps; learning/relearning; deviation report | ADR-0029, REQ-POL-002 | **Complete** |
| POLICY-03 | `FSRS_PLUS_OPTIMIZED` composition: mandatory regular reviews first, residual-capacity extras; separate reserve variant | ADR-0029, REQ-POL-003 | **Complete** |
| POLICY-04 | `FULLY_OPTIMIZED` policy adapter over the greedy engine; `compare_policies` end-to-end; edge-case tests | ADR-0029, REQ-POL-004 | **Complete** |
| GATE-1B | Four-policy 25k/10-day benchmark with paired seeds, uncertainty, capacity allowed/used | ADR-0029, 08_VALIDATION §7 | **Passed with limitations** |
| SLICE-07 | Grade/relearning behavior model with calibration report | REQ-BEH-001, ADR-0019/0037 | **Complete — SLICE-07A synthetic; SLICE-07B real path (ADR-0037)** |
| SLICE-07A | Synthetic calibration pipeline validation (explicitly not personalized) | REQ-BEH-001, ADR-0019 | **Complete** |
| SLICE-07B | Real per-user `fsrs_cards` calibration: personalized label, warnings, read-only reader/CLI | REQ-BEH-001, ADR-0019/0037 | **Complete (2026-11-23)**; 195 observations; test log loss 1.2373 / Brier 0.6849; single-user, sample-size limited |
| SLICE-08 | Monte Carlo policy search for `FULLY_OPTIMIZED`; paired four-policy comparison | ADR-0002, ADR-0018, ADR-0029 | **Complete** |
| SLICE-09 | Orchestration: scenarios, frontier, allocation, all per policy | REQ-API-002..004, ADR-0029 | **Complete** |
| SLICE-10 | Rolling replanning with progress ledger | REQ-API-005, ADR-0008/0030 | **Complete** |
| SLICE-10A | Versioned `ProgressLedger` JSON round-trip | REQ-API-005, ADR-0008/0030 | **Complete** |
| SLICE-10B | `py.typed` marker in source and wheel | NFR-MAINT-001 | **Complete** |
| SLICE-10C | Version/dependency/docs-index invariants | NFR-MAINT-001 | **Complete** |
| SLICE-10D | Explicit `replan_at` future-only guard | REQ-API-005, ADR-0008/0030 | **Complete** |
| SLICE-11 | Live/plan-aware queue mode (adapter, advisory mode, and explicit session already committed app-side) | ADR-0013/0014 | App-owned; not started in this repo |
| ADR-DECISIONS-01 | Reconcile stale status lines, add the ADR-0017 proposal, and enforce weighted objective selection | ADR-0017, REQ-OBJ-001 | **Complete (2026-11-23)** |
| ADR-DECISIONS-02 | Record ADR-0012/0017/0022 decisions and add the implied modeling disclosures | ADR-0012/0017/0022, REQ-REP-001 | **Complete (2026-11-23)** |
| ADR-DECISIONS-03 | Record ADR-0015/0016/0019 decisions and cover the facade-level refusals | ADR-0015/0016/0019, REQ-BUD-001 | **Complete (2026-11-23)** |
| ADR-DECISIONS-04 | Record ADR-0013/0014/0018/0020 decisions; close the ADR register | ADR-0013/0014/0018/0020 | **Complete (2026-11-23)**; no open ADR decisions |
| ADR-0018-IMPLEMENTATION | Work-unit budget plus optional app-configured time guard, with partial-result labels | ADR-0018, REQ-REP-001 | **Complete (2026-11-23)** |
| EVIDENCE-01 | Close F-11 (dual retrievability parity) and measure the Gate-1 25k Python memory envelope | ADR-0003, NFR-PERF-001 | **Complete (2026-11-23)** |
| SLICE-12 | JSON Schema assets for the four core v1 DTOs; regenerate and validate the contract examples | NFR-MAINT-001, 02_CONTRACTS | **Complete (2026-11-23)** |
| SLICE-12A | Add the `BaselineForecast` schema and example; complete the public result schemas | NFR-MAINT-001, 02_CONTRACTS | **Complete (2026-11-23)** |
| SLICE-13 | Canonical observation ordering and reset-episode segmentation (F-10 guardrail) | F-10, ADR-0003, REQ-BEH-001 | **Complete (2026-11-23)**; app-side F-01 resolved at `c3781ed` |
| SLICE-12B | Add the `ProgressLedger` schema and example; cover the persisted orchestration contract | NFR-MAINT-001, ADR-0030 | **Complete (2026-11-23)** |
| GATE-1B-MEMORY | Measure the GATE-1B four-policy Python memory envelope | ADR-0018, NFR-PERF-001 | **Complete (2026-11-23)**; 55.6 MiB historical proxy; clean rerun 55.5 MiB |
| SLICE-12C | Schemas for scenario comparison, workload frontier, allocation, and calibration report | NFR-MAINT-001, ADR-0029 | **Complete (2026-11-23)**; ten public payloads covered |
| SLICE-12D | Schemas for the training observation and the one-rollout simulation result | NFR-MAINT-001, REQ-BEH-001 | **Complete (2026-11-23)**; all twelve JSON-emitting DTOs covered |
| SLICE-13A | Enforce reset-episode exclusion in calibration by default | F-10, REQ-BEH-001 | **Complete (2026-11-23)**; exploratory opt-out retained |
| SLICE-13B | Property tests for canonical ordering and episode invariants | F-10, NFR-REL-001 | **Complete (2026-11-23)** |
| SLICE-14 | ADR-0012 fuzz sensitivity preview with a seedable draw | ADR-0012, REQ-REP-001 | **Complete (2026-11-23)**; verified against `fsrs-full` 0.4.1 |
| SIBLING-PIN-01 | Re-pin `fsrs-full` to 0.4.1 (`5e3910e`) and raise the dependency floor | ADR-0031 | **Complete (2026-11-23)** |
| SLICE-15 | Complete `ExamScenario` serialization and add the JSON round-trip | REQ-REP-001, 02_CONTRACTS | **Complete (2026-11-23)** |
| SLICE-16 | Publish batch and interactive compute profiles | ADR-0018, NFR-PERF-001 | **Complete (2026-11-23)**; starting points, not SLOs |
| SLICE-17 | Release packaging: build, wheel contents, metadata, changelog | NFR-MAINT-001 | **Complete (2026-11-23)**; no license declared yet |
| GATE-1B-RELEASE-RUN | Clean GATE-1B timing and five-rollout memory | ADR-0018, NFR-PERF-001 | **Complete (2026-11-23)**; all three gate tests pass |
| SLICE-18 | Property invariants for the work-unit budget and partial results | ADR-0018, NFR-REL-001 | **Complete (2026-11-23)** |
| GREEDY-EXPECTED-VALUE-01 | Expected-value greedy valuation, optional `last_rating`, MC `expected_gain` mode | ADR-0006/0009/0029/0041 | **Complete (2026-11-24)**; `greedy_v2`; 665 fast tests; 25k greedy 108.7 s |
| RELEASE-0.2.0 | 0.2.0 packaging, fast gate, performance suite, GATE-1B | NFR-PERF-001, ADR-0042 | **Complete (2026-11-24)**; 665 fast, 6 slow, GATE-1B 810.1 s / 282.9 s / 56.0 MiB under the new guards; wheel built |
| REV-01 | Revision contracts: tier specs, synthetic collection, options, search request, plan/forecast/search/card DTOs | ADR-0044, 02_CONTRACTS | **Complete (2026-11-29)**; 18 contract tests |
| REV-02 | Default FSRS-6 preset helper and the deterministic synthetic snapshot builder | ADR-0045 | **Complete (2026-11-29)**; 6 unit tests |
| REV-03 | Adaptive scheduler: marginal exam-day recall per attempt, follow-ups first, quotas and caps | ADR-0044 | **Complete (2026-11-29)** |
| REV-04 | Protection planner: floors per mode, absence patterns, SOO/full-scan timing search | ADR-0044 | **Complete (2026-11-29)**; fixture parity 6.0435 |
| REV-05 | Four-strategy comparison on paired seeds; optional process-parallel scoring | ADR-0044 | **Complete (2026-11-29)** |
| REV-06 | Five backward searches with typed statuses and no silent relaxation | ADR-0044 | **Complete (2026-11-29)** |
| REV-07 | Per-card traces, missed-day modelling, opt-in relearning reassessment | ADR-0044 | **Complete (2026-11-29)** |
| REV-08 | Composite `run_revision_simulation`, JSON Schemas, ADRs 0044–0046, docs, handoff, 0.3.0 | ADR-0044/0045/0046 | **Complete (2026-11-29)**; app page is a handoff |
| DOCS-TRUTH-PASS-03 | Reconcile current pins and add an enforced drift guard/cadence | NFR-MAINT-001 | **Complete (2026-11-24)**; app `8975378`, ref `8ac6ed0`, schema 52; pin test in fast gate |
| DOC-AUDIT-01 | Documentation consistency audit after the app/CI/library changes | NFR-MAINT-001 | **Complete (2026-11-23)** |
| ANKI-00 | Read-only aggregate coverage of the user's Anki collection | REQ-BEH-001 | **Complete (2026-11-23)**; 9,474 usable reviews since 2025-08; coverage report |
| ANKI-01 | Read-only revlog importer to canonical external `ReviewObservation` rows | REQ-BEH-001, ADR-0036 | **Complete (2026-11-23)**; 10,862 observations since 2025-01-01, 23,542 full history |
| ANKI-02 | External calibration comparison and external label/source | REQ-BEH-001, ADR-0019/0036 | **Complete (2026-11-23)**; primary 2025-01-01 test log loss 1.3226 / Brier 0.7075; labelled, not personalized |
| ANKI-03 | Exploratory per-state/rating review-duration model and aggregate Anki report | REQ-BEH-001, ADR-0015/0036 | **Complete (2026-11-23)**; primary global median 24,000 ms, full history 10,861 ms; no time admission |
| APP-DATA-01 | Verify the active app profile instead of the empty root-level default | REQ-BEH-001, ADR-0019 | **Complete (2026-11-23)**; `apps/api/data/library.sqlite` has 193 reset-safe observations across 43 cards; SLICE-07B unblocked |
| REAL-SENSITIVITY-01 | Labeled four-policy sensitivity check with the real fitted grade model vs the fallback | ADR-0029/0037 | **Complete (2026-11-23)**; pilot `E_D − E_B` +1.7995 fallback vs +0.2082 real; 176 cards, 20 rollouts; not a primary or superiority claim |
| CI-01 | Fast GitHub Actions gate for lint, types, and non-performance tests | NFR-MAINT-001, ADR-0031 | **Complete (2026-11-23)**; green run `45293111665` |
| CI-01A | Explicit private-sibling token preflight | NFR-MAINT-001 | **Complete**; token added, green run |
| CI-01B | First green Actions run | NFR-MAINT-001 | **Complete** — 1m5s, all steps passed |
| SIBLING-FUZZ-REQUEST | Request a seedable fuzz draw from `fsrs-full` to unblock the ADR-0012 sensitivity preview | ADR-0012 | **Landed in `fsrs-full` 0.4.1 (`5e3910e`); re-pinned under ADR-0031** |

## Transition

The app-side migration from `exam_revision` is sequenced in
[`transition-plan.md`](transition-plan.md): library offline → read-only adapter → shadow →
advisory preview → live cutover → cleanup. Phase 0 and the original Gate 1 passed; under
ADR-0029 the old Gate 1 (A vs greedy D) is insufficient, and GATE-1B is required before any
cross-policy claim. Phase 2 (the app read-only adapter) may start in parallel with POLICY-01;
it does not change review behavior. F-01 is fixed app-side at `c3781ed`; the active app
database is populated and reset-safe (APP-DATA-01), so real-history fitting is no longer
blocked on data. F-02 is resolved with `exam_revision` retirement.

## Handoff order

1. SLICE-00 — **complete**; verification only, no production code.
2. Transition Phase 0 / Gate 0 — **complete**; decisions and prerequisites recorded.
3. SLICE-01–06 — **complete**; foundations, parity, snapshot/no-write, baseline, budgets,
   stochastic simulator.
4. FE DE ERRATAS 001 / ADR-0029 — **documented**; four-policy specification and plan updated.
5. POLICY-01 — **complete**; canonical IDs, comparison DTOs, five deltas, aliases, facade shell.
6. POLICY-02 — **complete**; Regular FSRS policy, view/index, multi-rollout aggregation.
7. POLICY-03 — **complete**; residual-capacity supplemental policy with no displacement.
8. POLICY-04 — **complete**; `FULLY_OPTIMIZED`, four-policy comparison, statistical layer.
9. GATE-1B — **passed with limitations**; paired four-policy benchmark, 5 rollouts.
10. SLICE-08 — **complete**; bounded Monte Carlo Policy D with held-out evaluation.
11. SLICE-07A — **complete**; synthetic calibration pipeline validation, explicitly not personalized.
12. SLICE-09 — **complete**; policy-aware scenarios, evaluated frontier, typed allocation refusal.
13. SLICE-10 — **complete**; `ProgressLedger`, future-only reconciliation, stale rejection, and
    policy-aware rolling results.
14. SLICE-10A/B/C — **complete**; ledger round-trip, `py.typed`, and release/docs-index guards.
15. SLICE-10D — **complete**; explicit `replan_at` keeps a later replan future-only.
16. APP-PIN-01 — **re-verified at `2e86b2c`**. APP-PIN-01A — **re-verified at `b877a99`**;
    committed adapter, Gate 2 tests pass. APP-PIN-01B — **re-verified at `7ac9307`**.
    APP-PIN-01C — **pin corrected to `146c671` (ADR-0032)**. APP-PIN-01D — **pin corrected
    to `c3781ed` (ADR-0033)**; F-01 resolved app-side, 24 targeted app tests pass.
    APP-DATA-01 confirms the active profile is populated (193 observations, 43 cards), and
    SLICE-07B is **complete** (195 observations at run time; ADR-0037). SLICE-11 is app-owned
    and waits for the app workstream (ADR-0013/0014 are accepted).

In parallel, APP-PIN-01D corrected the app pin to `c3781ed` after the reset-safe sequence fix
landed. The detailed sequence is in
[`four-policy-implementation-plan.md`](four-policy-implementation-plan.md).

Do not implement Monte Carlo before the contract and parity slices pass. Do not claim a
policy advantage until GATE-1B produces all four results under paired conditions. F-01 and F-02
are resolved at the app pin and no longer block live integration.

## Deferred prerequisites (decision 2026-11-22)

SLICE-01 could proceed without fixing F-01 or F-02. F-01 was later fixed app-side (ADR-0033)
and F-02 was retired with `exam_revision`. They were sequenced as follows:

| Finding | Blocks | Not blocked | Required guardrail |
|---|---|---|---|
| F-01 reset/sequence collision | **Resolved app-side at `c3781ed` (app ADR 0180).** No longer blocks SLICE-07B; the active read-only database is now populated (APP-DATA-01). | SLICE-01 package, contracts, FSRS adapter, no-review evaluator, greedy baseline | Keep the SLICE-13 guardrails for historical observations: treat a reset (`state=NEW`, `reps=0`, prior logs exist) as an episode boundary; never assume `sequence` is monotonic or unique; order logs by `(review_time, sequence, log_id)`. `sort_observations` and `split_reset_episodes` are implemented. |
| F-02 app `planning` module imports `exam_revision` | **Resolved:** retired at the app pin. | All offline library work | Do not import or depend on `exam_revision` in this library. |
| F-03 terminal R for NEW cards | SLICE-01 terminal objective | Nothing else | Adopt a default now: NEW cards contribute `0.0` and are reported separately; LEARNING/RELEARNING use the engine `retrievability` from S/D; REVIEW use RSD. See ADR-0026. |

F-01 was an **application defect**; the app owner fixed it at `c3781ed`. The library's
contracts remain reset-safe if the adapter follows the guardrail above.

## Deferred future slices

| ID | Improvement | Revisit when | Guardrail |
|---|---|---|---|
| FUTURE-GREEDY-EXACT-EPISODE | Replace `greedy_v2`'s first-attempt + Good-continuation valuation with the full failure-branch episode expectation | Planning speed improves (faster FSRS calls, caching/memoization, state grouping, or a closed-form relearning loop) | Cut branches below a stated probability and report the bounded error; group similar states; solve relearning loops analytically; keep a **40,000-card** planning guard for greedy and Monte Carlo/other engines; a changed valuation semantics needs a new ADR, not a rewrite of ADR-0041 |

## Open decisions blocking scope

**No ADR decision is open as of 2026-11-23.** ADR-0011 is superseded by ADR-0029. Accepted:
ADR-0012 (deterministic fuzz-off; the labeled sensitivity preview is implemented in SLICE-14
against `fsrs-full` 0.4.1), ADR-0013
(advisory mode and explicit optimizer session committed app-side; live/plan-aware queue mode
remains), ADR-0014 (cheap next-card
shortcut plus periodic full replans), ADR-0015 (time caps unsupported; admission deferred),
ADR-0016 (no new cards), ADR-0017 (equal weights; explicit weights future), ADR-0018
(work-unit budget plus an optional app-configured time guard), ADR-0019 (generic uncalibrated
fallback; its per-user deferral is superseded by ADR-0037), ADR-0020 (staged validation
evidence), ADR-0022 (disclosed study-day exam-time resolution), ADR-0036 (labelled external
Anki corpus; no FSRS fitting, no cross-user pooling), and ADR-0037 (real per-user calibration,
single-user and sample-size limited). Deferred follow-ups are tracked as future slices,
not open decisions. None blocks POLICY-01..04 or the read-only adapter; live SLICE-11 remains
app-owned and gated on an app workstream. The sibling fuzz-draw request landed in
`fsrs-full` 0.4.1 (`5e3910e`), now the pinned engine (ADR-0031).

## Verification baseline

```powershell
uv sync
uv run ruff check .
uv run mypy src
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
uv run pytest tests/performance -m slow
uv run pytest tests/performance/test_four_policy_benchmark.py -m gate1b
```

Per-slice gate: 665 passed. Performance: 6 slow; the 25k baseline+greedy guard measures
108.7 s after ADR-0041. GATE-1B (2026-11-24, ADR-0042): 3 passed — staggered 810.1 s
(< 900), legacy 282.9 s (< 360), memory proxy 56.0 MiB. Historical pre-0.2.0 timing was
454.5 s / 190.5 s; both are regression ceilings, not targets. CI runs the fast gate on
PRs/pushes; performance and GATE-1B remain manual release checks. Records of completed slices
are appended to [`slices/`](slices/README.md).
