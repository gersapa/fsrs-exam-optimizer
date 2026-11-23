---
title: "APP-PIN-01C — App pin correction to fsrs_cards 146c671"
summary: "Correct the stale fsrs_cards app pin (37ba588 / 7ac9307) to the current master 146c671, where the advisory mode, explicit optimizer session, and sibling re-pin are committed."
status: "Complete"
date: "2026-11-23"
---

# APP-PIN-01C — App pin correction to `fsrs_cards` `146c671`

- **Date:** 2026-11-23
- **Objective:** Correct the optimizer repository's stale application pin after the app
  completed its optimizer adoption and sibling re-pin.
- **Requirement IDs / ADRs:** ADR-0023, ADR-0027, ADR-0031, ADR-0032.
- **Scope:** Read-only app inspection, targeted app tests, and documentation correction.
- **Out of scope:** Changing app code, the database, live mode, or any library behavior.

## 1. Evidence base

| Repository | Pinned before | Previous checkout | **Corrected pin / checkout** | State |
|---|---|---|---|---|
| `fsrs_cards` | `37ba588` | `7ac9307` | **`146c671`** (`master`) | Clean source; one untracked workspace file |
| `fsrs-full` | `5e3910e` (0.4.1) | `5e3910e` | **`5e3910e`** (0.4.1) | Unchanged by this slice |

At `146c671` (`146c671698f8025f030e507f4856725cf382146a`, 2026-11-23), since `7ac9307`:

- advisory exam-plan mode (`b754346`);
- explicit optimizer session (`ca50bf1`) with migration `0052_optimizer_session_mode`
  (`353e7be` fixes its PostgreSQL check name); schema **50**;
- E2E stability fixes (`9d8c4f0`, `e646432`, `9203428`, `522cdb0`);
- typed optimizer pin (`75c561e`);
- sibling pin reconciliation (`569934d`): `FSRS_FULL_REF=5e3910e`,
  `FSRS_EXAM_OPTIMIZER_REF=4dfc53c`, app floor `fsrs-full>=0.4.1,<0.5`, and
  `fsrs-exam-optimizer` as a declared dependency.

The app's own record (`docs/tasks/slices/2026-11-23-sibling-pin-0-4-1.md` in the sibling
repository) states that this repository's stale `37ba588` / `7ac9307` references need a
separate correction. This slice performs it under ADR-0032.

**Verification-tree note:** the evidence above applies to commit `146c671`. After the targeted
run, a concurrent app workstream began modifying F-01/reset-related source in the sibling
working tree; those uncommitted changes are outside this evidence and were not tested here.

**Update (2026-11-23, APP-PIN-01D):** those changes landed as `f1d308e` and merged at
`c3781ed` (app ADR 0180). The pin was corrected again under ADR-0033, and F-01 is resolved
app-side. This record's evidence remains scoped to `146c671`.

## 2. Targeted tests executed

```powershell
apps/api/.venv/Scripts/python.exe -m pytest `
  apps/api/tests/integration/exam_optimizer/test_snapshot.py `
  apps/api/tests/integration/exam_planning/test_exam_planning_api.py `
  apps/api/tests/unit/exam_planning/test_advisory.py `
  apps/api/tests/integration/sessions/test_optimizer_sessions.py `
  apps/api/tests/architecture/test_import_boundaries.py -v
```

Actual result: **21 passed in 16.82 s**, exit 0.

Coverage includes the committed snapshot/result adapter, exam-planning API, advisory
behavior, explicit optimizer sessions, and import boundaries.

The app's own backend gate at this commit is **APP-REPORTED** from its sibling-pin record:
1262 passed / 7 skipped, ruff and mypy clean, Alembic round-trip at `0052`. This repository did
not re-run the full app suite.

## 3. Findings

| ID | Status | Finding |
|---|---|---|
| F-01 | **OPEN** | Reset/sequence collision remains a live/behavior-fitting guard. |
| F-02 | **RESOLVED** | `exam_revision` is retired; the optimizer dependency and adapter are committed. |
| F-10 | **OPEN** | Canonical review-log ordering and reset episodes still apply to observation adapters. |
| APP-PIN-02 | **RESOLVED** | The advisory integration and explicit optimizer session are committed at `146c671`. |
| APP-PIN-03 | **OPEN** | The app still has `ignore_missing_imports` for the optimizer despite `py.typed`; app-owned cleanup. |
| APP-PIN-04 | **OPEN** | SLICE-11 live/plan-aware queue mode requires an accepted ADR-0013 and an app-side budget/session design. |

## 4. Pin decision

The app pin is corrected from `37ba588` (with the interim `7ac9307` checkout) to
**`master` @ `146c671`** under ADR-0032. Current-state documents were updated; accepted ADRs
and dated slice records retain their historical pins.

## 5. Declaration

No library source, contract, app source, database, or user data was modified. The application
database remains 0 bytes and was not opened. The targeted tests ran on the app's synthetic
fixtures.

## Status

**Complete.** SLICE-11 remains owner- and app-gated.
