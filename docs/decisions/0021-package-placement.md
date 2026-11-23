---
title: "ADR-0021 — Package placement, language, and distribution"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0021 — Package placement, language, and distribution

- **Status:** Accepted (owner approval, 2026-11-22)
- **Date:** 2026-11-22

## Context

The original question was where the optimizer should live. The owner has since designated
this repository (`D:\_Projects\fsrs-exam-optimizer`) as the replacement for `exam_revision`.

## Decision

A Python package in this repository, reusing `fsrs_core` from the local `fsrs-full` checkout.

- Distribution name: `fsrs-exam-optimizer`.
- Import name: `fsrs_exam_optimizer`.
- Initial version: `0.1.0`; the public contracts follow semver.
- Development install: local editable sibling paths; `fsrs-full` bounded to
  `>=0.4.0,<0.5` (ADR-0028), pinned exactly in a release.
- Publishing channel is not decided here; it must be resolved before the first release and
  must not require the application repository at runtime.

## Consequences

- Local editable sibling paths during development; pinned commits in CI.
- Distribution must not require the application repository at runtime.
