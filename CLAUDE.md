# CLAUDE.md — FSRS Exam Optimization Library

> **Agent entry point.** This file routes you to the authority; it does not restate it. Read
> this file, `docs/README.md`, and the documents linked below before making changes. The audit
> cited here is evidence to recheck, not a substitute for source inspection.

## Mission

Build a **standalone, replaceable, testable optimization library** that turns FSRS memory
snapshots, review-history observations, and study constraints into exam-oriented review
decisions. Objective: maximize the **expected number of eligible cards recalled at the exam
instant** under real limits on days, attempts, and time. It also supports inverse workload,
scenario comparison, optional new-card allocation, and rolling replanning.

Evaluation is a **four-policy comparison** (ADR-0029, FE DE ERRATAS 001): `NO_REVIEWS`,
`REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, and `FULLY_OPTIMIZED`. The primary decision metric is
**`Δ_optimizer = E_D − E_B`**, the incremental value of replacing ordinary FSRS selection, not
the value of studying instead of doing nothing. The first optimizer engine remains a **Monte
Carlo rolling-horizon policy optimizer**; it supplies Policy D.
**Detail:** [`docs/product/PROJECT_BRIEF.md`](docs/product/PROJECT_BRIEF.md).

## Integration targets (fixed)

- Application and data source: `D:\_Projects\fsrs_cards`, `master` @ `7673faf` (verified
  2026-11-23, ADR-0035). The advisory optimizer integration, advisory mode, explicit optimizer
  session, reset-safe review sequences (F-01), and sibling re-pin are committed
  (`exam_revision` retired, schema 50, Alembic `0052_optimizer_session_mode`). The app depends
  on `fsrs-exam-optimizer` and `fsrs-full>=0.4.1,<0.5`; its CI pins this library at `7373c40`.
  `37ba588`/`7ac9307`/`146c671`/`c3781ed` are historical; do not silently re-pin.
- Authoritative FSRS-6 engine: `D:\_Projects\Kuremo\fsrs-full`, `master` @ `5e3910e`
  (version 0.4.1). The dependency floor is `fsrs-full>=0.4.1,<0.5`; ADR-0031 records the
  re-pin from 0.4.0/`70d897e` and the seedable `fuzz_draw` it provides.
- `exam_revision` is out of scope and superseded. Never import, copy, or depend on it.
- Both siblings are **read-only**. Do not build against a generic or online FSRS-6.
**Detail:** ADR-0023 in [`docs/decisions/README.md`](docs/decisions/README.md).

## Status and authority

- **POLICY-01–04, GATE-1B, and SLICE-07A–18 are complete
  (2026-11-23):** all four policies and five comparisons are implemented; Policy D is bounded
  Monte Carlo; synthetic calibration, scenario comparison, an evaluated workload frontier, and
  future-only rolling replanning and versioned ledger persistence exist; new-card allocation
  is typed unsupported. **572 per-slice/property/statistical tests and 6 performance tests
  pass**; F-11 is closed, the Gate-1 25k workload measured 113.4 MiB and the GATE-1B
  four-policy one-rollout proxy measured 55.5 MiB peak Python allocation (five-rollout
  profile 61.7 MiB),
  JSON Schemas for all twelve JSON-emitting DTOs are active, `ExamScenario` has a full JSON
  round-trip, batch/interactive compute profiles are published, a clean wheel/sdist builds
  with `py.typed` and complete metadata, and the read-only Anki tooling covers an external
  behavior corpus: coverage, revlog import, and a labelled external calibration (ANKI-01/02,
  ADR-0036; 10,862 observations since 2025-01-01, 23,542 full history),
  the F-10 canonical observation
  ordering/reset-episode guardrail is enforced in calibration, and the ADR-0012 fuzz
  sensitivity preview is implemented (verified against `fsrs-full` 0.4.1);
  a clean GATE-1B run passed staggered 454.5 s (< 600), legacy 190.5 s (< 240), the
  one-rollout memory proxy at 55.5 MiB, and the five-rollout memory profile at 61.7 MiB,
  with policy numbers identical to earlier runs;
  ruff and mypy are clean.
  ADR-0018's deterministic work-unit budget and optional app-configured time guard are
  implemented with partial-result labels. CI runs the fast gate (ruff, mypy, non-performance
  tests); performance and GATE-1B remain explicit release checks. There
  is **no `fsrs_cards` real-data calibration**; a same-user Anki corpus yields a labelled
  external behavior calibration only (never personalized, no FSRS fitting). There is no live
  app mode (the app's read-only adapter,
  advisory mode, and explicit optimizer session are committed at `7673faf`; SLICE-11 is not
  started). **All previously open ADRs are now accepted; no decision
  remains open.** Deferred follow-ups (time admission, per-user
  calibration) are tracked in the roadmap. See
  [`docs/tasks/slices/`](docs/tasks/slices/README.md).
- **SLICE-00 interface verification is complete and re-verified (SLICE-00R, 2026-11-22)** at
  the historical pins `fsrs_cards@37ba588` and `fsrs-full@70d897e` (0.4.0); the engine was
  re-pinned to 0.4.1 on 2026-11-23 (ADR-0031) and the app pin was corrected to `7673faf`
  (ADR-0035; after ADR-0032's `146c671` and ADR-0033's `c3781ed`). See
  [`docs/tasks/slices/2026-11-22-SLICE-00-verification.md`](docs/tasks/slices/2026-11-22-SLICE-00-verification.md)
  and [`docs/tasks/slices/2026-11-22-SLICE-00R-reverification.md`](docs/tasks/slices/2026-11-22-SLICE-00R-reverification.md).
- The 22 Nov 2026 audit reports **READY WITH LIMITATIONS**: FSRS-6 state and detailed logs
  exist; pure transitions and RSD exist; the conditional grade model, all-attempt simulator,
  optimizer, and rolling controller do not. The audited SQLite file was **0 bytes**, so
  personal sample sizes and fitted distributions are **unverified**.
- Audit paths are *audit-reported*, not re-verified. Reconfirm against the checked-out
  siblings before relying on them.
- User decisions supersede incidental examples. Do not silently decide open product
  questions; isolate a default behind config and add an ADR if material.
**Detail:** [`docs/PROJECT-INITIALIZATION-REPORT.md`](docs/PROJECT-INITIALIZATION-REPORT.md),
[`docs/reference/audit-traceability.md`](docs/reference/audit-traceability.md).

## Non-negotiable rules

Full text, rationale, and links: [`docs/architecture/00_INVARIANTS.md`](docs/architecture/00_INVARIANTS.md).

1. Standalone package; stable versioned API; no app/ORM/UI imports.
2. No duplicate FSRS implementation; wrap `fsrs_core` through an adapter.
3. Read-only simulation; only actual user reviews are persisted.
4. Hard budgets count every attempted submission, including learning/relearning.
5. Calendar, blackouts, DST, and the exam instant are explicit and enforced.
6. Objective `E[Σ wᵢ·Rᵢ(T)]`; compare the four named policies — `NO_REVIEWS`,
   `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, `FULLY_OPTIMIZED` — under equal conditions; primary
   `E_D − E_B`; never conflate no-review with regular FSRS.
7. Future grades are uncertain modeled probabilities, not truth.
8. Count downstream learning/relearning consequences across full rollouts.
9. The application presents one active real card; the optimizer changes nothing until a
   rating is submitted.
10. Engines are swappable behind `ScheduleOptimizer`; orchestration never branches on class.
11. Results carry engine/model/seed/parameter/snapshot provenance; never claim global
    optimality.
12. Claims are conservative: separate estimation error, predictive spread, and model
    uncertainty.
13. No mandatory schema migration for v0.

## Public capabilities

`optimize_schedule` supports the greedy engine and the bounded `monte_carlo` engine;
`no_extra_reviews` is the `NO_REVIEWS` evaluator. `compare_policies`, `compare_scenarios`,
`find_minimum_workload`, and `rolling_replan` are implemented; `optimize_new_card_allocation`
returns typed unsupported. `compare_policies_fuzz_preview` is the separately labeled,
seed-reproducible ADR-0012 sensitivity path; the primary comparison stays unfuzzed.
`BATCH_COMPUTE_PROFILE` and `INTERACTIVE_COMPUTE_PROFILE` publish starting compute settings.
`rolling_replan` accepts a `ProgressLedger` and returns a
policy-aware `PolicyComparison` for the remaining horizon (ADR-0030).
`calibrate_grade_model` supports synthetic and labelled `source="external"` calibration
(ADR-0036); `source="real"` remains refused.
**Detail:** [`docs/architecture/02_CONTRACTS.md`](docs/architecture/02_CONTRACTS.md).

## Benchmark

25k cards, explicit exam instant 12 days out, 10 study days with the final two blacked out,
500 actual attempts/day, no new cards, equal weights, one shared grade model. Compare
`NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, `FULLY_OPTIMIZED`, plus lowest-RSD and
greedy heuristics where useful. Report all five differences; primary `E_D − E_B`.
**Status 2026-11-23:** GATE-1B passed with limitations — four policies, paired seeds, five
rollouts; `E_D − E_B = +391.83` on synthetic data. A clean release run passed the timing guards
(staggered 454.5 s, legacy 190.5 s). No policy-superiority claim is established beyond this
synthetic evidence; real-data validation remains.
**Detail:** [`docs/architecture/07_SCENARIOS_AND_EXAMPLES.md`](docs/architecture/07_SCENARIOS_AND_EXAMPLES.md),
[`docs/decisions/0029-four-policy-evaluation.md`](docs/decisions/0029-four-policy-evaluation.md).

## Where to look

| Topic | Document |
|---|---|
| Documentation index and full read order | [`docs/README.md`](docs/README.md) |
| Invariants, capabilities, gates, stop conditions | [`docs/architecture/00_INVARIANTS.md`](docs/architecture/00_INVARIANTS.md) |
| Boundaries, adapters, flows | [`docs/architecture/01_ARCHITECTURE.md`](docs/architecture/01_ARCHITECTURE.md) |
| Dependency topology and version policy | [`docs/architecture/11_DEPENDENCY_MAP.md`](docs/architecture/11_DEPENDENCY_MAP.md) |
| DTOs, validation, typed errors | [`docs/architecture/02_CONTRACTS.md`](docs/architecture/02_CONTRACTS.md) |
| Source mapping and data quality | [`docs/architecture/03_DATA_MAPPING.md`](docs/architecture/03_DATA_MAPPING.md) |
| FSRS transitions, behavior, cost | [`docs/architecture/04_BEHAVIOR_AND_MEMORY.md`](docs/architecture/04_BEHAVIOR_AND_MEMORY.md) |
| Simulation, search, replanning | [`docs/architecture/05_MONTE_CARLO_ENGINE.md`](docs/architecture/05_MONTE_CARLO_ENGINE.md) |
| Orchestration and objectives | [`docs/architecture/06_ORCHESTRATION_AND_OBJECTIVES.md`](docs/architecture/06_ORCHESTRATION_AND_OBJECTIVES.md) |
| Test criteria and gates | [`docs/testing.md`](docs/testing.md) |
| Integration and operations | [`docs/architecture/09_INTEGRATION_AND_OPERATIONS.md`](docs/architecture/09_INTEGRATION_AND_OPERATIONS.md) |
| Phases and deliverables | [`docs/architecture/10_IMPLEMENTATION_PLAN.md`](docs/architecture/10_IMPLEMENTATION_PLAN.md) |
| Decisions and open questions | [`docs/decisions/README.md`](docs/decisions/README.md) |
| Current slice and handoff | [`docs/tasks/slice-roadmap.md`](docs/tasks/slice-roadmap.md) |
| Sequential four-policy plan | [`docs/tasks/four-policy-implementation-plan.md`](docs/tasks/four-policy-implementation-plan.md) |
| App transition from `exam_revision` | [`docs/tasks/transition-plan.md`](docs/tasks/transition-plan.md) |
| Work ownership | [`docs/tasks/ownership.md`](docs/tasks/ownership.md) |
| Process authority | [`docs/SDLC-GOVERNANCE.md`](docs/SDLC-GOVERNANCE.md) |

## Commands

The package exists. CI (`.github/workflows/ci.yml`) runs the fast gate for lint, types, and
non-performance tests; performance and GATE-1B remain manual release checks. Run the full local
gate from this directory:

```powershell
uv sync
uv run ruff check .
uv run mypy src
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
uv run pytest tests/performance -m slow
uv run pytest tests/performance/test_four_policy_benchmark.py -m gate1b
```

`tests/statistical` exists (Monte Carlo metadata, pairing, calibration recovery). Report
commands exactly as run; do not claim unexecuted or future commands as passing.

## Workflow

- **Before edits:** inspect source, both sibling checkouts, tests, and ADRs; state which
  assumptions still hold; list the change and its acceptance criteria.
- **Per change:** smallest independently testable slice; tests first where practical; no
  unrelated refactors; keep app behavior unchanged behind an explicit opt-in.
- **After edits:** run targeted unit/parity/reproducibility tests, then integration; measure
  attempts and no-write guarantees; document commands, results, files, and gaps.
- **Context discipline:** filter large command output with `rg`/`head`/`tail`, read files with
  targeted offsets, and do not re-read files already in context; report the relevant excerpt,
  not the full log.
- **When uncertain:** label `[OPEN DECISION]` and present options.
- **When claiming:** distinguish `AUDIT REPORTED`, `VERIFIED CURRENT CODE`,
  `DESIGN DECISION`, `UNVERIFIED`.
- Full process: [`docs/SDLC-GOVERNANCE.md`](docs/SDLC-GOVERNANCE.md) §7 and §15.

## Gates and stop conditions

Acceptance gates: [`docs/testing.md`](docs/testing.md) and
[`docs/architecture/00_INVARIANTS.md`](docs/architecture/00_INVARIANTS.md) §5.

Stop and report if FSRS transitions cannot be reproduced; there is no safe read-only snapshot
path; a live integration would bypass authoritative review persistence; an essential DTO
field cannot be mapped; non-available days are not enforceable; or new-card candidates are
undefined.

## Change control

Accepted ADRs are historical; a correction is a new ADR. Update the slice roadmap at the end
of every slice and record evidence under `docs/tasks/slices/`. Keep `docs/README.md` and the
ADR index complete. This file is budgeted at 200 lines; reference material belongs in
`docs/`.
