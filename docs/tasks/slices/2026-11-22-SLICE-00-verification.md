---
title: "SLICE-00 — Design and interface verification"
summary: "Read-only Phase 0 verification of fsrs_cards@055f41a and fsrs-full@6c2670a: interface, DTO, semantics, findings, and first-slice plan."
status: "Complete"
date: "2026-11-22"
---

# SLICE-00 — Design and interface verification

- **Date:** 2026-11-22
- **Objective:** Verify the audited application and engine interfaces against the checked-out
  local siblings; map the proposed DTOs and ports; confirm calendar, budget, baseline,
  new-card, and staleness semantics; and define the first implementation slice.
- **Requirement IDs / ADRs:** ADR-0001–0023; REQ-API/MEM/SIM/BUD/CAL/OBJ/BEH/REP; NFR-DATA.
- **Workstream / owned paths:** Documentation only. No implementation.
- **In scope:** Read-only source inspection; documentation evidence.
- **Out of scope:** Code, DB migrations, running the app, running sibling test suites,
  profiling user data, live integration.
- **Status:** Complete. No production files or user data were changed.

## 1. Evidence base

| Repository | Commit | Branch | Role |
|---|---|---|---|
| `D:\_Projects\fsrs_cards` | `055f41a7f7ef8e0cd9f736c0a239caf7493cf73d` | `master` | Application, schema, persistence, calendar, RSD |
| `D:\_Projects\Kuremo\fsrs-full` | `6c2670a9436fadb7fbc972b5d5fbf46d2359c009` | `master` | `fsrs_core`, Rust engine, simulation, planning math |

`D:\_Projects\Kuremo\exam_revision` is out of scope (ADR-0023). The checked-in
`data/library.sqlite` is still **0 bytes**, so no real-data coverage or calibration claim is
possible.

## 2. Readiness matrix

| Capability | Verified location | Status |
|---|---|---|
| Pure scheduler port | `fsrs-full/src/fsrs_core/ports/scheduler_engine.py:15` | **READY** |
| Rust engine (`review`, `preview`, `retrievability`) | `.../adapters/fsrs/engine.py:64,79,141,162` | **READY** |
| Pure `retrievability_at(stability, days, decay)` | `.../adapters/fsrs/engine.py:209` | **READY** |
| `next_interval` and `fuzz_bounds` | `.../adapters/fsrs/engine.py:187,229` | **READY** |
| Planning-math port | `src/fsrs_core/ports/planning.py:17` | **READY** |
| Elapsed-day rule | `.../application/elapsed.py:12` | **READY** |
| 21-weight config and hash | `.../domain/config.py:15,45` | **READY** |
| Card memory state | `.../domain/card.py:16` | **READY** |
| Review log fields | `.../domain/review_log.py:18` | **READY** |
| Study calendar, DST | `.../kernel/study_calendar.py:21` | **READY** |
| Simulation profile and rating sampler | `.../domain/simulation.py`; `application/forecast_service.py:1235` | **READY (global fallback)** |
| Profile extraction | `.../adapters/fsrs/simulation.py:259` | **AVAILABLE, NOT WIRED** |
| FSRS parity corpus/golden | `fsrs-full/tests/parity/` | **READY TO REUSE** |
| App card/preset/log/settings schema | `fsrs_cards/.../fsrs_adapter/models.py:34,73,139,243` | **READY** |
| App read projection (deck/tags/scope) | `.../infrastructure/content/models.py:273` (`browser_cards`) | **READY** |
| Suspensions, burials, priorities | `.../content/models.py:774,826,529` | **READY** |
| Deck/group retention override | `.../content/models.py:142,567` | **READY** |
| RSD evaluator | `.../modules/content/rsd.py:253` | **READY** |
| Read-only scoped forecast | `.../modules/simulation/service.py` | **READY (precedent)** |
| Authoritative review submission | `.../modules/reviews/service.py:172`; `api.py:98` | **READY** |
| Conditional grade model `P(g\|S,D,R,state,step)` | — | **MISSING** |
| Global all-attempt capacity model | — | **MISSING** |
| Arbitrary-card MC simulator / policy search | — | **MISSING** |
| Library contracts and facade | Documentation only | **PARTIAL** |
| Populated-profile evidence | `data/library.sqlite` 0 bytes | **UNVERIFIED** |
| 25k-card performance | — | **UNVERIFIED** |

## 3. Audit drift

The 22 Nov audit is accurate at this commit. Every cited file exists; function-level references
match. Minor drift only:

| Audit claim | Verified | Note |
|---|---|---|
| `ports/scheduler_engine.py:14` | Class at `:15` | One-line offset |
| `engine.py:64,79,141,209` | Exact | `retrievability` is at `:162`; `retrievability_at` at `:209` |
| `elapsed.py:11` | Function at `:12` | One-line offset |
| `config.py:14` | Dataclass at `:15` | One-line offset |
| `models.py:34,73,139,243` | Exact | Presets, cards, review logs, settings |
| `reviews/service.py:172,624` | Exact | `submit`, `undo` |
| `reviews/api.py:98` | Exact | `POST /reviews` |
| `repositories.py:668` | Exact | `retention_counts` |
| `rsd.py:253` | Exact | `resolve_rsd_values` |
| `content/service.py:5693` | `reset_card` at ~`:5694` | See finding F-01 |
| `planning/service.py:262` | Exact | `replan`; module still imports `exam_revision` |
| `scheduler.rs:285`, `:91` | Exact | `review`, `advance_steps` |
| `memory.rs:205,221` | Exact | `retrievability`, `retrievability_at` |
| `params.rs:9` | Exact | `WEIGHT_COUNT = 21` |

## 4. Interface mapping

### 4.1 `MemoryModel` port — READY to wrap

The existing port is a direct match:

```python
SchedulerEngine.review(card, rating, at_utc, elapsed_study_days, elapsed_engine_days,
                       config, *, duration_ms=None, fuzzing=None) -> ReviewOutcome
SchedulerEngine.preview(card, at_utc, elapsed_study_days, elapsed_engine_days,
                        config) -> Mapping[Rating, ReviewOutcome]
SchedulerEngine.retrievability(card, at_utc, elapsed_engine_days, config) -> float
```

The library adapter must:

1. Compute elapsed counts with `fsrs_core.application.elapsed.elapsed_days(card, at, calendar)`.
   Never re-derive them.
2. Pass `fuzzing=False` for simulation and projection. `preview` already forces it off;
   `review` defaults to `config.enable_fuzzing`.
3. Map `ReviewOutcome` to the library `Transition` field-for-field. `ReviewOutcome` already
   carries before/after state, step, S, D, interval, and elapsed counts.
4. Use `apply_due_policy(outcome, calendar, at)` from `fsrs_core.application.due_policy` to
   obtain the due instant; do not re-implement due normalization.
5. Preserve the NEW semantics: `Card.state == NEW` requires `step == 0`, null S/D, null
   `last_review`, and `reps == 0` (`card.py:61-69`). The library DTO must normalize `step=0`,
   not `null`.

`retrievability` returns `0.0` for NEW or missing stability (`memory.rs:205`). This is the
defined terminal value for NEW cards; there is no `None` in the engine.

### 4.2 `PlanningMath` — reuse, do not reimplement

`ports/planning.py` exposes `next_interval`, `retrievability_at`, and `fuzz_bounds` as pure
functions. The greedy baseline and RSD evaluator should inject this port rather than duplicate
FSRS formulas.

### 4.3 `GradeModel` — reference implementation exists

`ForecastService._choose_rating` (`forecast_service.py:1235`) defines the current fallback:

- REVIEW: `P(Again) = 1 - R`; then a global Hard/Good/Easy split.
- NEW: global `first_rating_prob`.
- LEARNING/RELEARNING: step-transition matrix indexed by the last rating.

`SimulationProfile` (`domain/simulation.py`) supplies defaults copied from `fsrs 6.6.2`:
first-rating probabilities, review H/G/E split, learning/relearning transition matrices, and
deterministic `state_rating_costs`. `RustSimulationEngine.extract_profile` exists
(`simulation.py:259`) but **is not called anywhere in `fsrs_cards`**.

This is a state-aware fallback conditioned on `R`, not on `S`, `D`, or step beyond the state.
It satisfies the documented fallback requirement but not the conditional model `P(g|S,D,...)`.

### 4.4 `CostModel` — partial

No duration distribution is fitted. `SimulationProfile.state_rating_costs` gives deterministic
seconds per `(state, rating)`. `review_logs.duration_ms` is optional and unprofiled. A time
budget therefore needs an explicit fallback and quality warning (ADR-0015).

### 4.5 `ScheduleOptimizer` — absent

No existing policy-search implementation was found in either sibling. This remains the
library's core new work.

## 5. DTO mapping

| Library DTO field | Verified source | Status | Required treatment |
|---|---|---|---|
| `card_id` | `cards.card_id`; `browser_cards.card_id` | READY | Opaque UUID |
| `deck_id` | `browser_cards.deck_id`; `cards` has no deck | READY (join) | Join `browser_cards` or notes/decks |
| `tags` | `browser_cards.tags` JSON | READY (join) | Scope metadata only |
| `preset_id` | `cards.preset_id` | READY | Validate the preset exists |
| `state`, `step` | `cards.state`, `cards.step` | READY | NEW uses `step=0` |
| `stability`, `difficulty` | `cards.stability`, `difficulty` | READY | Null only for NEW |
| `due_at`, `last_review_at`, `created_at` | `cards.*` | READY | UTC-aware |
| `reps`, `lapses` | `cards.*` | READY | Do not treat as attempt budget |
| retention override | `cards.retention_override` → `decks.retention_override` → `groups.retention_override` → preset | READY | Resolve in adapter; carry source |
| effective retention | `browser_cards.retention` (denormalized) | READY | Use for display; recompute provenance |
| `suspended` | `card_suspensions`; `browser_cards.suspended` | READY | Exclude by default |
| `buried` | `card_burials`; `browser_cards.burial_until` | READY | Exclude unless explicitly allowed |
| `deleted` | no card-level soft-delete column found; `decks.deleted_at` exists | **PARTIAL** | Adapter pre-filters; verify note/card deletion path |
| `weight` | `card_priorities.priority` (1–5); `decks.priority_weight` | **PARTIAL** | User priority is not an objective weight; keep separate |
| `PresetConfig.parameters` | `presets.parameters` | READY | Exactly 21 finite values |
| `parameter_hash` | computed by `SchedulerConfig.parameters_hash` | READY | sha256 of weights, first 16 hex |
| learning/relearning steps | `presets.learning_steps`, `relearning_steps` (seconds) | READY | Convert to `timedelta` |
| `desired_retention` | `presets.desired_retention` | READY | Plus overrides above |
| `max_interval`, fuzz | `presets.maximum_interval`, `presets.enable_fuzzing` | READY | DTO must use a **boolean**, not a `fuzz_policy` enum |
| `new_per_day`, `reviews_per_day` | `presets.*` | READY | Application policy; **not** the optimizer budget |
| `ReviewObservation` fields | `review_logs.*` | READY | All audit fields present |
| `source_kind` | `review_session_items.source_kind` only | **PARTIAL** | Absent for stream reviews; mark unknown |
| `ExamScenario`, `ProgressLedger` | no app equivalent | NEW | Library-owned contracts |

**Conclusion:** the DTOs map cleanly with four corrections: include the `browser_cards` join,
treat `fuzz` as a boolean, separate user priority from objective weight, and mark
`source_kind` as optional/unknown.

## 6. Semantics confirmed

| Question | Verified answer |
|---|---|
| Study day | `StudyCalendar.study_day`: local date shifted back one day before `day_start_hour`; DST gaps move the boundary forward; 23h/25h days count as one step (`study_calendar.py:21-96`). |
| Elapsed rule | NEW → `(0,0)`; LEARNING/RELEARNING under 24 real hours → engine 0; otherwise study-day delta (`elapsed.py:12-27`). |
| All-attempt budget | `ReviewService.submit` claims NEW/REVIEW slots only; LEARNING/RELEARNING bypass; `ahead`/`filtered` sessions bypass via `bypass_claims` (`reviews/service.py:185-246`; `repositories.py:634-656`). Optimizer budget must count all. |
| Per-preset limits | `DailyLimits.new_per_day`/`reviews_per_day`; separate from the optimizer budget. |
| Two baselines | `NO_EXTRA_REVIEWS` = freeze state, project to exam; `CONTINUE_STANDARD_POLICY` = simulate normal scheduling. The app has no combined baseline field. |
| Review-time control | `SubmitReviewSchema` has no `at`; HTTP submissions use server `now` (`api.py:98-116`). |
| New cards | No candidate pool or first-learning model in the app. `SimulationProfile.first_rating_prob` is a global default, not a pool. Return `unsupported`/`insufficient_data`. |
| Staleness | Snapshot fingerprint from cards, presets, settings, scope, calendar, and log watermark. The app has `library_generation()` and plan staleness hooks as precedents. |
| Undo | `undo` removes the latest log row and restores the card (`reviews/service.py:624`). History is not append-only in practice. |
| Reset | `reset_card` sets NEW, `reps=0`, null S/D/last_review; logs are retained (`content/service.py:~5694`). See F-01. |

## 7. Findings by severity

### F-01 — Reset can block the next review (HIGH, confirmed by inspection)

`reset_card` sets `reps=0` while keeping prior logs. The next review writes
`sequence=card.reps` (`fsrs_core/application/review_service.py:195`) and the table enforces
`UNIQUE(user_id, card_id, sequence)` (`models.py:185-190`). A card reviewed before reset has a
log with `sequence=0`; after reset the next review retries `sequence=0`. `add()` only maps a
`log_id` conflict to `DuplicateReview`; other integrity errors become `ValidationError`
(`repositories.py:446-462`). The existing reset test asserts the card state only and never
reviews afterwards (`tests/integration/content/test_content_service.py:1920`).

**Impact:** a reset card may be unreviewable. **For the library:** treat reset as a memory-
episode discontinuity; never assume monotonic sequence. **For the app owner:** add a regression
test and decide the sequence policy. This is an application defect, not a library contract
change.

### F-02 — The app planning module still imports `exam_revision` (HIGH, integration)

`modules/planning/service.py:11-23` imports `ExamTarget`, `Planner`, etc. from `exam_revision`.
This is the code the new library replaces. Live integration must replace or bypass this
adapter and keep the application-owned plan persistence. Do not ship a library that depends on
`exam_revision`.

### F-03 — Terminal R for non-REVIEW states needs an explicit rule (MEDIUM)

`retrievability` returns `0.0` for NEW; the app RSD returns `None` for missing stability. The
optimizer must define terminal R for NEW/LEARNING/RELEARNING consistently. Proposed: use the
engine `retrievability` (0.0 for NEW) and report NEW cards separately. Record in ADR-0022 or a
new ADR.

### F-04 — Behavior model is a global fallback, not conditional (MEDIUM)

`_choose_rating` uses `R` and global H/G/E splits. It does not condition on S, D, step, or
history beyond state. This matches the documented fallback, but any claim of a personalized
grade model is unsupported until `extract_profile` is wired and calibrated.

### F-05 — `source_kind` is not on review logs (MEDIUM)

It exists only on `review_session_items`, and stream reviews have no session item. Behavior
training must treat source as optional/unknown and avoid selection bias assumptions.

### F-06 — No duration distribution (MEDIUM)

Time caps require a fallback. The only built-in cost model is deterministic
`state_rating_costs`. No profile of `duration_ms` exists (DB empty).

### F-07 — `browser_cards` is a projection (LOW/MEDIUM)

Deck, tags, suspension, burial, and effective retention are denormalized in `browser_cards`.
The snapshot adapter should use it for scope metadata but read authoritative memory state from
`cards` and presets. Validate the join and the projection's freshness.

### F-08 — DTO field corrections (LOW)

`fuzz_policy` → `enable_fuzzing: bool`; card priority ≠ objective weight; NEW `step=0`;
`parameter_hash` is computed, not stored on the preset row.

### F-09 — No performance evidence (LOW, unverified)

No benchmark exists. Do not assume 1,000 trajectories at 25k cards is cheap.

## 8. Proposed documentation corrections

Applied in this slice:

- `docs/architecture/02_CONTRACTS.md`: DTO corrections (fuzz boolean, priority separation,
  NEW step, `browser_cards` join, optional `source_kind`).
- `docs/architecture/03_DATA_MAPPING.md`: verified table/column names, `browser_cards`,
  suspension/burial/priority tables, reset finding.
- `docs/reference/audit-traceability.md`: verification status and the F-01 finding.
- `docs/PROJECT-INITIALIZATION-REPORT.md`: readiness matrix moved from AUDIT REPORTED to
  VERIFIED where confirmed; new risks.

Proposed, not applied (needs owner decision):

- ADR-0024: reuse `SimulationProfile`/`extract_profile` and `PlanningMath`; do not reimplement.
- ADR-0025: snapshot extraction uses `browser_cards` + `cards`/`presets`; adapter lives in
  `fsrs_cards`.
- App-side ADR for the reset/sequence policy (F-01).

## 9. First implementation slice plan — SLICE-01

**Objective:** a read-only vertical slice: package skeleton, versioned contracts, FSRS adapter,
no-review RSD evaluator, and greedy baseline. No optimizer, no UI, no writes.

**Files:**

```text
pyproject.toml
src/fsrs_exam_optimizer/__init__.py
src/fsrs_exam_optimizer/api.py
src/fsrs_exam_optimizer/contracts/{__init__,dto,errors,validation,version}.py
src/fsrs_exam_optimizer/ports/{__init__,memory,behavior,cost,optimizer}.py
src/fsrs_exam_optimizer/domain/{__init__,calendar,budgets,objective,snapshot}.py
src/fsrs_exam_optimizer/adapters/fsrs_core_memory.py
src/fsrs_exam_optimizer/simulation/{__init__,terminal}.py
src/fsrs_exam_optimizer/optimizers/{__init__,greedy}.py
src/fsrs_exam_optimizer/orchestration/{__init__,planning}.py
tests/conftest.py
tests/unit/test_calendar.py
tests/unit/test_budgets.py
tests/unit/test_contracts.py
tests/contract/test_two_engines.py
tests/contract/test_dto_roundtrip.py
tests/parity/test_fsrs_transitions.py
tests/parity/test_retrievability.py
tests/integration/test_no_review_evaluator.py
tests/integration/test_greedy_budget.py
tests/integration/test_no_writes.py
```

**Tests and acceptance:**

| Test | Acceptance |
|---|---|
| `test_fsrs_transitions` | For all 4 ratings × NEW/LEARNING/REVIEW/RELEARNING, compare state/step/S/D/interval to `RustFsrsEngine` at the pinned commit; exact floats within documented tolerance |
| `test_retrievability` | Match `resolve_rsd_values` for REVIEW cards at a target study day; NEW yields 0.0 or the documented terminal policy |
| `test_fsrs_transitions` calendar cases | 0 elapsed engine days, day-start cutoff, DST spring/fall, empty/multi-step presets, max interval |
| `test_no_review_evaluator` | `ΣR` baseline equals the app RSD sum; no actions; empty plan |
| `test_greedy_budget` | No day exceeds attempt cap; learning/relearning attempts counted; blackout day yields no actions |
| `test_no_writes` | Input DTOs and a sentinel store are unchanged after evaluation |
| `test_two_engines` | Greedy and a reference/null engine satisfy the same `ScheduleOptimizer` contract |
| `test_dto_roundtrip` | JSON serialization preserves IDs, timestamps, and nulls; `schema_version` is enforced |
| `test_calendar` | Study-day and DST rules match `StudyCalendar` |
| `test_budgets` | Negative/NaN caps rejected; all active caps enforced simultaneously |

**Verification commands (once the package exists):**

```powershell
uv sync
uv run ruff check .
uv run mypy src
uv run pytest tests/unit tests/contract -q
uv run pytest tests/parity -q
```

**Exit:** parity and no-write tests pass; baseline and greedy plans are feasible; the contract
passes with two engines. Then stop for owner review before SLICE-02.

## 10. Open decisions surfaced

- ADR-0011 baseline prominence (unchanged).
- ADR-0012 fuzz: simulation should use `fuzzing=False`; confirm the environment-sensitivity
  variant later.
- ADR-0015 time admission: no distribution; fallback policy needed.
- ADR-0016 new cards: no pool; keep gated.
- ADR-0018 compute budget: benchmark in SLICE-05/08.
- ADR-0022 exam resolution: day-level RSD is the only verified path.
- New: terminal R for NEW cards (F-03).
- New: reset/sequence policy (F-01, app-owned).

## 11. Declaration

No production files, sibling repositories, databases, or user data were modified. No review was
submitted. No expensive run was performed. The application database remains 0 bytes and was not
opened.
