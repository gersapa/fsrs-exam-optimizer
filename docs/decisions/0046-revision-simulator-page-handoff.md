---
title: "ADR-0046 — Revision Simulator supersedes the application Exam Planner"
status: "Accepted"
date: "2026-11-29"
---

# ADR-0046 — Revision Simulator supersedes the application Exam Planner

- **Status:** Accepted (2026-11-29); the application-side change is owned by the `fsrs_cards`
  workstream and is not implemented here.
- **Companions:** ADR-0044 (engine), ADR-0045 (synthetic inputs),
  [`docs/tasks/REVISION-SIMULATOR-HANDOFF.md`](../tasks/REVISION-SIMULATOR-HANDOFF.md).

## Context

The user has decided that the application's current Exam Planner page is to be discarded. Its
replacements are:

- a **Revision Simulator** page in the `fsrs_cards` workbench, backed by
  `run_revision_simulation`; and
- removal of the app's `exam_planning` and `exam_compare` modules, the `examPlanner` panel and
  activity, and the persisted `ExamPlanRecord`.

This repository is the optimizer library. Its CLAUDE.md marks both sibling checkouts read-only
and assigns implementation to the owning workstream, so the page and the removal are a handoff,
not code here.

## Decision

1. The library delivers the engine, the typed request/result envelope, the JSON Schemas, and
   the handoff document. It does not edit `fsrs_cards`.
2. The handoff names the exact files, the new activity and panel wiring, the background-job
   requirement for the process pool, and a dependency audit before deleting the planner. The
   audit is mandatory: `modules/sessions/api.py` uses optimizer replan, and app ADRs
  0188/0190/0191 record the opt-in and plan provenance.
3. Deletion is **all-or-nothing per feature**: the page may ship before the old planner is
   removed, but once removed, no page may still call `/v1/exam-plans`.

## Consequences

- The library's capability list changes; the app's does not, until the app workstream runs.
- Any app data migration that drops `ExamPlanRecord` needs its own app ADR and Alembic
  revision; this ADR does not authorize it.

## Files

- [`docs/tasks/REVISION-SIMULATOR-HANDOFF.md`](../tasks/REVISION-SIMULATOR-HANDOFF.md).
