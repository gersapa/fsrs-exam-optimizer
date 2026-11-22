---
title: "Contract assets"
status: "Draft"
date: "2026-11-22"
---

# Contract assets

This directory holds machine-readable and illustrative contract material. The normative
contract description is [`../architecture/02_CONTRACTS.md`](../architecture/02_CONTRACTS.md).

| Asset | Purpose | Status |
|---|---|---|
| [`examples/scenario.json`](examples/scenario.json) | Illustrative `ExamScenario` payload | Draft, not validated against a schema |
| [`examples/result.json`](examples/result.json) | Illustrative `ScheduleResult` payload | Draft; intentionally incomplete (no run occurred) |
| `schemas/` | JSON Schema files for v1 DTOs | **Not created**; requires implementation |

## Rules

- Examples are illustrative, never empirical forecasts and never real user data.
- When a schema is frozen, add the JSON Schema here and a contract test that validates every
  example.
- Additive changes are minor versions; changed attempt/objective semantics are major.
- `examples/result.json` must be reconciled with the full `ScheduleResult` field list in
  `02_CONTRACTS.md` before schema v1 is declared stable (tracked as a documentation gap).
