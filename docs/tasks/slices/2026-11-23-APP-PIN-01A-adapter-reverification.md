---
title: "APP-PIN-01A — Application adapter re-verification"
summary: "fsrs_cards advanced to b877a99 with the read-only adapter committed; Gate 2 adapter tests pass; a clean tree and owner approval are still required to re-pin."
status: "Complete"
date: "2026-11-23"
---

# APP-PIN-01A — Application adapter re-verification

- **Date:** 2026-11-23
- **Objective:** Re-check the application interface after the read-only optimizer adapter was
  committed, without changing the pin.
- **Requirement IDs / ADRs:** ADR-0023, ADR-0025, ADR-0027, ADR-0030; REQ-API-005,
  NFR-DATA-001.
- **Scope:** Read-only source inspection plus the app's three committed Gate 2 adapter tests.
- **Out of scope:** Changing the pin, editing app code, running the full app suite, or touching
  user data.

## 1. Evidence base

| Repository | Pinned | Previous checkout | **Current checkout** | State |
|---|---|---|---|---|
| `fsrs_cards` | `37ba588` | `2e86b2c` | **`b877a99`** (`master`) | 23 dirty paths |
| `fsrs-full` | `70d897e` | `70d897e` | **`70d897e`** (0.4.0) | Clean |

At HEAD `b877a99` (merge of `feat/exam-optimizer-adapter`):

- `apps/api/pyproject.toml` declares `fsrs-exam-optimizer` and the editable path source.
- `infrastructure/exam_optimizer/` is committed: `snapshot.py`, `scenario.py`, `result.py`,
  `factory.py`, `errors.py`, `__init__.py`.
- `apps/api/tests/integration/exam_optimizer/test_snapshot.py` is committed.
- Schema is **49**, Alembic head `0051_exam_plans`.
- The app venv resolves `fsrs_exam_optimizer` 0.1.0.

The dirty app tree contains additional work: `rolling.py`, manual-rolling-replan ADR 0176,
planning API/UI/client changes, and related tests. It is not part of HEAD.

## 2. Gate 2 adapter tests

Command executed from the app repository:

```powershell
apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests/integration/exam_optimizer/test_snapshot.py -q
```

Actual result: **3 passed**.

The tests cover:

- snapshot mapping from `cards` plus the `browser_cards` projection;
- a feasible read-only greedy plan that selects a due review;
- card and `review_logs` rows unchanged (zero writes);
- the four-policy shadow comparison path.

Only this file was run. The full app suite was not run.

## 3. Compatibility notes

- The committed adapter imports only public library names that exist:
  `optimize_schedule`, `compare_policies`, `PolicyComparisonOptions`, `PolicyId`,
  `ALL_POLICIES`, `InvalidScenario`, `UnsupportedCapability`, `ExamScenario`,
  `NewCardPolicy`, `Scope`, `MemorySnapshot`, `CardMemoryState`, `PresetConfig`, `CardState`,
  `ScheduleResult`, and `PolicyComparison`.
- It maps `ScheduleResult.daily_plan` and `PolicyComparison.to_dict()` into app-owned views.
- The app still has a mypy override `ignore_missing_imports` for `fsrs_exam_optimizer`. The
  library now ships `py.typed` (SLICE-10B); the app can remove the override after updating to a
  build that includes the marker.
- The optimizer remains read-only; the adapter test confirms no card or review-log writes.

## 4. Findings

| ID | Status | Finding |
|---|---|---|
| F-01 | **OPEN** | Reset/sequence collision remains; live/behavior-work guard unchanged. |
| F-02 | **RESOLVED** | `exam_revision` is retired; the optimizer dependency is committed at HEAD. |
| F-10 | **OPEN** | Canonical `(review_time, sequence, log_id)` ordering and reset episodes still apply to observation adapters. |
| F-11 | **OPEN** | `fsrs-full` 0.4.0 dual retrievability paths remain a parity requirement. |
| APP-PIN-02 | **OPEN** | The app tree is dirty with rolling/planning work; do not re-pin until it is clean and the owner approves a target. |
| APP-PIN-03 | **OPEN** | The app retains `ignore_missing_imports` for the optimizer despite the new `py.typed` marker; remove it in an app-owned change. |

## 5. Pin decision

The owner pin remains **`37ba588`**. `b877a99` is the observed checkout and a stronger re-pin
candidate than `2e86b2c` because the read-only adapter and its Gate 2 tests are committed, but
the tree is dirty and no approval has been given. No pin was changed.

## 6. Declaration

No library source, app source, database, or user data was modified. One app test file was run;
it uses the app's synthetic test fixtures. The application database remains 0 bytes and was not
opened.

## Status

**Complete.** Re-pin remains owner-gated.
