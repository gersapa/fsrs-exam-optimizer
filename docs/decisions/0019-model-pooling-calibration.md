---
title: "ADR-0019 — Model pooling, calibration, and defaults"
status: "Open"
date: "2026-11-22"
---

# ADR-0019 — Model pooling, calibration, and defaults

- **Status:** Open
- **Date:** 2026-11-22

## Context

Personal grade models require enough history. The audit found an empty database, so sample
size is unverified.

## Decision needed

Whether fitting is per-user only, global priors, or opt-in pooled models; the required sample
size; and the fallback behavior when data is sparse.

## Constraints

Fallback models are documented and disclosed. No personalized statistical claim without a
read-only coverage report. Calibration is reported separately from simulation error.
