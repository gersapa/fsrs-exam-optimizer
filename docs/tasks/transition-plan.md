---
title: "Transition plan — from exam_revision to fsrs-exam-optimizer"
summary: "Phased, gated path from the current app planner to the standalone optimizer, with owners, evidence, rollback, and exit criteria."
status: "Active"
date: "2026-11-22"
---

# Transition plan — from `exam_revision` to `fsrs-exam-optimizer`

This plan assumes the verified state of 2026-11-23:

- `fsrs_cards@6466cd1` is the app `master` (source pin `7673faf`, ADR-0035; optimizer ref
  `c4eb449`, ADR-0038; historically `37ba588`/`7ac9307`/`146c671`/`c3781ed`/`7373c40`),
  with `exam_revision` and `modules/planning` retired and the advisory integration, advisory
  mode, explicit optimizer session, and reset-safe review sequences committed (APP-PIN-01D).
  `fsrs-full@5e3910e` (0.4.1; re-pinned 2026-11-23, ADR-0031).
- The optimizer library implements SLICE-01–18: package, contracts, adapter, all four policies,
  bounded Monte Carlo, orchestration, rolling replanning, compute budgets/profiles, full
  DTO schemas and scenario round-trip, and the fuzz sensitivity preview.
- The app has the read-only adapter, advisory plan store, manual rolling replan, and staleness
  committed; live/plan-aware queue mode (SLICE-11) is not started.
- F-01 (reset/sequence) is resolved app-side at `c3781ed` (app ADR 0180); the active app
  database is populated and reset-safe (APP-DATA-01), and SLICE-07B real per-user calibration
  is complete (ADR-0037).
- Correction (APP-DATA-01): the active backend database is `apps/api/data/library.sqlite`
  (populated); the empty file previously cited was the root-level `data/library.sqlite`
  default. Real-data calibration is now implemented and has run read-only.

The rule for the whole transition: **the library becomes usable standalone before the app
depends on it; the app gains a read-only adapter before any behavior changes; the user sees a
shadow plan before an advisory plan; advisory before live.**

## Amendment — FE DE ERRATAS 001 (ADR-0029)

The comparison framework is now four policies: `NO_REVIEWS`, `REGULAR_FSRS`,
`FSRS_PLUS_OPTIMIZED`, `FULLY_OPTIMIZED`. The primary metric is `E_D − E_B`. The original
Gate 1 (A vs greedy D) remains valid for what it tested but is **insufficient** for policy
claims; `GATE-1B` is added. The library workstream inserts POLICY-01..04 before Monte Carlo
comparison. No application behavior changes.

## Phase 0 — Decisions and prerequisites

| Item | Decision needed | Recommended default |
|---|---|---|
| Package name/version | Distribution and import name | `fsrs-exam-optimizer` / `fsrs_exam_optimizer`, `0.1.0` |
| `fsrs-full` range | Compatibility window | `>=0.4.1,<0.5`; exact pin in release |
| Adapter location | App module vs separate package | `fsrs_cards/apps/api/src/fsrs_cards_api/infrastructure/exam_optimizer/` |
| Plan persistence | Reuse `revision_*` vs new tables | Reuse behind an app adapter; new schema only with an app ADR |
| F-01 | **Resolved app-side** at `c3781ed` (app ADR 0180) | Keep the library's reset-episode guardrails for historical data |
| Test data | Populated library copy | A read-only copy or synthetic fixture; never the live DB |

**Gate 0:** ADRs 0024, 0025, 0026, 0028 accepted; package name chosen; F-01 owner assigned.

**Status 2026-11-22: PASSED.** ADR-0021/0024/0025/0026 accepted; ADR-0027/0028 already
accepted. Package `fsrs-exam-optimizer` / `fsrs_exam_optimizer` `0.1.0`, `fsrs-full`
`>=0.4.1,<0.5`. F-01 assigned to the app workstream for a fix in `fsrs_cards`. Evidence:
[`slices/2026-11-22-TRANSITION-P0-gate0.md`](slices/2026-11-22-TRANSITION-P0-gate0.md).

## Phase 1 — Build the library offline (SLICE-01–05)

No app changes. Work from synthetic fixtures and the `fsrs-full` parity corpus.

| Slice | Deliverable | Gate |
|---|---|---|
| SLICE-01 | Package skeleton, DTOs, ports, typed errors, FSRS adapter, no-review evaluator, greedy baseline | Parity, no-write, deterministic output, feasible plans |
| SLICE-02 | Parity hardening for all states/ratings, calendar/DST, empty steps, max interval | Exact transition and retrievability match vs 0.4.0 |
| SLICE-03 | Snapshot contract and no-write integration | Immutable inputs; zero persistence |
| SLICE-04 | Baseline result with provenance and ADR-0026 terminal rule | `ΣR` matches app RSD for REVIEW cards |
| SLICE-05 | Greedy budget accounting (learning/relearning included) | No day exceeds any cap; blackouts respected |

**Gate 1:** the 25k/10-day benchmark runs offline; results carry engine version, seed,
parameter hash, and snapshot fingerprint; no writes.

**Status 2026-11-22: SLICE-01–06 complete; Gate 1 passed for A vs greedy D; GATE-1B open.**
Package, contracts, FSRS adapter, no-review evaluator, greedy Policy-D prototype, hardened
parity, a canonical snapshot/zero-write path, a provenance-bearing baseline, episode-aware
budgets, and a policy-driven stochastic simulator exist with 344 passing tests. Under ADR-0029
the four-policy framework and GATE-1B are required before any cross-policy claim. Phase 2 (the
app read-only adapter) may start in parallel with POLICY-01. SLICE-07 calibration waits for
reset-safe history. Evidence: [`slices/`](slices/README.md).

## Phase 1b — Four-policy framework (ADR-0029)

Execution detail: [`four-policy-implementation-plan.md`](four-policy-implementation-plan.md).

| Slice | Deliverable | Gate |
|---|---|---|
| POLICY-01 | Policy IDs, `PolicyComparison`, five deltas, aliases, facade shell | Contract tests; no policy claims |
| POLICY-02 | `REGULAR_FSRS` due/backlog adapter with global caps; rules verified or deviations documented | B feasible and reproducible |
| POLICY-03 | `FSRS_PLUS_OPTIMIZED` residual-capacity composition | Mandatory B reviews never displaced |
| POLICY-04 | `FULLY_OPTIMIZED` greedy adapter + end-to-end `compare_policies` | All four same snapshot; five deltas |
| GATE-1B | 25k/10-day four-policy benchmark, paired seeds, uncertainty | Capacity allowed/used reported; D may lose |

**Status 2026-11-23:** POLICY-01..04, GATE-1B, SLICE-07A–18 complete. All four policies and
five comparisons are implemented; Policy D is bounded Monte Carlo; synthetic calibration,
scenario comparison, an evaluated workload frontier, and future-only rolling replanning exist.
The app read-only adapter, advisory mode, and explicit optimizer session are committed at
`7673faf` (ADR-0035). Real calibration and app-side live/plan-aware queue mode remain.

Commands (once the package exists):

```powershell
cd D:\_Projects\fsrs-exam-optimizer
uv sync
uv run ruff check .
uv run mypy src
uv run pytest tests/unit tests/contract -q
uv run pytest tests/parity -q
```

## Phase 2 — App read-only adapter (feature-flagged)

**Status 2026-11-23:** the advisory integration, advisory mode, explicit optimizer session, and
reset-safe review sequences are committed at `7673faf` (ADR-0035); 25 targeted app tests pass.
Live mode remains gated on the app-side SLICE-11 work and its budget/session implementation;
ADR-0013/0014 are accepted, so this is implementation sequencing, not an open decision.

This can start once the public DTOs are frozen by SLICE-01.

1. Add the optimizer as an editable dependency in `apps/api/pyproject.toml`:
   `fsrs-exam-optimizer = { path = "../../../fsrs-exam-optimizer", editable = true }`.
2. Create `infrastructure/exam_optimizer/` with:
   - `snapshot.py` — reads `cards`, `presets`, `user_settings`, `browser_cards`,
     `card_suspensions`, `card_burials`, and review logs; builds neutral DTOs.
   - `result.py` — maps `ScheduleResult` to the app's plan view.
   - `factory.py` — injects the app's existing `PyFsrsEngine` and the snapshot adapter.
3. Add an architecture test: `fsrs_exam_optimizer` may be imported only from
   `infrastructure/exam_optimizer/` and the composition root.
4. Do **not** touch `ReviewSubmissionService`, the review route, or the existing planner.

**Gate 2:** an adapter round-trip test on a synthetic SQLite library produces a valid
snapshot and a result; the app's test suite passes unchanged; zero writes.

## Phase 3 — Shadow mode

Run the optimizer beside ordinary scheduling, with no user-visible change. The old
`exam_revision` planner is already retired, so shadow results are compared against the app's
normal FSRS due order and the disabled Exam mode.

- A feature flag, default off.
- On demand, build a snapshot and compute a plan in an app-managed job.
- Store the shadow result as diagnostics only; never schedule it.
- Compare: card coverage, selected decks, expected recall, attempt counts, runtime, warnings.
- Record F-01-affected cards separately; do not fit behavior models on post-reset history.

**Gate 3:** shadow runs on a real (or realistic) snapshot without errors or writes; a
comparison report exists; the difference is explainable and within the declared model
uncertainty. If no populated data exists, use a synthetic 25k fixture and label it.

## Phase 4 — Advisory preview (opt-in)

- Show the plan as a recommendation; the user still reviews through the normal service.
- One active card at a time; the app maintains the real attempt/time ledger.
- After each real rating, call `rolling_replan`; discard stale actions.
- A kill switch returns to normal due scheduling without data loss.
- ADR-0013 remains open: the proposed first mode is advisory with an app-owned ledger, not a new
  optimizer session.

**Gate 4:** plan → next card → real review → replan works end to end; normal modes are
unchanged when the flag is off; no stale card is offered; the global budget is enforced.

## Phase 5 — Live cutover

1. Replace `PlanningService`'s `exam_revision` planner with the optimizer adapter.
2. Keep app-owned plan persistence; map the selected policy's `PolicyResult.daily_schedule`
   from `PolicyComparison` (ADR-0030) into the existing plan view or the app's chosen new schema.
3. Remove `exam-revision` from `apps/api/pyproject.toml` and `[tool.uv.sources]`.
4. Remove `exam_revision` imports from `modules/planning/*`, `infrastructure/planning/*`,
   `shared/errors.py`, and `modules/health/api.py`.
5. Run the full backend suite, migration round-trip, and a restore drill.

**Gate 5:** the app runs with no `exam_revision` dependency; all existing review modes pass;
the optimizer's plans are persisted and replanned; a rollback build is available.

## Phase 6 — Cleanup and evidence

- Decide the fate of `revision_*` tables (keep with a mapping, or migrate with an app ADR).
- Remove dead flags and shadow diagnostics, or keep them behind an explicit debug mode.
- Update the app's architecture docs, testing docs, and initialization report.
- Record the released optimizer version, `fsrs-full` version, and commits.

## Rollback and safety

- Keep `exam_revision` installed and the old planner reachable until Gate 4 passes.
- Feature flags at every phase; default off.
- No destructive schema change before a backup/restore drill.
- Optimizer failure must never disable ordinary review.
- A stale plan is discarded, never executed.
- Never let the optimizer write to the app database.

## Parallel workstream map

| Workstream | Phase | Owned paths |
|---|---|---|
| Library core | 1 | `fsrs-exam-optimizer/src/`, `tests/` |
| App adapter | 2 | `fsrs_cards/apps/api/src/fsrs_cards_api/infrastructure/exam_optimizer/` |
| App planning migration | 3–5 | `fsrs_cards/apps/api/src/fsrs_cards_api/modules/planning/`, `infrastructure/planning/` |
| F-01 fix | **Complete** | `fsrs_cards@c3781ed` content/review adapter + regression tests |
| CI/pins | 1–5 | both repositories' manifests and workflows |

Do not let the library workstream edit app files, and do not let the app workstream change the
library's contracts. Use the ownership register.

## Immediate next actions

1. ~~Approve SLICE-01 and accept ADRs 0024, 0025, 0026, 0028.~~ Done at Gate 0 (2026-11-22);
   ADR-0021 accepted with the package identity.
2. ~~Create the library package, DTOs, ports, FSRS adapter, no-review evaluator, greedy
   baseline, simulator.~~ Done through SLICE-06.
3. ~~Accept FE DE ERRATAS 001 / ADR-0029 and reconcile docs/plan (this amendment).~~ Done
   2026-11-22; ADR-0029 is accepted and the four policies are implemented.
4. ~~Implement POLICY-01..04: policy IDs, comparison DTOs and deltas, `REGULAR_FSRS`,
   `FSRS_PLUS_OPTIMIZED`, `FULLY_OPTIMIZED` greedy adapter, `compare_policies`.~~ Done
   2026-11-23.
5. ~~Run GATE-1B four-policy benchmark; no cross-policy claim before it.~~ Passed with
   limitations (2026-11-23); synthetic evidence only.
6. ~~In parallel, add the app adapter behind a flag; do not change the review path.~~ Done at
   `c3781ed`; APP-PIN-01A/01B re-verified it and APP-PIN-01C/01D corrected the pin (ADR-0033).
7. ~~Fix or characterize F-01 before any real-history behavior fit.~~ **Resolved app-side** at
   `c3781ed` (app ADR 0180); the active profile is populated and reset-safe (APP-DATA-01), so
   SLICE-07B is unblocked.
8. ~~Build a synthetic 25k snapshot fixture shared by both repositories.~~ The 25k benchmark
   fixture exists in this repository; the app-side share remains app-owned.
9. Start shadow mode only after Gate 2 and GATE-1B pass. **Ready technically** (Gate 2 is
   satisfied in substance and the app pin is corrected under ADR-0033); requires an app
   workstream and a feature flag.
10. ~~Resolve the open ADRs (0012–0022) one at a time.~~ **Complete:** all decisions are
    accepted and recorded in the ADR register; deferred capability work is tracked in the
    roadmap.

## What not to do

- Do not start with the app's live review path or UI.
- Do not remove `exam_revision` before shadow and advisory gates pass.
- Do not create a second `RustFsrsEngine`.
- Do not train behavior models on the empty or reset-affected history.
- Do not let the optimizer import app modules, SQLAlchemy, or `exam_revision`.
- Do not claim recall gains from simulation alone.
- Do not conflate `NO_REVIEWS` with `REGULAR_FSRS`, or report `E_D − E_A` as the optimizer's
  incremental value; the primary metric is `E_D − E_B`.
- Do not let `FSRS_PLUS_OPTIMIZED` displace mandatory regular reviews in its default form.
- Do not label a due-order heuristic as an exact `REGULAR_FSRS` reproduction without verifying
  its selection rules against the application.
