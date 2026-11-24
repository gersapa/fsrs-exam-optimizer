---
title: "APP-PIN-01D — App pin correction to fsrs_cards c3781ed (F-01)"
summary: "The concurrent F-01/reset work landed as c3781ed; correct the app pin from 146c671 and mark F-01 resolved app-side."
status: "Complete"
date: "2026-11-23"
---

# APP-PIN-01D — App pin correction to `fsrs_cards` `c3781ed`

- **Date:** 2026-11-23
- **Objective:** Resolve the APP-PIN-01C caveat: the concurrent F-01/reset changes were
  committed, so update the pin and F-01 status.
- **Requirement IDs / ADRs:** ADR-0023, ADR-0027, ADR-0032, ADR-0033.
- **Scope:** Read-only app inspection, targeted app tests, and documentation correction.
- **Out of scope:** Changing app code, the database, live mode, or any library behavior.

## 1. Evidence base

| Repository | Pinned before | Previous checkout | **Corrected pin / checkout** | State |
|---|---|---|---|---|
| `fsrs_cards` | `146c671` | `146c671` | **`c3781ed`** (`master`) | Clean source; one untracked workspace file |
| `fsrs-full` | `5e3910e` (0.4.1) | `5e3910e` | **`5e3910e`** (0.4.1) | Unchanged by this slice |

At `c3781ed` (`c3781ed413fba50000ee8920814a8d24a1635cb4`, 2026-11-23), the F-01 fix landed as
`f1d308e`:

- review-log `sequence` is allocated past the stored per-card maximum, so review → Reset
  (Forget) → review no longer violates `UNIQUE(user_id, card_id, sequence)`;
- undo is reset-aware and identifies the latest review by highest `sequence`;
- full-history rescheduling replays only the current reset episode;
- three regression tests cover review, undo, and reschedule after reset;
- app ADR 0180 records the decision; schema 50 / Alembic `0052_optimizer_session_mode` is
  unchanged, as are the app's optimizer and `fsrs-full>=0.4.1,<0.5` dependencies.

**Post-verification note:** after this run, a concurrent app workstream began drafting
untracked ADRs 0181–0184 and an optimizer parallel plan in the sibling working tree. They are
uncommitted and outside the `c3781ed` pin; commit them before treating any of them as evidence.

## 2. Targeted tests executed

```powershell
apps/api/.venv/Scripts/python.exe -m pytest `
  apps/api/tests/integration/exam_optimizer/test_snapshot.py `
  apps/api/tests/integration/exam_planning/test_exam_planning_api.py `
  apps/api/tests/unit/exam_planning/test_advisory.py `
  apps/api/tests/integration/sessions/test_optimizer_sessions.py `
  apps/api/tests/integration/sessions/test_reset_reviews.py `
  apps/api/tests/architecture/test_import_boundaries.py -v
```

Actual result: **24 passed in 17.49 s**, exit 0. This is the APP-PIN-01C set plus the three
new reset-regression tests.

The app's own backend gate is **APP-REPORTED** from its F-01 slice record: 1265 passed / 7
skipped, ruff and mypy clean. This repository did not re-run the full app suite.

## 3. Findings

| ID | Status | Finding |
|---|---|---|
| F-01 | **RESOLVED app-side (ADR-0033)** | Reset-safe review sequences landed at `c3781ed` (app ADR 0180); reset → review, reset-aware undo, and episode-scoped rescheduling have regression tests. |
| F-02 | **RESOLVED** | `exam_revision` is retired; the optimizer dependency and adapter are committed. |
| F-10 | **ENFORCED guardrail** | Canonical review-log ordering and reset-episode segmentation remain required for historical observation adapters (SLICE-13). |
| APP-PIN-02 | **RESOLVED** | The advisory integration and explicit optimizer session are committed. |
| APP-PIN-03 | **OPEN** | The app still has `ignore_missing_imports` for the optimizer despite `py.typed`; app-owned cleanup. |
| APP-PIN-04 | **OPEN** | SLICE-11 live/plan-aware queue mode requires an accepted ADR-0013 and an app-side budget/session design. |

Real calibration (SLICE-07B) is no longer blocked by F-01; it still needs a populated,
reset-safe read-only database.

## 4. Pin decision

The app pin is corrected from `146c671` to **`master` @ `c3781ed`** under ADR-0033. Current
state documents were updated; ADR-0032 and the earlier records keep their historical pins.

## 5. Declaration

No library source, contract, app source, database, or user data was modified. The application
database remains 0 bytes and was not opened. The targeted tests ran on the app's synthetic
fixtures.

## Status

**Complete.** SLICE-11 remains owner- and app-gated; SLICE-07B remains data-gated.

**Correction (2026-11-23):** the app pin was later corrected to `7673faf` under ADR-0035 after
the completed optimizer integration was verified in
[`APP-PIN-01E`](2026-11-23-APP-PIN-01E-optimizer-completion.md).
