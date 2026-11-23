---
title: "SLICE-12B — ProgressLedger schema and example"
summary: "Cover the persisted rolling-replanning ledger with a JSON Schema."
status: "Complete"
date: "2026-11-23"
---

# SLICE-12B — ProgressLedger schema and example

- **Date:** 2026-11-23
- **Objective:** Extend the frozen contract schemas to the persisted `ProgressLedger`, which the
  application writes and reloads for rolling replanning.
- **ADRs / requirements:** ADR-0008, ADR-0030, NFR-MAINT-001, 02_CONTRACTS.
- **Scope:** one schema, one generated example, the contract test, and documentation.
- **Out of scope:** scenario-comparison, workload-frontier, allocation, and calibration-report
  schemas, which remain future increments.

## What was added

- `progress_ledger.schema.json` — pins the orchestration `schema_version` to `0.1.0`, requires
  the snapshot fingerprint, unique completed review IDs, non-negative per-day attempt/second/
  new-card maps, a nullable timezone-aware last-review timestamp, and a nullable plan ID.
- `progress_ledger.json` — generated from a real `ProgressLedger.to_dict()` and validated.
- The contract test now covers six schemas, six examples, all generated payloads, and the
  orchestration schema-version constant.

## Files changed

- `docs/contracts/schemas/progress_ledger.schema.json` (new).
- `docs/contracts/examples/progress_ledger.json` (generated, new).
- `tests/contract/test_json_schemas.py` — ledger example, generated payload, version constant.
- `docs/contracts/README.md`, `docs/architecture/02_CONTRACTS.md`, `docs/README.md`,
  `docs/tasks/slice-roadmap.md`, `CLAUDE.md`, `docs/tasks/slices/README.md`.

## Commands and actual results

```powershell
uv run ruff check .          # All checks passed!
uv run pytest tests/contract/test_json_schemas.py -q   # 14 passed
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                             # 521 passed
```

## Known limitations

- The ledger only records actual usage; the schema cannot verify that values came from real
  reviews rather than a simulated action. That remains an app-integration responsibility.
- Orchestration results (`ScenarioComparison`, `WorkloadFrontier`, `AllocationResult`) and
  `CalibrationReport` still lack schemas.
- `ReviewObservation` remains an input/training contract without a schema.

## Status

**Complete.** Six core payload schemas are active and validated.
