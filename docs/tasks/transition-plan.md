---
title: "Transition plan — from exam_revision to fsrs-exam-optimizer"
summary: "Phased, gated path from the current app planner to the standalone optimizer, with owners, evidence, rollback, and exit criteria."
status: "Active"
date: "2026-11-22"
---

# Transition plan — from `exam_revision` to `fsrs-exam-optimizer`

This plan assumes the verified state of 2026-11-22:

- `fsrs_cards@37ba588`, `fsrs-full@70d897e` (0.4.0).
- The optimizer library has no implementation yet; SLICE-01 is ready for approval.
- The app's `modules/planning` still imports `exam_revision`.
- F-01 (reset/sequence) is open and blocks real-history fitting and live mode.
- The application database is 0 bytes, so real-data validation is not yet possible.

The rule for the whole transition: **the library becomes usable standalone before the app
depends on it; the app gains a read-only adapter before any behavior changes; the user sees a
shadow plan before an advisory plan; advisory before live.**

## Lockstep protocol

The app-side plan is [`transition-plan-app-side.md`](transition-plan-app-side.md). It is written
to be copied to `fsrs_cards/docs/tasks/transition-plan.md`; this repository remains the
authority for the optimizer contract, and the app repository remains the authority for its
adapter, persistence, and UI. Neither side advances a gate alone.

### Paired gates

| Gate | Optimizer artifact (this repo) | App artifact (`fsrs_cards`) | Both must show |
|---|---|---|---|
| L0 — Decisions | ADRs 0024/0025/0026/0028 accepted; package name fixed | App transition plan accepted; F-01 owner assigned; adapter path chosen | Same package name, same `fsrs-full` range |
| L1 — Library offline | SLICE-01–05 complete; contracts frozen; fixture published | Adapter work may start only after the DTOs are frozen | Parity + no-write evidence; app has not changed behavior |
| L2 — Adapter | Contract tests against the app fixture | `infrastructure/exam_optimizer/` builds snapshots and maps results, flag off | Adapter round-trip on the same fixture; zero writes |
| L3 — Shadow | Library commit pinned by the app | Shadow job + comparison report, no user-visible change | Same snapshot produces explainable plans |
| L4 — Preview | Rolling-replan contract verified | Advisory UI, one active card, real ledger, kill switch | Plan → review → replan end to end |
| L5 — Cutover | Release version and schema version recorded | `PlanningService` replaced; `exam_revision` removed | Full app suite green; rollback build exists |

### Paired commit ledger

Record every gate crossing in **both** repositories. The optimizer copy is authoritative for
the library side; the app copy is authoritative for the adapter side.

| Gate | Optimizer commit | App commit | `fsrs-full` commit | Evidence |
|---|---|---|---|---|
| L0 | | | `70d897e` (0.4.0) | ADRs, this plan |
| L1 | | — | `70d897e` (0.4.0) | SLICE-01–05 record |
| L2 | | | `70d897e` (0.4.0) | Adapter round-trip |
| L3 | | | | Shadow report |
| L4 | | | | Preview E2E |
| L5 | | | | Cutover + rollback drill |

### Contract change rule

- The public DTOs and schema version are owned by this repository. The app adapter may not
  invent fields or reinterpret statuses.
- A contract change is a paired slice: bump the library schema/version, update the app
  adapter, and update both sides' tests in the same gate. No unilateral change.
- The app may pin an exact optimizer commit during development; it must not depend on an
  unreleased branch in a release build.
- `fsrs-full` is pinned once per gate and must resolve to the same version in both
  environments. A sibling upgrade re-runs the optimizer parity suite before the app lockfile
  moves.

### Shared fixtures

- Synthetic snapshots and expected results are authored in this repository under
  `docs/contracts/` (or a future `fixtures/` directory) and versioned.
- The app copies the fixture it tests against and records the file hash in its slice record.
- The 25k-card benchmark fixture is synthetic. Never use real user data in either repository.

### Workstream boundary

- Optimizer workstream owns `src/`, `tests/`, `docs/architecture/`, `docs/decisions/`.
- App workstream owns `apps/api/src/fsrs_cards_api/infrastructure/exam_optimizer/`,
  `modules/planning/`, `infrastructure/planning/`, and the app manifest.
- Shared files (`CLAUDE.md`, CI workflows, lockfiles) go through the named integrator.
- A gate is not passed until both sides have recorded evidence. If one side is blocked, the
  other stops at the previous gate rather than jumping ahead.

## Phase 0 — Decisions and prerequisites

| Item | Decision needed | Recommended default |
|---|---|---|
| Package name/version | Distribution and import name | `fsrs-exam-optimizer` / `fsrs_exam_optimizer`, `0.1.0` |
| `fsrs-full` range | Compatibility window | `>=0.4.0,<0.5`; exact pin in release |
| Adapter location | App module vs separate package | `fsrs_cards/apps/api/src/fsrs_cards_api/infrastructure/exam_optimizer/` |
| Plan persistence | Reuse `revision_*` vs new tables | Reuse behind an app adapter; new schema only with an app ADR |
| F-01 | Fix or explicitly accept | Fix sequence monotonicity before any real-history fit |
| Test data | Populated library copy | A read-only copy or synthetic fixture; never the live DB |

**Gate 0:** ADRs 0024, 0025, 0026, 0028 accepted; package name chosen; F-01 owner assigned.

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

This can start once the public DTOs are frozen by SLICE-01, in parallel with SLICE-02–05.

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

Run the optimizer beside `exam_revision`, with no user-visible change.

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

**Gate 4:** plan → next card → real review → replan works end to end; normal modes are
unchanged when the flag is off; no stale card is offered; the global budget is enforced.

## Phase 5 — Live cutover

1. Replace `PlanningService`'s `exam_revision` planner with the optimizer adapter.
2. Keep app-owned plan persistence; map `ScheduleResult` into the existing plan view or the
   app's chosen new schema.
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
| F-01 fix | 0 | `fsrs_cards` content/review adapter + tests |
| CI/pins | 1–5 | both repositories' manifests and workflows |

Do not let the library workstream edit app files, and do not let the app workstream change the
library's contracts. Use the ownership register.

## Immediate next actions

1. Approve SLICE-01 and accept ADRs 0024, 0025, 0026, 0028.
2. Create the library `pyproject.toml` with `fsrs-full>=0.4.0,<0.5`.
3. Implement DTOs, ports, and the FSRS adapter; run parity against 0.4.0.
4. Implement the no-review evaluator and greedy baseline.
5. In parallel, add the app adapter behind a flag; do not change the review path.
6. Fix or characterize F-01 before any real-history behavior fit.
7. Build a synthetic 25k snapshot fixture shared by both repositories.
8. Start shadow mode only after Gates 1 and 2 pass.

## What not to do

- Do not start with the app's live review path or UI.
- Do not remove `exam_revision` before shadow and advisory gates pass.
- Do not create a second `RustFsrsEngine`.
- Do not train behavior models on the empty or reset-affected history.
- Do not let the optimizer import app modules, SQLAlchemy, or `exam_revision`.
- Do not claim recall gains from simulation alone.
