---
title: "Transition Phase 0 / Gate 0 — decisions and prerequisites"
summary: "Owner decisions for package identity, ADR acceptance, and F-01 ownership; verified sibling state."
status: "Complete"
date: "2026-11-22"
---

# Transition Phase 0 — Decisions and prerequisites

- **Date:** 2026-11-22
- **Objective:** Close Gate 0 of [`../transition-plan.md`](../transition-plan.md): ADRs accepted,
  package identity fixed, prerequisites assigned.
- **Requirements / ADRs:** ADR-0021, ADR-0024, ADR-0025, ADR-0026, ADR-0028; transition plan
  Phase 0.
- **Workstream / owned paths:** documentation only; no `src/` or `tests/` exists.
- **In scope / out of scope:** decisions and records. Out of scope: any implementation, build,
  test run, or change to either sibling repository.

## Verified state (VERIFIED CURRENT CODE, 2026-11-22)

| Fact | Evidence |
|---|---|
| `fsrs_cards` at `master` @ `37ba588` | `git log -1`: `37ba588 Merge branch 'chore/bump-exam-revision-pin'` |
| `fsrs-full` at `master` @ `70d897e`, version 0.4.0 | `git log -1`; `pyproject.toml` line 7: `version = "0.4.0"` |
| F-02 still current | `exam_revision` imported in 8 app files: `infrastructure/planning/{reader,repositories,serialization}.py`, `modules/planning/{api,schemas,service}.py`, `modules/health/api.py`, `shared/errors.py` |
| No app adapter yet | no `infrastructure/exam_optimizer/` under `apps/api/src/fsrs_cards_api/` |
| No optimizer implementation | this repository contains no `pyproject.toml`, `src/`, or `tests/` |

## Decisions (owner, 2026-11-22)

| Item | Decision |
|---|---|
| Package identity | Distribution `fsrs-exam-optimizer`, import `fsrs_exam_optimizer`, initial version `0.1.0`; semver for public contracts. ADR-0021 accepted; publishing channel still to be decided before the first release. |
| `fsrs-full` range | `>=0.4.0,<0.5`; exact pin in a release (ADR-0028). Verified 0.4.0 at `70d897e`. |
| ADR-0024 | Accepted as written (reuse `fsrs_core` behavior and planning primitives behind ports). |
| ADR-0025 | Accepted as written (app-owned snapshot read model; library sees neutral DTOs only). |
| ADR-0026 | Accepted as written (NEW contributes `0.0`, reported separately; LEARNING/RELEARNING use engine `retrievability`; REVIEW uses RSD). |
| Adapter location | `fsrs_cards/apps/api/src/fsrs_cards_api/infrastructure/exam_optimizer/` (app-owned; default from the plan). |
| Plan persistence | Reuse `revision_*` tables behind an app adapter; a new schema requires an app ADR. |
| F-01 ownership | Fixed in `fsrs_cards` by the app workstream (owner: gersapa) before any real-history behavior fit (SLICE-07) and before live integration. The library proceeds under the reset-safe guardrail: resets are episode boundaries, logs ordered by `(review_time, sequence, log_id)`. |
| Test data | Synthetic fixture or a read-only copy; never the live application database. The 25k-card fixture is built and shared during Phase 1. |

## Gate 0 status

**Passed 2026-11-22.**

- ADRs 0024, 0025, 0026 accepted; ADR-0021 accepted with the package identity above;
  ADR-0027 and ADR-0028 were already accepted.
- Package name chosen; `fsrs-full` range fixed.
- F-01 owner assigned; F-02 remains sequenced to live cutover.

## Tests and commands executed

No implementation or test command exists or was run. Evidence above is repository-state and
source inspection only (`git log`, `git rev-parse`, file listing, and import search).

## Documentation updated

- `docs/decisions/0021`, `0024`, `0025`, `0026` — moved to Accepted with owner approval.
- `docs/decisions/README.md` — status index.
- `docs/tasks/slice-roadmap.md`, `docs/tasks/slices/README.md`, `docs/README.md` — status and
  index entries.
- `docs/tasks/transition-plan.md` — Phase 0 gate status.

## Known limitations / unverified assumptions

- The application database is still reported as 0 bytes; no real-data validation is possible.
- The 25k synthetic fixture does not exist yet (Phase 1 deliverable).
- F-01 is assigned, not fixed; post-reset history remains uninsurable for behavior fitting.
- Adapter location is a plan default until the app workstream creates it.

## Next

Phase 1, SLICE-01: package skeleton, DTOs, ports, typed errors, FSRS adapter, no-review
evaluator, greedy baseline. Awaits owner confirmation.
