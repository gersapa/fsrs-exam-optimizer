---
title: "ADR-0022 — Time resolution at the exam instant"
status: "Open"
date: "2026-11-22"
---

# ADR-0022 — Time resolution at the exam instant

- **Status:** Open
- **Date:** 2026-11-22

## Context

Existing RSD targets a study day; the exam has a clock instant.

## Decision needed

Whether day-level retrievability resolution is acceptable, or whether a verified finer model
is required. Any finer model must not violate FSRS parity.

## Constraint

Distinguish `exam_at` from the local exam study day and report the approximation explicitly.
No reviews may be scheduled at or after the exam instant.
