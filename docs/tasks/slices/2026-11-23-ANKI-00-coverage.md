---
title: "ANKI-00 — aggregate Anki collection coverage"
summary: "Read-only coverage tool and report for the GermanSP Anki collection."
status: "Complete"
date: "2026-11-23"
---

# ANKI-00 — aggregate Anki collection coverage

- **Date:** 2026-11-23
- **Objective:** Determine whether the user's Anki collection is large and clean enough to
  serve as an **external behavior corpus**, without reading personal content or touching the
  live files.
- **Scope:** a reusable read-only coverage tool, synthetic tests, and an aggregate report on a
  local copy.
- **Out of scope:** importing observations, fitting a model, and any calibration decision.

## Privacy and handling

- Source: the GermanSP profile collection, copied read-only into the repo's ignored
  `local/anki/` folder. Source and copy SHA-256 match:
  `4d3a6637ac0caa576408f8a7f36a80036d4d4b07ec46b65929b18162eabfc11e`.
- The real Anki files were not modified.
- The report reads only `revlog`, `cards.data` keys, selected `config` flags, and schema
  metadata. It never reads note text, card question/answer, tags, or deck names.
- The copy and the generated report are git-ignored; neither is committed.

## Tool

- `scripts/anki_coverage.py` — CLI: `--collection PATH [--output PATH]`.
- `scripts/anki_coverage_lib.py` — `collect_coverage()` opens the file with
  `mode=ro&immutable=1` and returns aggregates.
- `tests/unit/test_anki_coverage.py` — 4 synthetic tests: aggregates, scheduler mismatch,
  missing revlog, missing file.
- The tool lives outside the library package so the production package keeps its no-storage,
  no-`sqlite3` import boundary (the architecture gate enforced this).

## Coverage result

| Metric | Value |
|---|---|
| Schema / collection created | Anki schema 18; 2012-03-27 |
| Cards / reviewed cards | 54,494 / 4,111 |
| Revlog rows / date range | 27,240; 2011-10-18 → 2026-11-12 |
| Usable scheduled rows (types 0/1/2) | **23,542** |
| Excluded: cram / rescheduled | 3,509 / 189 |
| Duplicate revlog IDs / unknown types | 0 / 0 |
| Learning / review / relearning | 9,704 / 9,635 / 4,203 |
| Ratings: Again / Hard / Good / Easy | 6,039 / 1,576 / 10,162 / 9,274 |
| Reviews since 2025-08-01 | **9,474** across 2,212 cards |
| Reviews since 2026-01-01 | **2,256** across 567 cards |
| Cards with FSRS `s`/`d` state | 2,353 |
| Cards with non-empty data | 2,466 |

Configuration: `rollover=4`, `fsrs=true`, `fsrsShortTermWithStepsEnabled=false`,
`schedVer=2`, `sched2021=true`, `lastFsrsOptimize=5332`.

## Findings and warnings

- The collection is **large enough** for a behavior corpus, especially the 2025-08 onward
  window (~9.5k usable reviews, 2.2k cards).
- **FSRS-era boundary is not recorded.** FSRS is enabled and 2,353 cards carry S/D state, but
  the collection does not store when FSRS was enabled.
- **Scheduler mismatch:** `fsrs=true` while `schedVer=2` (not 3). Confirm the era before
  treating all recent reviews as FSRS-scheduled.
- Cram and manual-reschedule rows are excluded; they are not observations.
- Anki data can support **grade/relearning/duration behavior** calibration only, never FSRS
  stability/difficulty or retention fitting.

## Next decisions

1. **ADR-0036 (proposed):** allow same-user Anki history as a labelled **external** behavior
   corpus, with no cross-user pooling and no FSRS parameter fitting.
2. **Era cutoff:** 2025-08-01 onward (9,474 reviews), 2026-01-01 onward (2,256), or a
   user-confirmed FSRS-enable date.
3. Then ANKI-01 (importer to `ReviewObservation`) and ANKI-02 (calibration comparison).

## Commands and actual results

```powershell
uv run python scripts/anki_coverage.py --collection local/anki/collection.anki2 --output local/anki/coverage.json
uv run pytest tests/unit/test_anki_coverage.py tests/architecture -q   # 13 passed
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                             # 568 passed
```

## Status

**Complete.** The collection is viable as an external corpus; calibration remains a decision.
