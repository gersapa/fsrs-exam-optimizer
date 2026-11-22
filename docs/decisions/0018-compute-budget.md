---
title: "ADR-0018 — Compute budget and performance envelope"
status: "Open"
date: "2026-11-22"
---

# ADR-0018 — Compute budget and performance envelope

- **Status:** Open
- **Date:** 2026-11-22

## Context

The benchmark is 25k cards over 10 days with 500 attempts/day. The cost of many rollouts is
not established.

## Decision needed

Maximum trajectories, candidate shortlist size, memory/CPU limits, and interactive latency.
Do not assume 1,000 trajectories are cheap at 25k cards; benchmark first.

## Acceptance

A declared budget produces a truthful `best_found` result with runtime and termination
reason, or a partial result with documented quality.
