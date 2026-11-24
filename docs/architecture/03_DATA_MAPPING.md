# 03 — Existing data, mapping, and extraction

**Evidence status:** The 22-Nov-2026 source-agent audit reports the following source locations and capabilities. They must be re-verified against the checked-out repository; the audit workspace lacked populated review data. See [`../reference/audit-traceability.md`](../reference/audit-traceability.md) and the original HTML report.

## Source-to-neutral-contract mapping

| Library field | Audit-reported FSRS Cards source | Required treatment |
|---|---|---|
| Card ID, deck/preset, state/step | `cards.card_id`, deck metadata, `preset_id`, `state`, `step` | Normalize to opaque immutable ID and enum; validate unique in scope |
| S, D | `cards.stability`, `cards.difficulty` | Present in REVIEW; can be null in NEW; preserve floating precision |
| Due/last review | `cards.due`, `cards.last_review` | UTC-aware datetimes; preserve study-day semantics |
| Review counts/lapses | `cards.reps`, `cards.lapses` | Not equivalent to number of distinct cards or consumed app daily slots |
| Exclusions | suspensions, burials, soft delete flags, scope tags | Filter by scenario policy; do not silently include blocked cards |
| Per-card retention | card override → deck override → preset | Carry effective setting and provenance |
| FSRS-6 parameters | `presets.parameters`, 21-element JSON | Per-preset snapshot; version/hash; no global assumption |
| Steps and scheduling | preset learning/relearning seconds; max interval, fuzz | Model exact deterministic step rules and due normalization |
| User calendar | `user_settings.timezone`, `day_start_hour` | Use existing `StudyCalendar`, including DST |
| Review observation | `review_logs` rating, timestamps, state/step/S/D before/after | Preserve individual row order (timestamp/sequence/id), do not aggregate prematurely |
| Actual elapsed | `elapsed_study_days`, `elapsed_engine_days` | Use stored engine inputs; do not reconstruct inaccurately |
| Scheduled interval | `scheduled_interval_days/seconds` | Post-review due interval; historical *prior* due may be partial |
| Review duration | `duration_ms` optional | Report coverage; use fallback if time optimization requested |
| Parameter metadata | `preset_version`, `parameters_hash` | Full old weight vector may not exist after manual edits |
| Session context | `review_session_items.source_kind` for session rows | Stream/manual provenance incomplete; mark unknown |
| RSD | `resolve_rsd_values` with `retrievability_at` | Baseline under no intervening reviews; not a final optimized schedule evaluator |

### External Anki corpus (ANKI-00–02, ADR-0036)

A user's Anki `revlog` may serve as a **labelled external** behavior corpus when the app's own
history is unavailable. ADR-0036 accepts this for the same user only, with no cross-user
pooling, no FSRS stability/difficulty or retention fitting, and no `fsrs_cards` personalization
claim.

- `scripts/anki_coverage.py` — read-only aggregate coverage; never reads note text, card
  content, tags, or deck names.
- `scripts/anki_observations_lib.py` — maps usable revlog rows (types 0/1/2, ratings 1–4) to
  canonical `ReviewObservation` rows with `source_kind="anki_external"`.
- `scripts/anki_calibrate.py` — runs `calibrate_grade_model(..., source="external")` for the
  primary 2025-01-01 window and a full-history sensitivity.

The primary window reported 10,862 observations (test log loss 1.3226, Brier 0.7075); full
history reported 23,542 (1.3678, 0.7389), so era mixing is reported separately rather than
silently merged. Results carry the `external_corpus_calibration` label and
`personalized=false`. See
[`tasks/slices/2026-11-23-ANKI-02-external-calibration.md`](../tasks/slices/2026-11-23-ANKI-02-external-calibration.md).
ANKI-03 adds `scripts/anki_duration.py` and `fit_duration_model` for exploratory
per-state/rating duration summaries. It is descriptive only: no time admission, no scheduling
change, and its p90 values are capped by the recording ceiling.

### Real per-user app history (SLICE-07B, ADR-0037)

`scripts/app_observations_lib.py` reads the active app database (`review_logs`) with `mode=ro`
and maps rows to canonical `ReviewObservation` values; `scripts/app_calibrate.py` fits
`calibrate_grade_model(..., source="real")`. The report is labelled
`personalized_calibration`, `personalized=true`, and carries a single-user/sample-size
warning. At the SLICE-07B run: 195 observations across 43 cards, 0 reset episodes, test log
loss 1.2373 / Brier 0.6849. This is a behavior-model fit for this user only — never a
population model, cross-user pooling, or FSRS transition calibration. See
[`tasks/slices/2026-11-23-SLICE-07B-real-calibration.md`](../tasks/slices/2026-11-23-SLICE-07B-real-calibration.md).

`scripts/real_model_sensitivity.py` runs the four-policy comparison twice on an exported app
snapshot/scenario — once with the fallback model, once with the real fitted model — and emits a
labelled `personalized_model_sensitivity` aggregate. It is a pilot sensitivity check, never the
primary `E_D − E_B` or a policy-superiority claim; `PolicyComparison.run_id` now includes the
grade-model identity so the two runs are distinct. See
[`tasks/slices/2026-11-23-REAL-SENSITIVITY-01.md`](../tasks/slices/2026-11-23-REAL-SENSITIVITY-01.md).

## Verified schema notes (2026-11-22, SLICE-00)

At `fsrs_cards@37ba588` (historical) and `fsrs-full@5e3910e` (0.4.1):

> **Current app pin (2026-11-24):** `fsrs_cards` is at `master` @ `915acdb` (source pin
> `7673faf`, ADR-0035; optimizer ref `8ac6ed0`, ADR-0040;
> schema 52, Alembic `0054_exam_grade_models`; reset-safe review sequences, F-01; opt-in
> model and persisted provenance). The
> notes below were verified at `37ba588` and are retained as historical evidence; reconfirm the
> cited paths at the current pin before relying on them.

- Authoritative memory state and `preset_id` are in `cards`; `cards` has **no** `deck_id` or
  tags column.
- `browser_cards` is the denormalized read projection for `deck_id`, `tags`, `suspended`,
  `burial_until`, effective `retention`, and display fields. Use it for scope, but read S/D
  and due from `cards`.
- `card_suspensions`, `card_burials`, and `card_priorities` are separate tables;
  `decks.retention_override` and `groups.retention_override` sit above the preset override.
- Effective retention resolves as card override → deck/group override → preset
  (`fsrs_core/application/effective_config.py:18`).
- `presets` stores `enable_fuzzing` as a boolean, plus `new_per_day`/`reviews_per_day`.
- `review_logs` matches the audit field list exactly. `source_kind` is **not** on the log; it
  is on `review_session_items` and is absent for stream reviews.
- The canonical review-log order is `(review_time, sequence, log_id)`, shared by every app
  reader (`infrastructure/fsrs_adapter/review_order.py`). Use it in the adapter; the library
  mirrors it with `sort_observations` and segments resets with `split_reset_episodes` (F-10).
- `sequence` equals `card.reps` at insert. `reset_card` sets `reps=0` without deleting logs,
  so the next review can collide with the unique `(user_id, card_id, sequence)` key. Treat a
  reset as an episode discontinuity, segment history there, and do not assume monotonic
  sequence across episodes.
- The **active** application database is `apps/api/data/library.sqlite` (see APP-DATA-01):
  193 reset-safe review logs across 43 cards, 2026-11-01 → 2026-11-23, plus 287 cards, 184
  notes, 15 decks, one local user, and one `Default` preset. The root-level
  `data/library.sqlite` is a separate, empty default used by repo-root scripts.

## Review history details
The audit reports that all real review submissions go through the authoritative review service and log one row per successful submit. States `NEW`, `LEARNING`, `REVIEW`, `RELEARNING` and ratings 1–4 are recorded with before/after S and D, step transitions, timestamp and elapsed study/engine days. Same-day and pre-due actions are supported.

**One attempt** = one submitted review rating. Serving/viewing/editing a card alone does not count. The legacy per-preset daily claim counts only certain NEW/REVIEW submissions, while LEARNING/RELEARNING and ahead/filtered activity can bypass claims; new optimizer budgets must count all submitted attempts.

## Relearning-episode derivation
- A REVIEW card rated Again typically marks a **lapse**; transition to RELEARNING if preset has steps.
- Subsequent rows with RELEARNING state belong to the episode until `state_after=REVIEW`. Use sequence+timestamps+state/step, and identify incomplete episodes as censored rather than falsely assigning short costs.
- Default one relearning step noted by audit: Again/Hard remain on step; Good/Easy can graduate; with multiple steps, Again resets, Hard holds, Good advances, Easy graduates. **Verify actual transition code for preset specifics.**
- A preset with **empty relearning steps** may return directly to REVIEW and schedule a new interval after Again. Do not invent additional learning attempts.
- Keep same-day minute-level scheduled due, step number and actual time; day-level rollup must not skip steps.
- Card reset can break sequence continuity; detect discontinuities, do not assume every earlier log belongs to the current memory episode.

## Real-data profiling report (first execution on populated library)
Generate an offline **read-only** report for the user's chosen scope:
- cards count by state, preset, deck, suspension/burial and non-null S/D.
- logs count, date range, by rating and by state; lapses and completed/incomplete relearning episodes.
- proportion with non-null duration; duration distribution by rating/state; extreme values.
- per-preset weight hash/version coverage; rate of manual edits if detectable.
- retrievability/grade calibration counts by R bins and review state; low-R / high-D sparsity.
- possible resets, missing log tails, imports, deleted history, timestamp or sequence conflicts.
- unique supported first-learning events / candidate new-card pool size.
- privacy-safe aggregated output only, not card text or patient information.

The active profile has been profiled read-only (APP-DATA-01): 193 observations, 43 cards, no
reset episodes, ratings Again 45 / Hard 2 / Good 115 / Easy 31. The sample meets the
50-observation minimum but is small; report uncertainty and do not generalize fitted
probabilities beyond this user.

## Historical data reliability
- **Undo:** may remove the latest log; this is valid user intention but affects past observations.
- **Permanent deletion:** removes cards and logs; soft delete generally preserves rows.
- **Reset:** sets card back to NEW without a reset-event log. Audit raised potential `(user,card,sequence)` collision after reset; explicitly test before depending on uninterrupted episode sequencing.
- **Manual preset changes:** logs have weight hash/version but not always full historical vectors. Compute exact historical R only when weight reconstruction is possible; otherwise segment stable-hash periods or mark approximated.
- **Schedule changes:** current due can be changed without a corresponding review. Prior due is not always reconstructable; avoid treating current due as original due at a historical grade.
- **Imports:** imported logs or new cards may lack full prior history. Check provenance, not only row counts.
- **Selection bias:** due-based historical observations are concentrated near target retrievability; off-policy early/late simulated reviews may extrapolate.
- **Duration:** only optional; time constraint requires explicit fallback/quality warning.

## Extraction plan
1. Main app authenticates and applies scope/exclusion rules.
2. Chunk card reads (the audit reports a 400-ID pattern in `list_rsd_inputs`); avoid giant `IN` lists.
3. Join exact per-card preset and effective retention settings; map to neutral snapshots.
4. Read review logs in streaming/page order for training and episode reconstruction; never load all raw logs into the interactive request memory if large.
5. Compute/bind snapshot fingerprint from card/preset revisions, allowed scope, calendar and log watermark; include model artifact version and schema version separately.
6. Pass **read-only** DTOs to the independent library; no ORM/session object must cross the boundary.
7. Return warnings for incomplete histories and model domains with low support.

## Audit-only metrics vs operational fields
Historical observations are facts. Stability/difficulty are **estimates produced by FSRS** and change on reviews; RSD is a model forecast, not persisted ground truth. Grade probabilities, learned review-cost distributions, and policy values are **derived model artifacts**, not raw data fields to store on each historical log.
