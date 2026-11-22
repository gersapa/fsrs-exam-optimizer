---
title: "ADR-0006 — Global budget counts every rating attempt"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0006 — Global budget counts every rating attempt

- **Status:** Accepted
- **Date:** 2026-11-22

## Context

A 500-attempt day is a real resource limit. Legacy per-preset NEW/REVIEW claims exclude
LEARNING/RELEARNING and can be bypassed in ahead/filtered modes.

## Decision

An attempt is one submitted rating of any kind: NEW, LEARNING, REVIEW, RELEARNING, failures,
repeats, and manual optimization-mode attempts. The optimizer's hard budget counts all of
them. Time budgets, when supplied, are enforced simultaneously.

## Consequences

- Simulated relearning and first-learning steps consume budget.
- No plan may exceed any active cap on any study day.
- Per-preset claims remain application policy and are not reused as the optimizer budget.
