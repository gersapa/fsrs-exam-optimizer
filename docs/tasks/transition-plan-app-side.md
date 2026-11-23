---
title: "App-side transition plan — fsrs_cards"
summary: "Companion to the optimizer transition plan; copy to fsrs_cards/docs/tasks/transition-plan.md and execute in lockstep."
status: "Draft for the app repository"
date: "2026-11-22"
---

# App-side transition plan — `fsrs_cards`

**Copy destination:** `fsrs_cards/docs/tasks/transition-plan.md`.

This is the application half of the transition. The optimizer half is
[`transition-plan.md`](transition-plan.md) in this repository. Execute them in lockstep; neither
side passes a gate alone.

## Current app state (verified 2026-11-22)

- `fsrs_cards@37ba588`, `fsrs-full@70d897e` (0.4.0), `exam_revision@66997e7`.
- `apps/api/pyproject.toml` depends on `fsrs-full>=0.4.0` and `exam-revision`.
- `modules/planning/service.py` imports `exam_revision`; `infrastructure/planning/*` and
  `shared/errors.py` also import it.
- Plan persistence uses `revision_*` tables.
- F-01: `reset_card` sets `reps=0` while retaining logs; the next review can collide on
  `UNIQUE(user_id, card_id, sequence)`. The new canonical order is
  `(review_time, sequence, log_id)`.
- The application database is 0 bytes; real-data validation is not yet possible.

## Transition slices

### T0 — Decisions and safety

- Accept the dependency topology (ADR-0028 in the optimizer repo).
- Record an app ADR for: adapter location, feature-flag modes, plan persistence (reuse
  `revision_*` or new tables), and the F-01 sequence policy.
- Fix or explicitly accept F-01. Recommended fix: make `sequence` monotonic per card
  (for example `max(sequence)+1`) and update the undo "latest" check to compare against the
  maximum sequence, not `card.reps`. Add a reset-then-review regression test.
- Define the flag: `exam_optimizer.mode = off | shadow | preview | live` (default `off`).
- Create a synthetic 25k fixture and record its hash.

**Exit:** ADRs accepted; F-01 test exists; flag defined; fixture shared with the optimizer
repo.

### T1 — Dependency and adapter skeleton

- Add to `apps/api/pyproject.toml`:
  - `fsrs-exam-optimizer` (editable path during development; exact pin for release).
  - Narrow `fsrs-full` to the optimizer's range, `>=0.4.0,<0.5`.
- Create `apps/api/src/fsrs_cards_api/infrastructure/exam_optimizer/`:
  - `snapshot.py` — DB rows → neutral DTOs.
  - `result.py` — `ScheduleResult` → app plan view.
  - `factory.py` — builds the optimizer with the app's shared `PyFsrsEngine`.
  - `__init__.py` — the only public adapter surface.
- Add an architecture test: `fsrs_exam_optimizer` may be imported only from this package and
  the composition root.
- No behavior change; the flag stays `off`.

**Exit:** `uv sync` resolves one `fsrs-full`; the app suite passes; the boundary test passes.

### T2 — Read-only snapshot builder

- Read `cards`, `presets`, `user_settings`, `browser_cards`, `card_suspensions`,
  `card_burials`, and `review_logs`.
- Resolve effective retention: card → deck/group → preset; carry the source.
- Order logs by `(review_time, sequence, log_id)`; segment at reset boundaries.
- Build a snapshot fingerprint from card/preset/settings revisions, scope, calendar, and log
  watermark.
- Never send card text or note content.

**Exit:** a synthetic DB produces a valid snapshot; a no-write test proves the DB and input
rows are unchanged; reset-affected cards are flagged.

### T3 — Result mapping and persistence

- Map `ScheduleResult` to the app plan view. Prefer reusing `revision_*` tables behind the
  adapter; a new schema needs an app ADR and a migration.
- Persist provenance: optimizer version, engine id, `fsrs-full` version, parameter hash,
  snapshot fingerprint, seed.
- Store the plan as advisory; do not schedule or submit anything.

**Exit:** round-trip test: snapshot → result → stored plan → read back; no review is written.

### T4 — Shadow mode

- A background job computes a plan when `mode=shadow`; nothing is shown or scheduled.
- Compare against `exam_revision`: selected cards, deck coverage, expected recall, attempts,
  runtime, warnings.
- Record F-01-affected cards separately.
- Write a comparison report under the app's diagnostics, not the user's plan.

**Exit:** shadow runs on the synthetic fixture without errors or writes; the comparison is
explainable; the flag can be turned off with no residue.

### T5 — Advisory preview

- `mode=preview` shows the plan as a recommendation.
- Real reviews still go through `ReviewSubmissionService`; the app maintains the actual
  attempt/time ledger.
- After each real rating, call `rolling_replan`; discard stale actions.
- One active card at a time; a kill switch returns to normal due scheduling.

**Exit:** plan → next card → real review → replan works; normal modes are unchanged when the
flag is off; no stale card is offered; the global budget is enforced.

### T6 — Cutover and removal

- Replace `PlanningService`'s `exam_revision` planner with the optimizer adapter.
- Remove `exam-revision` from `apps/api/pyproject.toml` and `[tool.uv.sources]`.
- Remove `exam_revision` imports from `modules/planning/*`, `infrastructure/planning/*`,
  `shared/errors.py`, and `modules/health/api.py`.
- Run the full backend suite, migration round-trip, and restore drill.
- Keep a rollback build with the old planner until the gate is accepted.

**Exit:** no `exam_revision` dependency; all review modes pass; plans persist and replan; a
rollback build exists.

## Lockstep gates

| Gate | Optimizer side | App side | Evidence |
|---|---|---|---|
| L0 | ADRs accepted; package name fixed | T0 complete; F-01 owned | Both plans accepted |
| L1 | SLICE-01–05 complete; DTOs frozen | T1 may start only after freeze | Parity + no-write |
| L2 | Contract tests pass | T1–T3 complete, flag off | Adapter round-trip |
| L3 | Library commit pinned | T4 shadow report | Explainable comparison |
| L4 | Rolling-replan contract verified | T5 preview E2E | Plan → review → replan |
| L5 | Release version recorded | T6 cutover | Full suite + rollback |

Record each crossing in the paired commit ledger in both repositories. A contract change is a
paired slice; neither side reinterprets the other's fields.

## Commands

```powershell
cd D:\_Projects\fsrs_cards\apps\api
uv sync
uv run ruff check .
uv run mypy src
uv run pytest tests/unit tests/integration -q
```

The full PR gate remains `pnpm ci:backend` per the app's governance.

## Rollback

- Keep `exam_revision` installed until L4 passes.
- Feature flag default `off`; shadow and preview are additive.
- No destructive schema change before a backup/restore drill.
- Optimizer failure must not disable ordinary review.
- A stale plan is discarded, never executed.

## What not to do

- Do not change the review path or daily claims to make the optimizer work.
- Do not let the optimizer write to the DB or submit reviews.
- Do not create a second `RustFsrsEngine`.
- Do not remove `exam_revision` before shadow and preview pass.
- Do not train behavior models on the empty or reset-affected history.
- Do not claim recall gains from simulation alone.
