---
title: "APP-PIN-01B — Advisory integration re-verification"
summary: "fsrs_cards advisory integration is committed at 7ac9307; targeted adapter and advisory-plan tests pass; the pin remains owner-gated."
status: "Complete"
date: "2026-11-23"
---

# APP-PIN-01B — Advisory integration re-verification

- **Date:** 2026-11-23
- **Objective:** Re-check the app after the advisory integration (plan store, manual rolling
  replan, plan staleness) was committed and pushed.
- **Requirement IDs / ADRs:** ADR-0023, ADR-0027, ADR-0030; REQ-API-005, NFR-DATA-001.
- **Scope:** Read-only source inspection plus targeted app tests.
- **Out of scope:** Changing the pin, editing app code, or starting live mode.

## 1. Evidence base

| Repository | Pinned | Previous checkout | **Current checkout** | State |
|---|---|---|---|---|
| `fsrs_cards` | `37ba588` | `b877a99` | **`7ac9307`** (`master`) | Clean source; one untracked workspace file |
| `fsrs-full` | `70d897e` | `70d897e` | **`70d897e`** (0.4.0) | Clean |

At HEAD `7ac9307` (merge of `feat/plan-staleness`):

- the read-only adapter is committed;
- `infrastructure/exam_optimizer/rolling.py` is committed and calls
  `rolling_replan(..., replan_at=now)`;
- the advisory plan store and migration `0051_exam_plans` are committed;
- schema is **49**, Alembic head `0051_exam_plans`;
- ADR 0176 (manual rolling replan) is committed.

The peer app session reports **1251 backend tests passed**. This repository did not run the full
app suite; that figure is `AUDIT/PEER REPORTED`, not independently verified here.

## 2. Targeted tests executed

```powershell
apps/api/.venv/Scripts/python.exe -m pytest \
  apps/api/tests/integration/exam_optimizer/test_snapshot.py \
  apps/api/tests/integration/exam_planning/test_exam_planning_api.py -q
```

Actual result: **7 passed**.

Coverage includes the committed snapshot/result adapter, a read-only greedy plan, the four-policy
shadow path, plan persistence, manual rolling replan from real reviews, and plan staleness.

## 3. Findings

| ID | Status | Finding |
|---|---|---|
| F-01 | **OPEN** | Reset/sequence collision remains a live/behavior-fitting guard. |
| F-02 | **RESOLVED** | `exam_revision` is retired; the optimizer dependency and adapter are committed. |
| F-10 | **OPEN** | Canonical review-log ordering and reset episodes still apply to observation adapters. |
| F-11 | **OPEN** | `fsrs-full` 0.4.0 dual retrievability paths remain a parity requirement. |
| APP-PIN-02 | **RESOLVED at HEAD** | The advisory integration is committed at `7ac9307`; only an untracked workspace file remains. |
| APP-PIN-03 | **OPEN** | The app still has `ignore_missing_imports` for the optimizer despite `py.typed`; app-owned cleanup. |
| APP-PIN-04 | **OPEN** | SLICE-11 live/plan-aware queue mode requires an accepted ADR-0013 and an app-side budget/session design. |

## 4. Pin decision

The owner pin remains **`37ba588`**. `7ac9307` is now the strongest re-pin candidate: the
advisory integration is committed, schema 49 is present, `replan_at` is wired, and targeted tests
pass. No approval has been given, so no pin was changed.

## 5. Declaration

No library source, app source, database, or user data was modified. Seven app tests were run on
the app's synthetic fixtures. The application database remains 0 bytes and was not opened.

## Status

**Complete.** Re-pin and SLICE-11 remain owner-gated.
