---
title: "ADR-0005 — Read-only simulation; the app owns all writes"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0005 — Read-only simulation; the app owns all writes

- **Status:** Accepted
- **Date:** 2026-11-22

## Context

Simulated reviews must not create review logs or mutate persisted S/D. Only a real user
rating may change a card.

## Decision

Hypothetical reviews operate on immutable in-memory snapshots. The library never writes to a
database, never submits a review, and never schedules a real card. Real reviews continue to
use the application's authoritative review service.

## Consequences

- A no-write test is a mandatory acceptance gate.
- Input DTOs are treated as immutable; results carry provenance instead of side effects.
- Any live integration is an application adapter concern and needs ADR-0013.
