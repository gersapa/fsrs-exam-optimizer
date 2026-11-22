---
title: "ADR-0010 — No database migration for offline v0"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0010 — No database migration for offline v0

- **Status:** Accepted
- **Date:** 2026-11-22

## Context

The 2026-11-22 audit reports that existing card state and review logs are sufficient for a
prototype. Its workspace database was empty, so coverage is unverified.

## Decision

The first offline proof of concept requires no schema change. Optional event or mode
instrumentation is a later decision, not a prerequisite.

## Consequences

- Real-profile coverage must be profiled read-only before statistical claims.
- Any migration proposal requires its own ADR and owner approval.
- History is preserved; nothing is backfilled destructively.
