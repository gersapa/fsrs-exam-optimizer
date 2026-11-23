---
title: "SLICE-12D — observation and simulation result schemas"
summary: "Complete the twelve JSON-emitting DTO contracts."
status: "Complete"
date: "2026-11-23"
---

# SLICE-12D — observation and simulation result schemas

- **Date:** 2026-11-23
- **Objective:** Cover the last two JSON-emitting DTOs: the training observation and the
  one-rollout simulation result.
- **ADRs / requirements:** REQ-BEH-001, NFR-MAINT-001, 02_CONTRACTS.
- **Scope:** two schemas, two generated examples, the contract test, and documentation.
- **Out of scope:** DTO changes and a schema for any DTO with no `to_dict()`.

## What was added

- `review_observation.schema.json` — the training input, including `sequence`/`log_id`, state
  and rating enums, nullable S/D, elapsed days, scheduling metadata, and the retention/timezone
  context.
- `simulation_result.schema.json` — one stochastic rollout: provenance, recall aggregates,
  attempts/grade counts, per-card recall, actions by day, warnings, and the ADR-0018
  termination/truncation/work-unit fields.
- Both examples are generated from code and validate. The contract test now covers twelve
  schemas, twelve examples, all generated payloads, and all schema-version constants.

## Files changed

- `docs/contracts/schemas/review_observation.schema.json`,
  `simulation_result.schema.json` (new).
- `docs/contracts/examples/review_observation.json`, `simulation_result.json` (generated, new).
- `tests/contract/test_json_schemas.py` — new examples, generated observation/simulation
  payloads, simulation version constant.
- `docs/contracts/README.md`, `docs/architecture/02_CONTRACTS.md`, `docs/README.md`,
  `docs/tasks/slice-roadmap.md`, `CLAUDE.md`, `docs/tasks/slices/README.md`.

## Commands and actual results

```powershell
uv run ruff check .          # All checks passed!
uv run pytest tests/contract/test_json_schemas.py -q   # 26 passed
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                             # 533 passed
```

## Known limitations

- The review-observation schema is a shape contract; it cannot enforce that `sequence` matches
  the app's `reps` or that a reset was recorded.
- The simulation result is an internal one-rollout type; the schema is for adapters and tests,
  not a primary decision output.
- Schemas remain hand-maintained alongside the DTOs.

## Status

**Complete.** Every DTO with `to_dict()` now has a JSON Schema and a validated example.
