---
title: "ADR-0036 — External same-user Anki corpus for behavior calibration"
status: "Accepted"
date: "2026-11-23"
---

# ADR-0036 — External same-user Anki corpus for behavior calibration

- **Status:** Accepted (2026-11-23)
- **Context:** ADR-0019 (per-user `fsrs_cards` calibration), ANKI-00 coverage, ADR-0003
  (authoritative FSRS engine).
- **Decision owner:** user.

## Context

The application database is still effectively empty, so no `fsrs_cards` history exists to fit
the grade model. The user has an Anki collection (`GermanSP`, Anki 26.09.4) with:

- 27,240 revlog rows; 23,542 usable scheduled reviews after excluding cram and rescheduled rows;
- FSRS enabled (`fsrs=true`) with 2,353 cards carrying `s`/`d` state;
- the user's estimate that FSRS was enabled around the end of 2024 or start of 2025, matching
  the increase in review frequency;
- no January 2025 reviews; **10,862 usable reviews since 2025-01-01** across 2,493 cards.

Anki is a different application with a different scheduler history (2011–2026, spanning SM-2
and FSRS eras). It must not be treated as `fsrs_cards` personalization or used to fit FSRS
memory transitions.

## Decision

Allow the same user's Anki history as a **labelled external behavior corpus**.

- **Primary external window:** reviews since **2025-01-01** (FSRS-era estimate). Complete usable
  history is reported as a **sensitivity** comparison, not silently mixed into the primary.
- **Label:** `external_corpus_calibration`; `personalized=false`; never called
  `fsrs_cards`-personalized.
- **Allowed targets:** grade distributions, learning/relearning episode behavior, and review
  duration distributions.
- **Forbidden targets:** FSRS stability/difficulty transitions, the retention curve, or any
  change to the authoritative `fsrs_full` engine.
- **No cross-user pooling.** This is the same user's own history.
- Usable rows are revlog types 0/1/2 with ratings 1–4; cram and rescheduled rows are excluded.
- The collection is read-only; processing uses an ignored local copy with no note text, card
  content, tags, or deck names in reports or committed files.
- Full-history results must carry an era-mixing warning; the primary result uses the FSRS-era
  window.

## Consequences

- The library gains an `external` calibration source/label; `fit_grade_model(source="real")`
  remains refused.
- Anki tooling lives under `scripts/` (not the library package) to preserve the no-`sqlite3`,
  no-storage import boundary.
- Results remain model-based and labelled; no real `fsrs_cards` validation claim follows from
  Anki data.
- If the user later confirms a different FSRS-enable date, the external window is re-run; no
  contract change is needed.

## Evidence

- [`../tasks/slices/2026-11-23-ANKI-00-coverage.md`](../tasks/slices/2026-11-23-ANKI-00-coverage.md)
- ANKI-01/ANKI-02 records for the importer and calibration comparison.

## Correction (2026-11-23)

The context statement that the application database is effectively empty was wrong: the audit
inspected the root-level `data/library.sqlite`. The active backend database is
`apps/api/data/library.sqlite` and is populated with reset-safe `fsrs_cards` history (see
[APP-DATA-01](../tasks/slices/2026-11-23-APP-DATA-01-profile-verification.md)). This decision
stands on its own: the external corpus remains a labelled, same-user evidence source, and no
FSRS fitting or cross-user pooling is permitted. Real `fsrs_cards` calibration is a separate
SLICE-07B track.
