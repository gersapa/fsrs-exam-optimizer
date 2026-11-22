---
title: "ADR-0023 — Integrate with local siblings; supersede exam_revision"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0023 — Integrate with local siblings; supersede `exam_revision`

- **Status:** Accepted
- **Date:** 2026-11-22

## Context

The library must be built against the concrete repositories the application actually uses,
not against a generic or online FSRS-6. An earlier deadline planner (`exam_revision`) exists
but is being replaced by this library.

## Decision

- Application and data source: `D:\_Projects\fsrs_cards`.
- FSRS-6 engine: `D:\_Projects\Kuremo\fsrs-full` (`fsrs_core`), `master` @ `6c2670a` as of
  2026-11-22.
- `D:\_Projects\Kuremo\exam_revision` is **out of scope and superseded**. Do not import,
  copy, or depend on it.
- Both siblings are read-only editable path dependencies; CI pins commits that match the
  committed lockfile.

## Consequences

- Phase 0 verification inspects these two checkouts and records drift from the audit.
- The consumer adapter lives in `fsrs_cards`, not in this library.
- References to `exam_revision` in older documents are historical only.
