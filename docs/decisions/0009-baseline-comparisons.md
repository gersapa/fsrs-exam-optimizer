---
title: "ADR-0009 — Compare simple heuristics before claiming Monte Carlo value"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0009 — Compare simple heuristics before claiming Monte Carlo value

- **Status:** Accepted
- **Date:** 2026-11-22

## Context

A Monte Carlo engine is more expensive than due-order or greedy selection; its value must be
demonstrated, not assumed.

## Decision

Evaluate no-extra-review, existing/due policy, lowest exam-RSD, greedy marginal gain per
expected attempt, and Monte Carlo policy search under matched assumptions, paired samples,
and separate search/evaluation seeds.

## Consequences

- Benchmark reports include confidence intervals and compute cost.
- No result may assert that Monte Carlo wins without evidence.
- The greedy baseline is a first-class, reproducible engine.
