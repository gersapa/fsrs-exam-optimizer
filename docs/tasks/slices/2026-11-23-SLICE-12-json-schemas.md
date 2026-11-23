---
title: "SLICE-12 — JSON Schema assets for the v1 contracts"
summary: "Freeze the four core payload schemas, regenerate the examples, and validate both."
status: "Complete"
date: "2026-11-23"
---

# SLICE-12 — JSON Schema assets for the v1 contracts

- **Date:** 2026-11-23
- **Objective:** Close the last known contract-asset gap by adding JSON Schemas for the four
  core v1 DTOs and validating both examples and freshly generated payloads.
- **ADRs / requirements:** ADR-0001 (versioned public contracts), 02_CONTRACTS,
  NFR-MAINT-001.
- **Workstream:** ADR decisions and objective weighting (ownership register).
- **Scope:** `docs/contracts/schemas/`, the four contract examples, a contract test, and the
  contract documentation.
- **Out of scope:** a `BaselineForecast` schema, generated-from-code schema builders, and any
  DTO change.

## Schemas added

| Schema | Backing `to_dict()` | Version constraint |
|---|---|---|
| `memory_snapshot.schema.json` | `MemorySnapshot.to_dict()` | `schema_version` = `0.1.0` |
| `exam_scenario.schema.json` | `ExamScenario.to_dict()` | unversioned payload |
| `schedule_result.schema.json` | `ScheduleResult.to_dict()` | `schema_version` = `0.1.0` |
| `policy_comparison.schema.json` | `PolicyComparison.to_dict()` | `schema_version` = `0.2.0` |

All object levels set `additionalProperties: true`, matching the contract rule that additive
fields are allowed. Required fields, enums, nullability, numeric bounds, and the five comparison
names are enforced. The schemas are hand-written against the code, not the older proposal text.

## Examples regenerated

`scenario.json`, `result.json`, and `policy_comparison.json` were stale illustrative drafts (the
scenario carried removed `scope`/`optimizer` keys; the result carried removed prediction names;
the comparison omitted current fields). They are now generated from current code:

- `scenario.json` — `ExamScenario.to_dict()` for the illustrative 25k/10-day scenario;
- `result.json` — a synthetic three-card greedy run (not 25k, and labeled synthetic);
- `policy_comparison.json` — a synthetic three-card, two-rollout four-policy comparison;
- `snapshot.json` — unchanged, already canonical.

All four validate against their schemas.

## Files changed

- `docs/contracts/schemas/*.schema.json` (four new files).
- `docs/contracts/examples/scenario.json`, `result.json`, `policy_comparison.json` (regenerated).
- `tests/contract/test_json_schemas.py` (new): meta-validates each schema, validates each
  example, validates freshly generated snapshot/scenario/result/comparison payloads, and checks
  the schema version constants.
- `pyproject.toml`, `uv.lock` — dev dependency `jsonschema>=4.23` (test-only).
- `docs/contracts/README.md`, `docs/architecture/02_CONTRACTS.md`, `docs/tasks/slice-roadmap.md`,
  `CLAUDE.md`, `docs/README.md`, `docs/tasks/slices/README.md` — status and index updates.

## Commands and actual results

```powershell
uv lock ; uv sync
uv run ruff check .          # All checks passed!
uv run mypy src              # Success: no issues found in 49 source files
uv run pytest tests/contract/test_json_schemas.py -q   # 10 passed
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                             # 508 passed
uv run pytest tests/performance -m slow   # 6 passed, 2 deselected
```

## Known limitations

- `BaselineForecast` has no schema yet; it is the next contract increment.
- The schemas are hand-maintained; a DTO change must update both the schema and the test.
- `format: date-time` checking depends on the optional `rfc3339` checker in `jsonschema`;
  structural types and required fields are always enforced.
- The regenerated examples contain real deterministic fingerprints and run IDs for synthetic
  inputs. They remain illustrative, not empirical, and no real user data is present.
- Adding a dev dependency changes `uv.lock`; it is test-only and does not affect the wheel.

## Status

**Complete.** Schema v1 is frozen for the four core payloads.
