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
| [`examples/snapshot.json`](examples/snapshot.json) | Synthetic `MemorySnapshot` payload | Parsed and round-trip-tested; fingerprint pinned |
| [`examples/scenario.json`](examples/scenario.json) | Illustrative `ExamScenario` payload | Draft, not validated against a schema |
| [`examples/result.json`](examples/result.json) | Illustrative `ScheduleResult` payload | Draft; intentionally incomplete (no run occurred) |
| `schemas/` | JSON Schema files for v1 DTOs | **Not created**; requires implementation |

The Python DTOs exist since SLICE-01 in `src/fsrs_exam_optimizer/contracts/models.py`.
`MemorySnapshot.to_dict()` / `MemorySnapshot.from_dict()` implement the snapshot contract
(SLICE-03), and `tests/contract/test_snapshot_roundtrip.py` validates the example. The
scenario and result examples remain unvalidated drafts; creating `schemas/` is still a
documentation gap.

## Rules

- Examples are illustrative, never empirical forecasts and never real user data.
- When a schema is frozen, add the JSON Schema here and a contract test that validates every
  example.
- Additive changes are minor versions; changed attempt/objective semantics are major.
- `examples/result.json` must be reconciled with the full `ScheduleResult` field list in
  `02_CONTRACTS.md` before schema v1 is declared stable (tracked as a documentation gap).
