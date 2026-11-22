---
title: "ADR-0012 — Scheduling fuzz policy"
status: "Open"
date: "2026-11-22"
---

# ADR-0012 — Scheduling fuzz policy

- **Status:** Open
- **Date:** 2026-11-22

## Options

1. Deterministic fuzz off for optimization and parity tests.
2. Sample the application's real fuzz distribution in the environment.
3. Always replay the exact application fuzz seed.

## Recommendation

Start deterministic-off; add an environment-sensitive comparison; document the deviation
from real submission behavior.
