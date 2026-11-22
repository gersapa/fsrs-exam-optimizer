---
title: "ADR-0013 — Live submission mode and budget authority"
status: "Open"
date: "2026-11-22"
---

# ADR-0013 — Live submission mode and budget authority

- **Status:** Open (blocks live integration, not offline v0)

## Options

1. Advisory stream mode with an application-owned optimizer ledger.
2. A new explicit session `source_kind` and budget authority.
3. A constrained ahead/filtered adapter with known staleness behavior.

## Constraints

Must decide interactions with per-preset daily limits, one-active-session rules, plan
staleness, statistics, and existing APIs. No silent bypass of app policies. Real reviews use
the authoritative submission service.
