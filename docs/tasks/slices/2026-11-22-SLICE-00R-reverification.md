---
title: "SLICE-00R — Re-verification after sibling updates"
summary: "Re-verification of fsrs_cards@37ba588 and fsrs-full@70d897e (0.4.0): interfaces, behavior changes, findings, and slice plan."
status: "Complete"
date: "2026-11-22"
---

# SLICE-00R — Re-verification after sibling updates

- **Date:** 2026-11-22
- **Objective:** Re-run the Phase 0 design and interface verification after the owner updated
  both integration targets, and confirm whether the SLICE-00 conclusions still hold.
- **Requirement IDs / ADRs:** ADR-0001–0027; REQ-API/MEM/SIM/BUD/CAL/OBJ/BEH/REP; NFR-DATA.
- **In scope:** Read-only source inspection of both siblings at the new commits; documentation
  evidence.
- **Out of scope:** Code, migrations, running the app or sibling suites, profiling user data.
- **Status:** Complete. No production files, sibling repositories, or user data were changed.

## 1. Updated evidence base

| Repository | Previous pin | **Current pin** | Version |
|---|---|---|---|
| `D:\_Projects\fsrs_cards` | `055f41a` | **`37ba5885dff67c58547901ff5ad5c3f9d02626d2`** (`master`) | app schema unchanged |
| `D:\_Projects\Kuremo\fsrs-full` | `6c2670a` | **`70d897e36d4119962e2a514789a2f85256bf48f3`** (`master`) | **0.4.0** |

`fsrs_cards` requires `fsrs-full>=0.4.0` with the editable path
`../../../Kuremo/fsrs-full`. Neither sibling references this repository in its manifests;
both remain read-only upstream dependencies. `data/library.sqlite` is still **0 bytes**.

## 2. Interface verification — unchanged

| Interface | Current location | Status |
|---|---|---|
| `SchedulerEngine` protocol | `fsrs-full/src/fsrs_core/ports/scheduler_engine.py:15` | **UNCHANGED** |
| `review` / `preview` / `retrievability` | `.../ports/scheduler_engine.py:24,37,46` | **UNCHANGED** |
| `RustFsrsEngine` | `.../adapters/fsrs/engine.py:70` | **UNCHANGED signatures** |
| `review` / `preview` / `retrievability` | `.../adapters/fsrs/engine.py:167,214,253` | **UNCHANGED** |
| `next_interval` / `retrievability_at` / `fuzz_bounds` | `.../adapters/fsrs/engine.py:272,294,314` | **UNCHANGED** |
| `PlanningMath` port | `.../ports/planning.py:17` | **UNCHANGED** (now `runtime_checkable`) |
| Elapsed-day rule | `.../application/elapsed.py:12` | **UNCHANGED** |
| `SchedulerConfig` and hash | `.../domain/config.py:15,45` | **UNCHANGED** |
| Card and review-log domain | `.../domain/card.py:16`; `review_log.py:18` | **UNCHANGED** |
| Study calendar | `.../kernel/study_calendar.py:21` | **UNCHANGED** |
| App schema | `.../fsrs_adapter/models.py:34,73,139,243` | **UNCHANGED** |
| RSD | `.../modules/content/rsd.py:253` | **UNCHANGED** |
| Review submission | `.../modules/reviews/service.py:172`; `api.py:99` | **UNCHANGED** |
| `SubmitReviewSchema` | `.../modules/reviews/schemas.py:30` | **UNCHANGED; no `at`** |

**Conclusion:** the SLICE-00 interface and DTO mapping conclusions remain valid. No contract
change is required.

## 3. Behavior-relevant changes in fsrs-full 0.4.0

1. **Native handle caching.** `RustFsrsEngine.__init__` now holds a per-`SchedulerConfig`
   native handle cache (`engine.py:77-116`). One engine instance per process is expected.
   `SchedulerConfig.with_retention` returns `self` when the value is unchanged
   (`config.py:50-53`), so the common path hits the identity cache.
2. **Cached decay/factor.** `SchedulerParams` now stores `decay`, `factor`, and
   `initial_easy_difficulty` (`params.rs`). `retrievability` uses the cached factor
   (`memory.rs:212`), while the pure `retrievability_at` recomputes it from decay
   (`memory.rs:228`). The formulas are equivalent; parity tests must compare both paths.
3. **Initial-Easy difficulty.** `initial_difficulty(Easy)` now reads the cached
   `initial_easy_difficulty` (`w[4] − e^(3·w[5]) + 1`). This is a caching refactor, not a
   formula change; the parity corpus was updated upstream.
4. **Replay performance.** `ReviewReplayer.replay` accepts `ordered=True` and caches calendars
   and the effective config. Its public default still sorts by `(review_time, sequence, id)`.
5. **No change** to `SimulationProfile` defaults, `extract_profile`, or `_choose_rating`
   semantics. `_choose_rating` moved to `forecast_service.py:1251`; `extract_profile` remains
   at `simulation.py:259` and is still not wired in the app.

## 4. Behavior-relevant changes in fsrs_cards

1. **Canonical review-log ordering.** A new `fsrs_adapter/review_order.py` defines
   `(review_time, sequence, log_id)` as the single ordering rule for every reader. SQL cursors
   and Python sorts use it, enforced by `tests/architecture/test_review_log_ordering.py`.
2. **Undo latest-check.** `ReviewSubmissionService.undo` now uses
   `card.reps == log.sequence + 1` to decide "latest", relying on `sequence` as append order
   (`reviews/service.py:624`).
3. **No reset change.** `reset_card` still sets `reps=0` and retains logs
   (`content/service.py:5693`).
4. **Planning module unchanged.** `modules/planning/service.py` still imports `exam_revision`;
   the app even bumped the `exam_revision` pin to `66997e7`.
5. **App pin.** `apps/api/pyproject.toml` requires `fsrs-full>=0.4.0` with the editable path.

## 5. Findings after re-verification

| ID | Severity | Status | Finding |
|---|---|---|---|
| F-01 | **High** | **OPEN** | Reset/sequence collision remains: `reset_card` sets `reps=0`, logs stay, `sequence=card.reps`, and `UNIQUE(user_id, card_id, sequence)` still applies. The new canonical ordering relies on `sequence`, so the collision now also breaks the "latest" assumption after reset. No reset-then-review test exists. |
| F-02 | **High (integration)** | **OPEN** | The app planning module still imports `exam_revision`, and the pin was bumped to `66997e7`. Live integration must replace this adapter. |
| F-03 | Medium | **OPEN** | Terminal R for NEW cards still has no app rule; ADR-0026 supplies the library default. |
| F-10 | Medium | **NEW** | The library must adopt the app's canonical review-log order `(review_time, sequence, log_id)` and must segment episodes at resets, where `sequence` restarts. |
| F-11 | Low | **NEW** | 0.4.0 caches `factor` in `retrievability` but recomputes it in `retrievability_at`; parity tests must cover both. |
| F-04 | Medium | **OPEN** | Behavior fallback is still global `R→Again`; `extract_profile` is still unwired. |
| F-05 | Medium | **OPEN** | `source_kind` remains session-only. |
| F-06 | Medium | **OPEN** | No duration distribution. |
| F-07 | Low/Medium | **OPEN** | `browser_cards` remains a projection. |

## 6. Line-number drift (documentation only)

| Item | SLICE-00 | Current |
|---|---|---|
| `RustFsrsEngine` | `engine.py:64` | `engine.py:70` |
| `review` / `preview` / `retrievability` | `:79,141,162` | `:167,214,253` |
| `retrievability_at` / `next_interval` / `fuzz_bounds` | `:209,187,229` | `:294,272,314` |
| `retention_counts` | `repositories.py:668` | `repositories.py:760` |
| `submit_review` | `reviews/api.py:98` | `reviews/api.py:99` |
| `_choose_rating` | `forecast_service.py:1235` | `forecast_service.py:1251` |
| `WEIGHT_COUNT` | `params.rs:9` | `params.rs:11` |
| `retrievability` / `retrievability_at` (Rust) | `memory.rs:205,221` | `memory.rs:212,228` |

## 7. SLICE-01 plan — confirmed with additions

The SLICE-00 file list and acceptance criteria stand, with three additions:

1. **Canonical ordering:** the snapshot/observation adapter orders logs by
   `(review_time, sequence, log_id)` and segments at reset boundaries.
2. **Dual parity:** compare the adapter's `retrievability` and the pure `retrievability_at`
   against both 0.4.0 paths.
3. **Engine lifecycle:** one `RustFsrsEngine` instance per library context; do not share a
   config across processes or assume handles are serializable.

Verification commands remain as planned; the parity corpus from `fsrs-full/tests/parity/` is
the reference fixture.

## 8. Declaration

No production files, sibling repositories, databases, or user data were modified. No review
was submitted. No expensive run was performed. The application database remains 0 bytes and
was not opened.
