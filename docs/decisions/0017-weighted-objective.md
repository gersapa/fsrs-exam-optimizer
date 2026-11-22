---
title: "ADR-0017 — Weighted high-yield objective"
status: "Open"
date: "2026-11-22"
---

# ADR-0017 — Weighted high-yield objective

- **Status:** Open
- **Date:** 2026-11-22

## Context

Default `w = 1` yields expected raw recalled count. A USMLE concept-importance weighting needs
a source and a defensible selection method.

## Constraints

Weighted value must not be labelled as a number of actual cards. Units, normalization, and
the denominator must be explicit in the result. Zero weight means outside the objective even
if the card is selectable.
