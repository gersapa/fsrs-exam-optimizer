---
title: "APP-PIN-01 — Application interface re-verification"
summary: "Read-only re-verification of fsrs_cards at current HEAD 2e86b2c: exam_revision is retired, core interfaces are unchanged, and the pin correction remains pending owner approval."
status: "Complete"
date: "2026-11-23"
---

# APP-PIN-01 — Application interface re-verification

- **Date:** 2026-11-23
- **Objective:** Re-verify the application interface after `exam_revision` retirement, without
  silently re-pinning.
- **Requirement IDs / ADRs:** ADR-0023, ADR-0025, ADR-0027, ADR-0029; REQ-MEM-001,
  REQ-API-005, NFR-DATA-001.
- **Scope:** Read-only source inspection of `D:\_Projects\fsrs_cards` and
  `D:\_Projects\Kuremo\fsrs-full`; documentation evidence only.
- **Out of scope:** Application code changes, migrations, app test suites, user data, or
  changing the pinned commit.

## 1. Evidence base

| Repository | Pinned | Previous checkout | **Current checkout** | State |
|---|---|---|---|---|
| `fsrs_cards` | `37ba588` | `58336d6` | **`2e86b2c`** (`master`) | Dirty: 46 modified/untracked paths |
| `fsrs-full` | `70d897e` | `70d897e` | **`70d897e`** (`master`, 0.4.0) | Clean |

`data/library.sqlite` is still **0 bytes** and was not opened.

The dirty application tree includes an in-progress read-only adapter
(`infrastructure/exam_optimizer/`), an app-owned plan store
(`infrastructure/exam_planning/`, `modules/exam_planning/`), migration
`0051_exam_plans.py`, and ADR 0174. Those are **uncommitted app work**, not part of the
verified HEAD and not part of this repository's pin.

## 2. Interface verification at HEAD `2e86b2c`

| Interface | Current location | Status |
|---|---|---|
| `presets` table | `infrastructure/fsrs_adapter/models.py:34` | **UNCHANGED** — 21 JSON weights, retention, step lists, max interval, fuzzing, version |
| `cards` table | `infrastructure/fsrs_adapter/models.py:73` | **UNCHANGED** — state/step/S/D/due/last_review/reps/lapses/retention_override/version |
| `review_logs` table | `infrastructure/fsrs_adapter/models.py:139` | **UNCHANGED** — canonical `(review_time, sequence, log_id)` fields and detailed transitions |
| `user_settings` | `infrastructure/fsrs_adapter/models.py:243` | **UNCHANGED** — timezone, day-start hour, default preset, version |
| `browser_cards` projection | `infrastructure/content/models.py:273` | **UNCHANGED** — deck/tags/retention/priority/suspended/burial fields |
| Canonical log order | `infrastructure/fsrs_adapter/review_order.py:27` | **UNCHANGED** — `(review_time, sequence, log_id)` |
| Review submission | `modules/reviews/api.py:99`; `service.py:168` | **UNCHANGED** — no caller-supplied `at` |
| `SubmitReviewSchema` | `modules/reviews/schemas.py:30` | **UNCHANGED** — session/card/rating/version/duration/log/presentation |
| RSD | `modules/content/rsd.py:253` | **UNCHANGED** — pure `retrievability_at` with decay `-w[20]` |
| Reset card | `modules/content/service.py:5693` | **UNCHANGED** — `reps=0`, state NEW, logs retained |
| Schema version | `infrastructure/database/schema.py` | HEAD **48**, Alembic head `0050_retire_exam_planning` |

The library package remains `fsrs-exam-optimizer` 0.1.0 with `fsrs-full>=0.4.0,<0.5`; the app's
direct `fsrs-full` dependency is unchanged.

## 3. `exam_revision` retirement

**VERIFIED CURRENT CODE:** at HEAD `2e86b2c`:

- `apps/api/pyproject.toml` has no `exam_revision` dependency and no exam-revision source entry.
- `apps/api/uv.lock` has no exam-revision package entry.
- No application code imports `exam_revision`; remaining matches are documentation, historical
  slice records, and the local `.code-workspace` file.
- `modules/planning` is absent; migration `0050_retire_exam_planning` drops the six
  `revision_*` tables and sets schema 48.
- Health and shared-error references are removed.

The old planner is retired. F-02 is **resolved at HEAD**.

## 4. Current findings

| ID | Severity | Status | Finding |
|---|---|---|---|
| F-01 | High | **OPEN** | `reset_card` still sets `reps=0` while logs remain; `UNIQUE(user_id, card_id, sequence)` still applies. The adapter must segment episodes at resets and must not assume monotonic sequences. |
| F-02 | High (integration) | **RESOLVED at HEAD** | `exam_revision` dependency and imports are gone. |
| F-03 | Medium | **OPEN** | No app rule for terminal R of NEW cards; the library uses ADR-0026 (`0.0`, reported unlearned). |
| F-10 | Medium | **OPEN** | Library adapters must use `(review_time, sequence, log_id)` and reset episode boundaries. |
| F-11 | Low | **OPEN** | `fsrs-full` 0.4.0 caches `factor` in `retrievability` and recomputes it in `retrievability_at`; parity covers both. |
| F-04 | Medium | **OPEN** | Behavior fallback remains global `R→Again`; profile extraction is not wired. |
| F-05 | Medium | **OPEN** | `source_kind` remains session-only. |
| F-06 | Medium | **OPEN** | No duration distribution. |
| F-07 | Low/Medium | **OPEN** | `browser_cards` remains a projection. |
| APP-PIN-02 | Medium | **OPEN** | The application checkout has advanced from the recorded `58336d6` to `2e86b2c` and is dirty with uncommitted adapter/plan-store work. Do not re-pin until the owner commits and approves a clean target. |

## 5. Compatibility notes for the in-progress app adapter (uncommitted)

**UNVERIFIED:** the adapter has not been run or tested here.

Read-only inspection shows it imports only public library names that exist:
`optimize_schedule`, `compare_policies`, `PolicyComparisonOptions`, `PolicyId`,
`ALL_POLICIES`, `InvalidScenario`, `UnsupportedCapability`, `ExamScenario`, `NewCardPolicy`,
`Scope`, `MemorySnapshot`, `CardMemoryState`, `PresetConfig`, `CardState`, `ScheduleResult`,
and `PolicyComparison`. It maps `ScheduleResult.daily_plan` and the full
`PolicyComparison.to_dict()` into app-owned views.

The app venv does not currently resolve `fsrs_exam_optimizer`; the dependency exists only in
the dirty `apps/api/pyproject.toml`. Running the app adapter requires `uv sync` in the app after
the owner accepts that dependency, which was not done in this verification.

## 6. Pin decision

**No re-pin was made.** The owner-controlled pin remains `fsrs_cards@37ba588`. Current HEAD is
`2e86b2c`; it is a candidate for a future pin once the app tree is clean and the owner approves
the correction. This record updates the *observed* checkout only.

## 7. Declaration

No production files, sibling repositories, databases, or user data were modified. No review was
submitted. No application test suite was run. The application database remains 0 bytes and was
not opened.

## Status

**Complete.** APP-PIN-01 re-verification is done; pin correction is pending owner approval.
