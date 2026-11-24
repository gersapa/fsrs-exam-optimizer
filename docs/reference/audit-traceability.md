# 11 — Source audit traceability and confidence

## Provenance and interpretation
This file records source-agent findings from the uploaded report **“Monte Carlo Exam Optimizer Audit”**, dated **22 November 2026**, reportedly produced by read-only inspection of branch `rsd-retention-at-specific-date`, sibling packages `Kuremo/fsrs-full` and `exam_revision`, Alembic migrations, and app specifications. Original: [`mc-exam-optimizer-audit.html`](mc-exam-optimizer-audit.html). The concrete local checkouts are `D:\_Projects\fsrs_cards` (app) and `D:\_Projects\Kuremo\fsrs-full` (engine); the deadline planner `exam_revision` is superseded by this library and out of scope.

**Verification status (2026-11-22, SLICE-00 and SLICE-00R):** every path and function below was
re-inspected at `fsrs_cards@37ba588` and `fsrs-full@70d897e` (0.4.0). All citations resolve.
`fsrs-full` was re-pinned to `5e3910e` (0.4.1) on 2026-11-23 (ADR-0031); the cited paths are
unchanged and the engine suite is clean.
Line numbers below are current as of that re-verification; the audit's original numbers differ
by small offsets (see SLICE-00R §6). One additional defect was confirmed by inspection:
**reset/sequence collision** — `reset_card` sets `reps=0` while retaining logs, and the next
review reuses `sequence=0` against a unique constraint. See finding F-01 in
[`../tasks/slices/2026-11-22-SLICE-00R-reverification.md`](../tasks/slices/2026-11-22-SLICE-00R-reverification.md).

**Specification amendment (2026-11-22):** FE DE ERRATAS 001 / ADR-0029 adds the four-policy
evaluation framework (`NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`,
`FULLY_OPTIMIZED`) with primary metric `E_D − E_B`. It does not change the audit findings below;
the "code gaps" list is retained as the historical audit and its implementation status is
tracked in [`../tasks/slice-roadmap.md`](../tasks/slice-roadmap.md).

**Pin correction (2026-11-23):** the current `fsrs_cards` checkout and pin are `7673faf`
(ADR-0035), superseding the ADR-0033 `c3781ed`, the ADR-0032 `146c671` correction, and the
earlier `37ba588` / `7ac9307` records. `exam_revision` and `modules/planning` are gone; the
advisory optimizer
integration (adapter, plan store, manual rolling replan, staleness), advisory mode, explicit
optimizer session, and reset-safe review sequences (F-01, app ADR 0180) are committed, and 24
targeted app tests pass. The source-map line numbers below were re-inspected at `37ba588`;
reconfirm them at the current pin before relying on exact offsets. Findings below remain
historical.

The audited workspace's root-level `data/library.sqlite` remains **0 bytes**. **Correction
(2026-11-23, APP-DATA-01):** the active backend database is `apps/api/data/library.sqlite` and
is populated (193 reset-safe reviews across 43 cards); the 0-byte file was not the live
database. `exam_revision` is now out of scope and superseded by this library (ADR-0023).

## Verified engine and app source map
| Capability | Current verified location | Readiness |
|---|---|---|
| Scheduler-engine interface | `Kuremo/fsrs-full/src/fsrs_core/ports/scheduler_engine.py:15` | `review/preview/retrievability` pure port |
| Rust adapter | `Kuremo/fsrs-full/src/fsrs_core/adapters/fsrs/engine.py:70` | `RustFsrsEngine`, `review` 167, `preview` 214, `retrievability` 253, `retrievability_at` 294 |
| Core FSRS-6 step machine | `Kuremo/fsrs-full/crates/fsrs-full-core/src/scheduler.rs:285`, steps at `:91` | NEW/LEARNING/REVIEW/RELEARNING |
| Forgetting curve | `Kuremo/fsrs-full/crates/fsrs-full-core/src/memory.rs:212,228` | `DECAY=-w[20]`, `FACTOR=0.9^(1/DECAY)-1` |
| 21 weights | `Kuremo/fsrs-full/src/fsrs_core/domain/config.py:15`; Rust `params.rs:11` | Per preset |
| Card and review ORM | `apps/api/src/fsrs_cards_api/infrastructure/fsrs_adapter/models.py:34,73,139,243` | Presets/cards/review_logs/settings |
| Review submission | `apps/api/src/fsrs_cards_api/modules/reviews/service.py:168` and `Kuremo/fsrs-full/src/fsrs_core/application/review_service.py:101` | Real submissions persist card + log atomically |
| Elapsed study-day rule | `Kuremo/fsrs-full/src/fsrs_core/application/elapsed.py:12` | LEARNING/RELEARNING <24h uses engine day zero; REVIEW uses study-day delta |
| RSD | `apps/api/src/fsrs_cards_api/modules/content/rsd.py:253` | `resolve_rsd_values`, target study day, no reviews intervening |
| RSD/browser integration | `apps/api/src/fsrs_cards_api/modules/content/service.py:3432,3464` | Browser/session RSD |
| Grade observation aggregate | `SqlReviewLogRepository.retention_counts`, `repositories.py:760` | Grades recorded individually; aggregates available |
| Behavior extraction | `Kuremo/fsrs-full/.../adapters/fsrs/simulation.py:259` | `extract_profile` exists; not fitted/wired in app |
| Forecast grade sampler | `Kuremo/fsrs-full/.../forecast_service.py:1251` | Again from `1−R`, H/G/E global profile, NEW separate, steps transition matrix |
| Existing exam planner | sibling `exam_revision/adapters/fsrs_retrieval.py`, `application/forecast.py:67` | **Retired** by app ADR 0172; no app dependency/import remains |
| Existing planner replan | `planning/service.py:262` | **Retired** with `modules/planning`; `rolling_replan` is the replacement |
| Review route | `apps/api/src/fsrs_cards_api/modules/reviews/api.py:99` | Explicit card/rating; no arbitrary HTTP review-time field |
| App calendar | `docs/architecture/scheduling.md:318` | Day boundary/timezone/DST |
| Historical log reset | `modules/content/service.py:5693` | Reset to NEW without reset event; sequence collision confirmed |
| Undo and permanent delete | `modules/reviews/service.py:624` and recycle-bin repository | History can be deleted |

## Confirmed-by-audit stored card state
`card_id`, `preset_id`, `state`, `step`, `stability`, `difficulty`, `due`, `last_review`, `created_at`, `reps`, `lapses`, plus exclusion metadata, and per-preset 21 weights, learning/relearning steps, desired retention, max interval, fuzz, daily limits and timezone/day-start settings.

## Confirmed-by-audit logged events
`card_id`, precise UTC `review_time`, `rating`, `state_before/after`, `step_before/after`, `stability_before/after`, `difficulty_before/after`, `elapsed_study_days`, `elapsed_engine_days`, `scheduled_interval_days/seconds`, optional `duration_ms`, `preset_version`, `parameters_hash`, `effective_desired_retention`, `retention_source`, `timezone`, `day_start_hour`, `utc_offset_minutes` and partial session/source-kind information. Individual learning/relearning attempts produce logs; episodes reconstructable through state transitions.

## Reported nonblocking data gaps
1. Full historical 21-weight vectors not always preserved for manual preset edits; hash and version exist.
2. No independent exam-day recall ground truth for every flashcard.
3. Off-policy counterfactual outcomes cannot be recovered from observational due-based logs.
4. Scheduling mode not recorded for every stream review.
5. Reset lacks audit event and may break history continuity; undo/permanent delete alter logs.
6. Duration recorded optionally, not proven across a real library.

## Code gaps (not missing data)
- Conditional grade probability model `P(g|S,D,R,state,step,history)`.
- Relearning-cost estimator (logs and deterministic rules available).
- A global **all-attempt** capacity model (legacy claims exclude LEARNING/RELEARNING and can be bypassed in ahead/filtered modes).
- Monte Carlo arbitrary-card event simulator and rolling-horizon policy search.
- Scenario comparison, inverse workload search, new-card allocation and stable independent library contract.
- App adapter/live optimization mode and plan lifecycle (later).

## Distinguish reported from assumed
| Item | Status |
|---|---|
| Audit says pure FSRS review/preview are available | `AUDIT REPORTED` |
| Audit says complete review state fields/logging pathways exist | `AUDIT REPORTED` |
| Audit says there are enough personalized logs to fit probabilities | **Not verified; audit had empty DB** |
| Exact latency for 25k×many rollouts | **Not established; benchmark needed** |
| Design of library boundaries, DTOs, objectives and API | `DESIGN PROPOSAL` |
| Actual improved recall on exam | **Not demonstrated** |

## First coding-agent actions
Verify files and line numbers; compare actual current code with audit; inspect a populated user profile securely; test reset sequence continuity; test current FSRS engine parity; record verified/changed facts as changes to the ADR log before implementation.
