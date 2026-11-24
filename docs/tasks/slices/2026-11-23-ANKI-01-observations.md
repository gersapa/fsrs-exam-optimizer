---
title: "ANKI-01 — Anki revlog to ReviewObservation importer"
summary: "Read-only importer that maps usable Anki reviews to canonical external ReviewObservation rows."
status: "Complete"
date: "2026-11-23"
---

# ANKI-01 — Anki revlog to ReviewObservation importer

- **Date:** 2026-11-23
- **Objective:** Turn the same user's Anki review history into canonical
  `ReviewObservation` rows for an **external** behavior corpus, without touching the live
  collection or reading personal content.
- **Requirement IDs / ADRs:** REQ-BEH-001, ADR-0003, ADR-0036.
- **Workstream / owned paths:** `scripts/`, `tests/unit/`, documentation.
- **Out of scope:** model fitting, FSRS stability/difficulty reconstruction, cross-user
  pooling, and any write to the Anki profile.

## Files

- `scripts/anki_observations_lib.py` — `extract_observations(collection, *, since=None,
  timezone="UTC", day_start_hour=4)`.
- `tests/unit/test_anki_observations.py` — 3 synthetic tests (state/step inference,
  `since` filter, missing collection).
- Kept under `scripts/` so the library package keeps its no-`sqlite3`, no-storage import
  boundary enforced by the architecture gate.

## Mapping rules

| Field | Rule |
|---|---|
| Rows used | `revlog.type` 0/1/2 and `ease` 1–4 only; cram (`type` 3) and manual reschedule (`type` 4) excluded |
| `review_time` | `revlog.id` epoch milliseconds, UTC |
| `study_day` | `FsrsCalendar(timezone, day_start_hour)`; default UTC, day start 04:00 |
| `rating` | `ease` 1–4 → `AGAIN/HARD/GOOD/EASY` |
| `state_before` | First in-window row: type 0 → `NEW`, else the type's state. Later: type 0 → `LEARNING`, 1 → `REVIEW`, 2 → `RELEARNING` |
| `step_before` | 0 on entry to learning/relearning; increments on consecutive same-type rows; `None` in review |
| `state_after` | The following row's type state, else the current type's state |
| `elapsed_study_days` | Calendar study-day difference from the previous in-window review; 0 for the first row |
| `scheduled_interval_days` | Positive `ivl` (days); negative learning intervals (seconds) are not decoded |
| `duration_ms` | `revlog.time` milliseconds |
| `log_id` / `card_id` / `sequence` | `revlog.id`, `revlog.cid`, zero-based position within the card |
| `source_kind` | `anki_external` |

Rows are returned through `sort_observations`, giving the canonical
`(review_time, sequence, log_id)` order and the F-10 reset-episode guardrail inputs.

## Privacy and handling

- The source profile `GermanSP` was copied read-only into the git-ignored `local/anki/`
  folder; `collection.anki2` is opened with `mode=ro&immutable=1`.
- The importer reads only `revlog` columns. It never reads note text, card content, tags,
  deck names, or `cards.data`.
- No observation rows or card identifiers are printed or committed; only aggregate results
  appear in this record and in `local/anki/calibration.json` (git-ignored).

## Results (aggregate only)

Primary window `2025-01-01` onward:

| Metric | Value |
|---|---|
| Imported observations | **10,862** |
| `state_before`: NEW / LEARNING / REVIEW / RELEARNING | 2,221 / 3,152 / 3,788 / 1,701 |
| Ratings: Again / Hard / Good / Easy | 3,068 / 974 / 3,379 / 3,441 |
| Non-zero elapsed days | 5,275 |
| Positive scheduled intervals | 6,793 |
| Rows with duration | 10,862 |

Full usable history: **23,542** observations (NEW 4,109 / LEARNING 5,595 / REVIEW 9,635 /
RELEARNING 4,203), matching ANKI-00's usable count exactly.

## Tests and commands executed

```powershell
uv run pytest tests/unit/test_anki_observations.py
# 3 passed
uv run ruff check .
# All checks passed!
uv run mypy src
# Success: no issues found in 51 source files
```

## Known limitations

- Anki does not store per-review FSRS S/D; those fields stay `None`. The corpus is behavior
  data, not an FSRS transition calibration.
- The FSRS-enable instant is not recorded in the collection. A `since` cutoff can split a
  card's history, so the first in-window row is inferred from its revlog type and may be
  labelled `NEW` when a card was introduced just before the cutoff.
- Learning intervals are stored by Anki as negative seconds; only positive day intervals are
  mapped. `elapsed_study_days` is 0 for each card's first in-window row.
- `state_before`/`step_before` are reconstructed from the revlog, not read from Anki's
  per-review memory state.

## Status

**Complete.** The importer produces the labelled external corpus consumed by ANKI-02.
