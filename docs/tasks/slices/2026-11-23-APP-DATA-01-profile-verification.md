---
title: "APP-DATA-01 — verify the active app profile is populated"
summary: "Correct the 0-byte database claim: the active backend database is populated and meets the calibration minimum."
status: "Complete"
date: "2026-11-23"
---

# APP-DATA-01 — verify the active app profile is populated

- **Date:** 2026-11-23
- **Objective:** Recheck the recurring claim that the `fsrs_cards` database is empty, because
  the user reports an active default profile with learning and review repetitions.
- **Result:** The active backend database **is populated**. Earlier reports inspected a
  different, root-level SQLite file that remains 4 KiB.
- **Out of scope:** enabling real fitting, writing to the app database, or changing app code.

## Why the earlier reports said "0 bytes"

`apps/api` resolves its default database as `sqlite+pysqlite:///data/library.sqlite` relative
to its own working directory, i.e. **`apps/api/data/library.sqlite`** (also documented in
`.env.example` and `apps/api/alembic.ini`). The audit and several earlier checks looked at
**`D:\_Projects\fsrs_cards\data\library.sqlite`**, the repo-root file created when a script is
run from the repo root. That root file exists but is still empty.

| File | Size | Role |
|---|---|---|
| `apps/api/data/library.sqlite` | **7,094,272 bytes** (modified 2026-11-23 17:23) | **Active backend database** |
| `data/library.sqlite` (repo root) | 4,096 bytes (modified 2026-11-23 04:57) | Empty root-level default used by scripts run from the repo root |

The active file reports Alembic revision `0052_optimizer_session_mode`, matching the app pin
`7673faf`; it is not a stray fixture.

## Populated contents (aggregate only)

Read-only queries only; no user name, email, note text, tags, or card content was read.

| Table | Rows |
|---|---|
| `users` | 1 (local) |
| `cards` / `notes` / `decks` | 287 / 184 / 15 |
| `review_logs` | **193** |
| `review_sessions` / `review_session_items` | 56 / 485 |
| `presets` | 1 (`Default`, FSRS parameters, `enable_fuzzing=1`) |

Review-log range: **2026-11-01 → 2026-11-23**, 43 distinct cards, 12 study days.

| Dimension | Counts |
|---|---|
| Ratings | Again 45 / Hard 2 / Good 115 / Easy 31 |
| States before | NEW 43 / LEARNING 66 / REVIEW 78 / RELEARNING 6 |
| Missing `stability_before` | 43 (the NEW rows) |
| Missing `step_before` | 78 (the REVIEW rows) |
| Missing `duration_ms` | 29 |

## Readiness check

The app's read-only readiness script (`apps/api/scripts/calibrate_exam_model.py`, which maps
`review_logs` through the library's `sort_observations`/`split_reset_episodes`) reported:

- total observations: **193**
- episodes: 43 (one per reviewed card)
- reset episodes: 0; post-reset excluded: 0
- eligible observations: **193**
- minimum check (`minimum_observations=50`): **met**
- warning: `real_fitting_gated` — the library still refuses `source="real"` until SLICE-07B.

## Consequences

- SLICE-07B is **no longer blocked by missing data**. The blocker is now the library-side
  decision/implementation that enables `source="real"` and a real-corpus reader.
- The sample is small (193 observations, 43 cards, 23 days). A per-user fit is possible and
  meets the current minimum, but it will carry wide uncertainty; do not overclaim.
- ADR-0036 remains valid: the external Anki corpus is still useful independent evidence, and
  the app database now also supplies real `fsrs_cards` observations.
- Historical slice records and the 22 Nov audit statement are retained as written; this record
  is the correction.

## Privacy and handling

- Opened with `mode=ro`; no write occurred. No WAL checkpoint or mutation.
- Only aggregate counts are recorded here. The user identifier, display name, email, and
  password hash were not read.

## Commands executed

```powershell
# path and size check
ls apps/api/data/library.sqlite; ls data/library.sqlite

# aggregate SQL (read-only URI), then:
cd apps/api
uv run python scripts/calibrate_exam_model.py --user-id <uuid> \
  --database-url "sqlite+pysqlite:///D:/_Projects/fsrs_cards/apps/api/data/library.sqlite"
# total 193; eligible 193; reset_episodes 0; minimum 50 met
```

## Status

**Complete.** The active app profile is populated; the "0 bytes" claim is corrected to the
root-level default file.
