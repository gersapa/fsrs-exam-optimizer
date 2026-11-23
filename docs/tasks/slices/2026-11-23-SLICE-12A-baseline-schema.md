---
title: "SLICE-12A — BaselineForecast schema and example"
summary: "Complete the public result schemas with the no-review baseline."
status: "Complete"
date: "2026-11-23"
---

# SLICE-12A — BaselineForecast schema and example

- **Date:** 2026-11-23
- **Objective:** Add the one remaining public result schema so every public DTO has a
  machine-readable contract and a validated example.
- **ADRs / requirements:** ADR-0001, ADR-0026, 02_CONTRACTS, NFR-MAINT-001.
- **Scope:** `docs/contracts/schemas/baseline_forecast.schema.json`, a generated
  `examples/baseline_forecast.json`, and the contract test/docs.
- **Out of scope:** any DTO or behavior change.

## What was added

- Schema for `BaselineForecast.to_dict()`: pins `schema_version` to `0.1.0`, enforces the
  `no_extra_reviews` baseline and `all_eligible_cards` denominator, provenance fields,
  parameter hashes, recall aggregates, per-card recalls, state counts, and warnings.
- A generated example from a synthetic three-card no-review projection; it validates.
- The contract test now covers five schemas, five examples, all freshly generated payloads,
  and the schema-version constants for both result types.

## Files changed

- `docs/contracts/schemas/baseline_forecast.schema.json` (new).
- `docs/contracts/examples/baseline_forecast.json` (generated, new).
- `tests/contract/test_json_schemas.py` — baseline example, generated payload, version const.
- `docs/contracts/README.md`, `docs/architecture/02_CONTRACTS.md`, `docs/README.md`,
  `docs/tasks/slice-roadmap.md`, `CLAUDE.md`, `docs/tasks/slices/README.md`.

## Commands and actual results

```powershell
uv run ruff check .          # All checks passed!
uv run mypy src              # Success: no issues found in 49 source files
uv run pytest tests/contract/test_json_schemas.py -q   # 12 passed
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                             # 510 passed
```

## Known limitations

- The example is synthetic and illustrative, never an empirical forecast.
- `SimulationResult` (the internal one-rollout simulator output) has no JSON Schema; it is not a
  public contract result and remains out of the schema set.
- Schemas are hand-maintained alongside the DTOs.

## Status

**Complete.** All five public result schemas (snapshot, scenario, result, baseline, comparison)
are active and validated.
