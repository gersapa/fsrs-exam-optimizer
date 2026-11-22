---
title: "ADR-0020 — Validation strategy"
status: "Open"
date: "2026-11-22"
---

# ADR-0020 — Validation strategy

- **Status:** Open
- **Date:** 2026-11-22

## Context

Simulation alone cannot prove real recall gain.

## Decision needed

Define prospective evaluation on real near-exam recall, including items outside training,
possible randomized comparison where feasible, and how off-policy extrapolation is reported.

## Constraints

Do not claim exam-score or clinical-vignette transfer. Separate model calibration, simulation
error, and real-world validation in every report.
