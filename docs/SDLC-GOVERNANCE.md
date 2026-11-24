---
title: "Software Development Lifecycle Governance"
summary: "Process authority for the FSRS Exam Optimization Library: roles, slices, quality gates, evidence, change control, and risk."
status: "Active"
date: "2026-11-22"
---

# Software Development Lifecycle Governance

- **Status:** Active process authority for this repository; adapted from the `fsrs_cards` governance on 2026-11-22. Changes to this document require the project owner's approval.
- **Applies to:** every human contributor, AI coding agent, architectural decision, slice, test, and release in `fsrs-exam-optimizer`.
- **Method:** structured SDLC governance with iterative, risk-based delivery, vertical slices, continuous integration, automated verification, and controlled releases.
- **Provenance:** adapted from the main `fsrs_cards` governance brief and the `parallel-delivery-program-report.md`. Where the source describes the application (React workbench, FastAPI routes, SQLite persistence, Playwright, installers), this document takes precedence for the library and those sections are explicitly marked out of scope.

## 0. Purpose and document model

This document governs **how work is managed**. It does not restate **what the product is** or **how it is technically built**.

1. **Governance (this document)** — process, roles, gates, evidence, change control.
2. **Product** — [`product/PROJECT_BRIEF.md`](product/PROJECT_BRIEF.md): mission, requirements, exclusions, success criteria.
3. **Technical** — [`architecture/`](architecture/01_ARCHITECTURE.md) for the current design and [`decisions/`](decisions/README.md) for settled decisions (ADRs).

The dated [`PROJECT-INITIALIZATION-REPORT.md`](PROJECT-INITIALIZATION-REPORT.md) is the baseline audit. It is point-in-time and non-normative.

Authority is layered, not duplicated:

| Layer | Authority | How it changes |
|---|---|---|
| Product scope | `docs/product/PROJECT_BRIEF.md` | Explicit brief revision; architectural effects need an ADR |
| Technical decisions | `docs/decisions/` (index: `docs/decisions/README.md`) | New ADR; accepted ADRs are not re-litigated |
| Current technical description | `docs/architecture/` | Update whenever a contract or invariant changes |
| Current work | `docs/tasks/slice-roadmap.md` | Update at the end of every slice |
| Process | this document | Owner approval |
| Commands and boundaries | `CLAUDE.md` | Update when commands or invariants change |
| Documentation navigation | `docs/README.md`, `docs/decisions/README.md` | Add, move, or delete a document or ADR; keep the index complete |
| Baseline audit | `docs/PROJECT-INITIALIZATION-REPORT.md` | Supersede with a later dated audit |

If two documents conflict, **stop and record the conflict** in the initialization report or the risk register. Resolve it through a brief revision or a new ADR. Never silently choose one side.

## 1. Mission and engineering objectives

The end goal is a reproducible, testable, maintainable library whose behavior can be extended without rebuilding its foundation. Optimize for sustainable quality, not maximum code generation.

1. **Correctness** — behavior matches explicit, testable specifications.
2. **Maintainability** — components are independently understandable and modifiable.
3. **Modularity** — coupling is minimized through typed ports and DTOs.
4. **Extensibility** — new scheduling engines do not require orchestration changes.
5. **Portability** — domain logic stays independent of the application, OS, and storage.
6. **Data integrity** — no writes to source data; immutable snapshots.
7. **Performance** — 25k-card, 10-day horizons within a declared compute budget.
8. **Security and privacy** — no card content, no telemetry, no credentials.
9. **Reproducibility** — same seed, snapshot, model, engine, options → same output.
10. **Verifiability** — no capability is complete without evidence.

### 1.1 Project scope guardrails

- This repository is a **standalone Python library**. It has **no UI, no HTTP server, no database, and no background workers**. The application (`fsrs_cards`) owns all of those.
- **Authoritative integration targets are local siblings:**
  - `D:\_Projects\fsrs_cards` — application, source data, review persistence, adapters.
  - `D:\_Projects\Kuremo\fsrs-full` — `fsrs_core`, authoritative FSRS-6 scheduler and optimizer.
- **`exam_revision` is out of scope and superseded.** This library replaces its deadline-planning role. Do not import, copy, or depend on it.
- `fsrs-full` and the relevant `fsrs_cards` extraction surfaces are **read-only**. Never modify a sibling from this repository; never reimplement FSRS-6.
- The library must not be built against a generic or online FSRS-6; parity is measured against `D:\_Projects\Kuremo\fsrs-full`.
- Cloud sync, multi-user operation, mobile, incremental reading, and AI features are out of scope.

## 2. Discovery and audit

Before a milestone or substantial change:

- Inspect this repository, the two sibling checkouts, current documentation, dependencies, and tests.
- Identify what is complete, partial, broken, or unimplemented.
- Record technical debt, constraints, assumptions, and risks.
- Establish the baseline build and test results.
- Distinguish **verified facts** from **assumptions** and **proposals**.

The baseline is `docs/PROJECT-INITIALIZATION-REPORT.md` (2026-11-22). Re-audit at each milestone or when the repository state changes materially and supersede it with a new dated report.

## 3. Requirements engineering

### 3.1 Requirement shape

Every significant requirement states: **What**, **Why**, **Who**, **When**, **Where**, **How**, **Exceptions**, and objective **Acceptance** criteria.

### 3.2 Identifiers and traceability

```text
REQ-<AREA>-NNN     functional requirement (API, MEM, SIM, BUD, CAL, OBJ, BEH, REP)
NFR-<AREA>-NNN     nonfunctional requirement (PERF, REL, SEC, DATA, PORT)
G-NNN              confirmed gap or missing requirement
R-NNN              risk
ADR-NNNN           architecture decision
SLICE-NN           delivery slice
```

Maintain a traceability table from requirement → ADR/slice → test in the roadmap. IDs are introduced with new work; backfilling older prose is tracked debt, not a blocker.

### 3.3 Prioritization and scope control

Classify capabilities as **MVP**, **Core**, **Advanced**, or **Future**. Use dependency-aware ordering and risk-based prioritization. AI agents may propose requirements but must not silently redefine product scope. Do not expand scope while implementing an unrelated slice.

## 4. API and developer-experience design

The library has no end-user UI. Its user-facing surface is the public Python API, the DTO schemas, typed errors, and the documentation.

- The public facade is stable and versioned; adding an optional argument is a minor version, changing attempt/objective semantics is a major version.
- DTOs are JSON-serializable with explicit `schema_version`; validation errors are typed, never bare exceptions.
- Every public method documents status values, baselines, provenance fields, and failure modes.
- HTTP, ORM, UI, and Tauri concepts never appear in the library API.
- The consumer application owns presentation: it shows exactly one active card. The library returns advisory plans, never UI state.

## 5. Architecture and technical design

### 5.1 Architecture of record

```text
fsrs_cards (application: DB, review service, UI)
        │
        ├──► fsrs-exam-optimizer (this library) ──► fsrs-full / fsrs_core
        │
        └──► fsrs-full / fsrs_core (review submission, RSD, forecast)
```

Dependency direction: `fsrs_cards → fsrs-exam-optimizer → fsrs_core`, and
`fsrs_cards → fsrs_core`. This is a diamond, not a chain. One `fsrs-full` distribution per
environment; the app and optimizer must resolve the same version. The library never imports
the application or an ORM. Full rules: `docs/architecture/11_DEPENDENCY_MAP.md`.

### 5.2 Rules

- Keep domain and orchestration independent of `fsrs_cards`, OS, and storage.
- Modules communicate through typed ports (`MemoryModel`, `GradeModel`, `CostModel`, `ScheduleOptimizer`), never by reaching into another module's internals.
- The facade assembles engines, ports, and services once.
- Errors are typed and returned in the result/status contract; no silent empty plans.
- Do not introduce services, workers, or premature abstractions without a demonstrated need and an ADR.
- Do not replace a functioning module merely because another approach is easier to generate.
- Record significant decisions as ADRs. Accepted ADRs are historical; a correction is a new ADR.

### 5.3 Sibling dependency policy

- `fsrs_cards` and `fsrs-full` are read-only editable path dependencies for development and verification.
- Record the verified commits in the initialization report and update them deliberately:
  - `fsrs_cards` — `master` @ `6466cd1` (source pin `7673faf`, ADR-0035; optimizer ref
    `c4eb449`, ADR-0038; historically `37ba588` / `7ac9307` / `146c671` / `c3781ed`).
  - `fsrs-full` — `master` @ `5e3910e`, version 0.4.1 (re-pinned 2026-11-23, ADR-0031;
    verified 2026-11-22 at 0.4.0).
- CI and reproducible runs must pin commits, not floating branches, and the pin must match the committed lockfile.
- Before upgrading a sibling: read its documentation and changelog, run its tests, run this library's parity and contract tests, update the lockfile, and record the new commits.
- Do not vendor, fork, or patch a sibling unless an ADR explicitly approves it.
- `exam_revision` is not a dependency.

## 6. Planning, roadmap, and task decomposition

```text
Product → Milestone → Epic → Slice → Task → Subtask
```

Use **vertical slices**. For this library a slice is a coherent cut through *contract → implementation → tests → documentation*; it does not include UI or persistence. A workstream works one bounded slice with declared owned paths. Multiple workstreams may run concurrently under §15 and `docs/tasks/ownership.md`.

Every slice records: identifier and objective; requirement IDs and ADRs; rationale; dependencies; affected modules/interfaces; explicit exclusions; acceptance criteria; tests; verification commands; documentation impact; completion status and evidence.

The living roadmap is `docs/tasks/slice-roadmap.md`. Do not invent delivery dates without a credible estimate. Keep its baseline, slice table, and handoff order current.

## 7. Implementation and AI-agent operating rules

For every task:

1. Read the relevant specifications and inspect existing implementations.
2. Confirm dependencies, interfaces, and affected areas.
3. Identify assumptions and unresolved decisions.
4. Define or update verification criteria.
5. Implement the smallest coherent change.
6. Add or update automated tests.
7. Run the relevant checks.
8. Review for regressions, security, performance, and maintainability.
9. Update documentation and task status.
10. Provide a factual completion report.

Mandatory rules:

- Never assume an uninspected component is missing. Search first — including the two sibling repositories.
- Never silently change an established architectural contract.
- Never replace a functioning module because an alternative is easier to generate.
- Avoid unrelated refactoring during feature implementation.
- Keep changes traceable through version control.
- Do not claim tests passed unless they were actually executed.
- Never fabricate test output, implementation status, or performance results.
- Explicitly disclose incomplete work, skipped tests, limitations, and unresolved issues.
- Ask for a decision when alternatives materially change behavior, architecture, compatibility, security, or cost. For minor reversible choices, follow project conventions and record the assumption.
- One bounded slice at a time per workstream. At the end of a slice, report evidence and pause for owner review; continue after a short pause unless the owner objects.

## 8. Testing and quality assurance

Risk-based levels; not every slice needs every category.

| Category | Purpose | This repository |
|---|---|---|
| Unit | isolated rules, calendar, budgets, objective | `tests/unit` |
| Contract | DTO/schema compatibility and typed errors | `tests/contract` |
| Parity | same transitions as `fsrs_core` | `tests/parity` |
| Property | invariants across generated snapshots/scenarios | `tests/property` |
| Statistical | calibration, paired policy comparisons, Monte Carlo error | `tests/statistical` |
| Performance | 25k-card horizon latency and memory | `tests/performance` |
| No-write | zero persistence, unchanged input | `tests/integration` |
| End-to-end | facade through simulation and result | `tests/integration` |
| Regression | a test with every confirmed bug | alongside the fix |

Critical areas that must stay deterministic:

- FSRS-6 transitions and elapsed-study-day semantics.
- All-attempt budget accounting, including learning/relearning.
- Calendar, blackout, timezone, DST, and exam-instant rules.
- Objective, baselines, and delta semantics.
- Seed reproducibility and provenance fields.
- Zero writes and immutability of inputs.

Rules:

- Tests accompany code in the same slice.
- Use fixed seeds and synthetic fixtures; never depend on wall-clock flakiness.
- Monte Carlo policy comparisons use paired/common models and separate search/evaluation seeds.
- A release cannot proceed with failed mandatory checks or unresolved critical defects.

## 9. CI/CD, environments, and release management

- **Environments:** Development (local, Python + editable sibling paths) and CI. There is no staging, production, or deploy target for the library.
- **Gate (active):** `.github/workflows/ci.yml` runs lint, type-check, and the non-performance test layers with `uv sync --frozen`; performance, GATE-1B, and the package build remain manual release checks.
- **Sibling checkouts:** CI checks out the pinned `fsrs-full` commit with read-only credentials. `fsrs_cards` fixtures are app-side or synthetic and are not checked out by this library's CI.
- **Branch and merge:** protect the default branch; no merge with failing required checks; keep changes reviewable.
- **Releases:** semantic versioning for the package and the DTO schema; publish a changelog with known limitations. Status vocabulary is not interchangeable: implemented, tested, integrated, release-ready, and released are distinct.

## 10. Security, privacy, and data protection

- Never commit secrets, credentials, or real user data.
- Snapshots contain opaque card IDs and memory state — **never card text, patient information, or account identifiers**. Prefer aggregates in fixtures.
- Validate all untrusted input: imported JSON snapshots and scenario files.
- No telemetry, diagnostics upload, or cross-user aggregation. Reproducibility artifacts must not embed personal data in logs, URLs, or error messages.
- Treat `fsrs_cards` data as sensitive; profiling runs are read-only and output aggregates only.
- Dependencies, including siblings, are part of the threat surface; pin and review them.

## 11. Documentation and knowledge management

### 11.1 Canonical documents

| Document | Purpose |
|---|---|
| `README.md` | Product overview and quick start. |
| `CLAUDE.md` | Agent/developer entry point: routing, boundaries, commands, testing gate (≤200 lines). |
| `docs/README.md` | Complete documentation index and task routing. |
| `docs/SDLC-GOVERNANCE.md` | Process authority (this document). |
| `docs/PROJECT-INITIALIZATION-REPORT.md` | Dated baseline audit. |
| `docs/product/PROJECT_BRIEF.md` | Canonical product requirements. |
| `docs/architecture/` | Current technical design. |
| `docs/decisions/` | Accepted ADRs and their index (`README.md`). |
| `docs/testing.md` | Test layers, local gates, coverage expectations. |
| `docs/contracts/` | Contract assets and illustrative payloads. |
| `docs/tasks/slice-roadmap.md` | Current work and handoff. |
| `docs/tasks/ownership.md` | Workstream ownership register. |
| `docs/glossary.md` | Shared vocabulary. |
| `docs/reference/` | Historical audit, infographic, and process playbook. |

### 11.2 Rules

- Specifications are authoritative for intended behavior; code and tests are evidence of implemented behavior.
- Keep a traceable relationship between requirements, implementation, and tests.
- Record unresolved questions and assumptions explicitly.
- Preserve historical decisions; mark superseded documents rather than rewriting history.
- Keep instructions concise and discoverable; avoid duplicating a rule. `CLAUDE.md` points to authority.
- `CLAUDE.md` is budgeted at 200 lines (target 180). Task-specific behavior belongs in the owning `docs/architecture/*.md` plus a routing-table row.
- Every Markdown document under `docs/` must be linked from `docs/README.md`; every ADR must be linked from `docs/decisions/README.md`. Use inline relative Markdown links.
- Documentation changes with the code and with contract changes. Stale status lines are defects.
- Use H1, `**Status:**`/`**Date:**`, numbered sections, tables, and `text` diagrams.

## 12. Risk, change, and dependency management

### 12.1 Risk register

Maintain a living register in the initialization report using: `ID` (`R-NNN`), risk, impact/likelihood (1–5), score, mitigation, verification, owner, status, review date. Review at each milestone and before a release. Accepting a risk requires owner approval and a review date.

### 12.2 Change requests

Evaluate why the change is needed; requirements and components affected; compatibility and migration implications; test and documentation changes; impact on priorities; whether an ADR or explicit approval is required. Do not expand scope without updating the roadmap.

### 12.3 Dependency management

- Update via `uv`; commit `uv.lock`.
- Pin CI tool versions and sibling commits.
- Review dependency and sibling changes for behavior, security, and license implications.
- Do not add a dependency for a problem the standard library or an existing package solves.

## 13. Maintenance and long-term evolution

Establish ongoing processes for bug reporting and triage, security and dependency updates, performance regression detection, technical-debt review, deprecation and migration, documentation and test maintenance, and release support. Reassess abstractions periodically as the product grows.

## 14. Definition of Done and quality gates

A **task** is done when acceptance criteria are satisfied, the implementation is integrated, relevant tests pass, no known critical regression remains, security and performance implications are addressed, documentation is updated, the work is reviewed according to risk, and evidence and limitations are recorded.

A **slice** is done when requirements, tests, docs, and verification evidence are complete and the roadmap is updated.

A **milestone** is complete when its required capabilities and integration criteria are met.

A **release** is complete when the package passes its gates and the artifact is verified in its target environment.

Exceptions and waivers require owner approval, a stated scope, an expiry date, and a compensating control. Record them in the risk register.

## 15. AI-agent workflow and continuity

At the start of every substantial session:

1. Read `CLAUDE.md`, this document, the initialization report, the roadmap, and `docs/README.md`; then the routed architecture and ADR documents.
2. Inspect repository status and recent changes.
3. Identify the active milestone and slice.
4. Review dependencies and unfinished work.
5. Inspect existing implementation before editing.
6. Establish scope and a verification plan.

At the end of the session, report: work completed; files and modules changed; requirements addressed; commands executed and outcomes; unverified assumptions and outstanding defects; decisions made or proposed; documentation updated; recommended next task.

Record durable state in repository-managed documents, not only in conversation. For concurrent agents, use the workstream model in `docs/tasks/ownership.md`: every active workstream records its slice, owned path prefixes, shared files it needs, and the named integrator. A workstream that needs a shared file requests the integrator rather than editing it. Scoped verification is the workstream gate; the full baseline runs at integration, nightly, and release.

Review cadence: evidence per slice, an audit per milestone, and periodic dependency/security reviews. A release review is mandatory before publishing any artifact.

## 16. Immediate execution directive — phase status

| Phase | Status |
|---|---|
| A — Audit | **Complete (documentation baseline).** `docs/PROJECT-INITIALIZATION-REPORT.md` records the 2026-11-22 state. |
| B — Structure | **Complete.** This document, the document index, ADR register, roadmap, and ownership register define the process. |
| C — Specify | **Complete for v0.** Contracts cover the FSRS adapter, simulator, all four policies, orchestration, rolling replanning, compute budgets, and the fuzz preview; all ADRs are accepted and deferred capability work is tracked as future slices. |
| D — Plan | **Executed through SLICE-18.** POLICY-01..04, GATE-1B, the contract schemas, F-10/F-11, compute profiles, packaging, and CI are complete; remaining work is app-side, data-gated, or a deferred product decision. |
| E — Validate | **Phase 0 verified and re-verified.** Sibling interfaces confirmed 2026-11-22 at `fsrs-full` 0.4.0, re-pinned to 0.4.1 on 2026-11-23 (ADR-0031). SLICE-01–18 pass locally (564 non-performance tests); CI is green (run `45293111664`); performance and GATE-1B remain manual release checks. |
| F — Execute | **Active.** The library is complete for the offline release candidate. Next: app-side SLICE-11 / direct optimizer session, real calibration when reset-safe data exists, and deferred capability decisions. No ADR decision is open. Do not claim policy superiority beyond GATE-1B. |

## Appendix A — Verification commands

The package exists. CI runs the fast gate (lint, types, non-performance tests); performance and
GATE-1B are manual release checks. Canonical commands:

```powershell
uv sync
uv run ruff check .
uv run mypy src
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property
uv run pytest tests/performance -m slow
```

## Appendix B — Slice template

```text
Slice NN — <name>
- Objective:
- Requirement IDs / ADRs:
- Dependencies:
- Affected modules/interfaces:
- In scope:
- Out of scope:
- Acceptance criteria:
- Tests (unit/contract/parity/property/statistical/performance):
- Verification commands:
- Documentation/migration updates:
- Workstream / owned paths:
- Shared files / integrator:
- Scoped verification / full-baseline deferral:
- Evidence:
- Status:
```

## Appendix C — Requirement ID scheme

```text
REQ-<AREA>-NNN    AREA: API, MEM, SIM, BUD, CAL, OBJ, BEH, REP
NFR-<AREA>-NNN    AREA: PERF, REL, SEC, DATA, PORT
G-NNN             confirmed gap
R-NNN             risk
```

## Appendix D — Adaptation notes for the source brief

- The source brief describes a multi-pane React workbench, FastAPI monolith, SQLite/PostgreSQL persistence, Playwright E2E, and a packaged desktop installer. All of that belongs to `fsrs_cards` and is **out of scope** here.
- The source's E2E worker isolation, panel self-registration, and god-file pilots are **not applicable** to a library with no UI or HTTP surface. The transferable parts are workstream ownership, scoped verification, generated documentation indexes, pinned siblings, and proving CI on a real branch.
- The source's help-coverage and in-app-help gates do not apply; the equivalent here is complete API documentation and doctest/example coverage.
- `exam_revision` is superseded by this library; references to it in older documents are historical.
