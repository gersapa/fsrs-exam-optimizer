---
title: "ADR-0027 — Sibling pins updated to fsrs-full 0.4.0"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0027 — Sibling pins updated to `fsrs-full` 0.4.0

- **Status:** Accepted
- **Date:** 2026-11-22

## Context

The owner updated both integration targets after SLICE-00:

- `fsrs_cards` — `master` @ `37ba5885dff67c58547901ff5ad5c3f9d02626d2`
- `fsrs-full` — `master` @ `70d897e36d4119962e2a514789a2f85256bf48f3`, version `0.4.0`

`fsrs_cards` now requires `fsrs-full>=0.4.0` and keeps the editable path dependency. No
manifest in either sibling references this repository; they remain read-only upstream
dependencies.

## Decision

Adopt `fsrs_cards@37ba588` and `fsrs-full@70d897e` (0.4.0) as the verified integration pins.
Re-run parity and contract tests against them. The `SchedulerEngine` and `PlanningMath` port
signatures are unchanged.

## Consequences

- The `RustFsrsEngine` now caches native handles per `SchedulerConfig`; one engine instance per
  process is expected. `with_retention` returns the same object when the value is unchanged.
- `retrievability` uses the cached `factor`; `retrievability_at` recomputes it from decay.
  Parity tests must compare both paths.
- Review-log canonical ordering is `(review_time, sequence, log_id)`; the library adopts it.
- F-01 (reset/sequence) and F-02 (`exam_revision` import) remain open.
