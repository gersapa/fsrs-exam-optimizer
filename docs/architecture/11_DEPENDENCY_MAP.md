---
title: "11 — Dependency map and package boundaries"
summary: "Canonical relationship between fsrs_cards, fsrs-exam-optimizer, fsrs-full, and the superseded exam_revision; version, import, packaging, and CI rules."
status: "Active"
date: "2026-11-22"
---

# 11 — Dependency map and package boundaries

This document is the authority for how the three repositories relate. It supersedes the
one-way chain shown in earlier drafts. The relationship is a **diamond**, not a chain.

## 1. Canonical topology

```text
                    ┌──────────────────────────────┐
                    │  fsrs_cards (fsrs-cards-api) │
                    │  DB, review service, UI,     │
                    │  snapshot adapter, plan      │
                    │  persistence, composition    │
                    └───────┬──────────────┬───────┘
                            │              │
          imports the       │              │  imports fsrs_core
          optimizer API     │              │  directly (scheduling,
                            ▼              │  RSD, forecast)
              ┌────────────────────────┐   │
              │ fsrs-exam-optimizer    │   │
              │ planning, simulation,  │   │
              │ policy search, DTOs    │   │
              └───────────┬────────────┘   │
                          │                │
                          │ imports        │
                          ▼                ▼
                    ┌──────────────────────────────┐
                    │  fsrs-full  (fsrs_core)      │
                    │  FSRS-6 domain, ports,       │
                    │  Rust native engine,         │
                    │  simulation, planning math   │
                    └──────────────────────────────┘

  exam_revision ──✕──► retired; replaced by fsrs-exam-optimizer
```

```mermaid
flowchart LR
  APP[fsrs_cards<br/>fsrs-cards-api] --> OPT[fsrs-exam-optimizer]
  APP --> CORE[fsrs-full<br/>fsrs_core]
  OPT --> CORE
  OLD[exam_revision] -. superseded .-> OPT
```

## 2. Layer responsibilities

| Layer | Package | Owns | Must not own |
|---|---|---|---|
| 2 — Application | `fsrs-cards-api` (`fsrs_cards_api`) | DB schema, migrations, ORM, review submission, RSD, UI/API, app-owned adapters, plan persistence, composition root | FSRS formulas, policy search |
| 1 — Optimizer | `fsrs-exam-optimizer` (`fsrs_exam_optimizer`) | Neutral DTOs, ports, simulation, objective, policy search, orchestration | DB, ORM, HTTP, UI, app plan tables, writes |
| 0 — Engine | `fsrs-full` (`fsrs_core`) | FSRS-6 transitions, state machine, parameters, study calendar, pure ports, simulation profile, planning math | Application policy, optimization policy |

`exam_revision` is **retired**. It is not a dependency of any layer after the integration is
complete; until then, only the application's existing planning module may reference it.

## 3. Dependency direction rules

Allowed edges:

1. `fsrs-cards-api → fsrs-exam-optimizer` — the app imports the optimizer's public facade and
   DTOs.
2. `fsrs-cards-api → fsrs_core` — the app already uses the engine for review submission, RSD,
   simulation, and calendar behavior. This edge remains.
3. `fsrs-exam-optimizer → fsrs_core` — the optimizer uses the authoritative engine through
   adapters.

Forbidden edges:

- `fsrs-exam-optimizer → fsrs_cards_api` or any app module.
- `fsrs-exam-optimizer → exam_revision`.
- `fsrs-exam-optimizer → SQLAlchemy`, `fastapi`, `alembic`, or desktop/UI packages.
- `fsrs_core → fsrs-exam-optimizer` or `fsrs_core → fsrs_cards_api` (the engine is upstream).
- Any reverse edge from a lower layer to a higher layer.

## 4. The shared `fsrs-full` diamond

Both the application and the optimizer depend on `fsrs-full`. This is intentional:

- The application needs the engine for real review submission, RSD, and its existing
  simulation service.
- The optimizer needs the same engine for parity and transitions.
- Duplicating the engine is forbidden (INV-2).

Consequences:

- **One distribution per environment.** `fsrs-full` ships a compiled extension
  (`fsrs_core._native`). Never install two versions side by side. Use one resolved version in
  the app environment; in development use the editable path source for both consumers.
- **One engine instance per process is preferred.** `RustFsrsEngine` caches native handles by
  `SchedulerConfig` (0.4.1). The application composition root should create one engine and
  inject it into both its own services and the optimizer adapter. Do not create a second
  engine solely for optimization.
- **Version alignment is a gate.** The optimizer must declare a compatible `fsrs-full` range;
  the application lockfile must resolve to a version inside that range. A sibling upgrade
  requires re-running the optimizer's parity suite.
- **Provenance.** Results record the `fsrs-full` version and the `fsrs_core` commit alongside
  the parameter hash and snapshot fingerprint.

## 5. Package and version policy

| Package | Import name | Python | Runtime dependency |
|---|---|---|---|
| `fsrs-full` | `fsrs_core` | `>=3.11` | `tzdata` (native extension bundled) |
| `fsrs-exam-optimizer` | `fsrs_exam_optimizer` | `>=3.11` | `fsrs-full>=0.4.1,<0.5` |
| `fsrs-cards-api` | `fsrs_cards_api` | `>=3.11` | `fsrs-full>=0.4.1,<0.5`, `fsrs-exam-optimizer` |

Rules:

- The optimizer declares a **bounded** `fsrs-full` range (`>=0.4.1,<0.5`). The app must
  resolve inside the same range when it adopts the fuzz preview; narrow its lower bound from
  `>=0.4.0` so a 0.4.0 lock cannot silently disable the capability.
- Development uses editable path sources:
  - from `fsrs_cards/apps/api`: `../../../Kuremo/fsrs-full`
  - from `fsrs-exam-optimizer`: `../Kuremo/fsrs-full`
  - from `fsrs_cards/apps/api` to the optimizer: `../../../fsrs-exam-optimizer` (or a
    workspace-local path once the package exists).
- Release builds pin exact versions and record the commits in the initialization report.
- The optimizer must not vendor, fork, or bundle `fsrs-full`.

## 6. Import allowlist for the optimizer

Allowed from `fsrs_core`:

- `domain.card`, `domain.config`, `domain.preset`, `domain.settings`, `domain.dto`,
  `domain.review_log`, `domain.overrides`, `domain.simulation`
- `kernel.*` (`enums`, `errors`, `ids`, `study_calendar`, `study_day`, `clock`, `defaults`)
- `ports.scheduler_engine`, `ports.planning`, `ports.simulation`
- `application.elapsed`, `application.effective_config`, `application.due_policy`
- `adapters.fsrs.engine`, `adapters.fsrs.simulation` (default adapters only)

Forbidden from `fsrs_core`:

- `adapters.memory` (persistence), `application.review_service` (writes),
  `application.optimizer_service` (parameter fitting is not needed for v0), `cli.*`.

The public optimizer facade accepts neutral DTOs. `fsrs_core` types stay inside the default
adapter; they must not appear in the public API signatures. This preserves replaceability.

## 7. Composition and injection

The application is the composition root:

```text
fsrs_cards composition
  ├── create one RustFsrsEngine (fsrs_core)
  ├── create app services (reviews, RSD, simulation)
  ├── create the snapshot adapter (ORM → neutral DTOs)
  ├── create the optimizer with the engine injected as MemoryModel/PlanningMath
  └── create the plan persistence adapter (app-owned tables)
```

The optimizer provides a default `fsrs_core` adapter for standalone use and tests, but accepts
an injected `MemoryModel` and `PlanningMath`. The app should inject its shared engine.

The optimizer never receives ORM objects, sessions, or repositories. The app adapter builds
immutable DTOs and maps results back.

## 8. Runtime data flow

```text
app DB ──read-only──► app snapshot adapter ──► MemorySnapshot + ExamScenario
                                                   │
                                                   ▼
                                      fsrs-exam-optimizer
                                      (simulation + policy search)
                                                   │
                                                   ▼
                                            ScheduleResult
                                                   │
                     ┌─────────────────────────────┴──────────────┐
                     ▼                                            ▼
            app plan persistence                       app presentation (one card)
                     │                                            │
                     └────────────► real review submission ◄──────┘
                                          │
                                          ▼
                                    app DB (authoritative)
                                          │
                                          └──► refreshed snapshot → rolling_replan
```

The optimizer never writes, never submits, and never schedules a real card. The app owns the
progress ledger and plan staleness.

## 9. Build and packaging

- `fsrs-exam-optimizer` is a pure-Python wheel that depends on `fsrs-full`.
- The desktop frozen backend must collect `fsrs_exam_optimizer` in addition to `fsrs_core`;
  the `fsrs_core._native` extension is included once through the `fsrs-full` dependency.
- Do not build a second native extension or a separate copy of `fsrs_core`.
- The hosted image installs both packages from the same lockfile.

## 10. Testing and CI matrix

| Suite | Installs | Must prove |
|---|---|---|
| Optimizer unit/contract | optimizer + pinned `fsrs-full` | DTO validation, typed errors, two engines |
| Optimizer parity | optimizer + pinned `fsrs-full` | transitions and retrievability match `fsrs_core` |
| Optimizer statistical | optimizer + pinned `fsrs-full` | calibration and paired policy comparisons |
| App integration | app + optimizer + pinned `fsrs-full` | adapter round-trip, no writes, plan mapping |
| App regression | app + optimizer + pinned `fsrs-full` | normal review modes unchanged when optimization is off |

CI pins all three commits. An import-boundary test in the optimizer rejects app, ORM, HTTP, and
`exam_revision` imports. An app architecture test restricts optimizer imports to the adapter
and composition modules.

## 11. Migration from `exam_revision`

The application currently imports `exam_revision` in:

- `modules/planning/service.py`, `schemas.py`, `api.py`
- `infrastructure/planning/reader.py`, `repositories.py`, `serialization.py`
- `shared/errors.py`, `modules/health/api.py`

Replacement plan (app-owned work, not this library):

1. Add an app adapter `infrastructure/exam_optimizer/` that maps DB rows to neutral DTOs and
   `ScheduleResult` to the app's plan view.
2. Replace `PlanningService`'s planner with the optimizer facade; keep the existing
   `revision_*` tables or introduce new ones behind an app ADR.
3. Remove `exam-revision` from `apps/api/pyproject.toml` and the editable source.
4. Remove `exam_revision` imports and the health/version check.
5. Add an integration test: plan → next card → real review → replan, with normal modes
   unchanged when optimization is off.

Do not make the optimizer depend on `exam_revision` at any point.

## 12. Dependency decisions

| Decision | Chosen |
|---|---|
| Optimizer adapter location | App module `infrastructure/exam_optimizer/` (committed app-side) |
| `fsrs-full` range | `>=0.4.1,<0.5`; exact pin in release (ADR-0031) |
| Engine injection | Shared app engine; default adapter for standalone |
| Plan tables | App-owned; the library is not coupled to either schema |
| Public DTO types | Neutral only; no `fsrs_core` types cross the public API |

## 13. Verification basis

This map was derived from the checked-out repositories on 2026-11-22 and updated 2026-11-23:

- `fsrs_cards@915acdb` (app `master`; source pin `7673faf`, ADR-0035; optimizer ref
  `8ac6ed0`, ADR-0040; historically `37ba588` with a `7ac9307` checkout, `146c671`,
  `c3781ed`, and `7673faf`): `apps/api/pyproject.toml` declares
  `fsrs-exam-optimizer` (editable path in development) and `fsrs-full>=0.4.1,<0.5`; the app's
  CI pins this library at `8ac6ed0` (`FSRS_EXAM_OPTIMIZER_REF`). `exam_revision` and
  `modules/planning` are removed; the advisory optimizer integration, advisory mode, explicit
  optimizer session, opt-in model, persisted provenance, and reset-safe review sequences
  (F-01) are committed (schema 52, Alembic `0054_exam_grade_models`). At the historical
  `37ba588` pin the app
  depended on `fsrs-full>=0.4.0` and `exam-revision`, and `composition.py` constructed
  `PyFsrsEngine`; those facts are historical.
- `fsrs-full@5e3910e` (0.4.1; re-pinned by ADR-0031, superseding `70d897e`/0.4.0): Python
  package `fsrs_core`, native module `fsrs_core._native`, runtime dependency `tzdata`; the
  public engine accepts a seedable `fuzz_draw`.
- This repository has `pyproject.toml` (SLICE-01) declaring `fsrs-full>=0.4.1,<0.5`; the
  dependency policy above is enforced by that manifest and the import-boundary tests.

The app now references `fsrs-exam-optimizer` as an editable dependency and pins it in CI at
`4dfc53c`; `fsrs-full` does not depend on this library. The app-side integration is committed,
read-only/advisory, and feature-gated; live/plan-aware queue mode (SLICE-11) is not started.
