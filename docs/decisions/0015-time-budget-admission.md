---
title: "ADR-0015 — Time-budget admission"
status: "Open"
date: "2026-11-22"
---

# ADR-0015 — Time-budget admission

- **Status:** Open
- **Date:** 2026-11-22

## Options

1. Admit a sampled cost at a conservative upper quantile.
2. Use a deterministic estimate with a runtime guard.
3. Schedule sequentially and stop before the next attempt would exceed the cap.

## Acceptance

No realized cap violation in tests. If no usable duration model exists, return
`UnsupportedCapability` unless an explicit fallback is enabled.
