---
title: "SLICE-15 — ExamScenario serialization and round-trip"
summary: "Persist and reload every scenario field, including the full optimizer block."
status: "Complete"
date: "2026-11-23"
---

# SLICE-15 — `ExamScenario` serialization and round-trip

- **Date:** 2026-11-23
- **Objective:** Make the scenario payload complete and reloadable, so an app can persist a run
  configuration and reconstruct it exactly.
- **ADRs / requirements:** REQ-REP-001, 02_CONTRACTS, NFR-MAINT-001.
- **Scope:** DTO serialization methods, `ExamScenario.from_dict`, schema/example, tests, docs.
- **Out of scope:** changing scenario semantics or adding new scenario fields.

## What changed

Before this slice, `ExamScenario.to_dict()` kept only `optimizer.seed`, omitted `scope`, and
omitted `new_card_policy.candidate_pool_ref`; there was no `from_dict`. Now:

- `OptimizerOptions.to_dict()` emits `seed`, `search_rollouts`, `evaluation_rollouts`,
  `search_seed`, `evaluation_seed`, `work_unit_budget`, `deadline_seconds`.
- `Scope`, `NewCardPolicy`, `Objective`, and `Replanning` gained `to_dict`/`from_dict`.
- `ExamScenario.to_dict()` emits `schema_version` (`0.1.0`), `scope`, the full `optimizer`
  block, the new-card pool ref, and retains the legacy top-level `seed` alias.
- `ExamScenario.from_dict()` validates the version when present, parses dates/caps/maps/nested
  blocks, ignores unknown additive keys, and accepts legacy payloads that omit
  `schema_version`/`optimizer` (falling back to a top-level `seed`).
- The `exam_scenario` JSON Schema requires the complete payload; the example was regenerated.

## Impact to record

Because `ExamScenario.to_dict()` feeds scenario fingerprints and run IDs, those inputs change
**once** with this slice. The payload is stable afterwards. No simulation semantics changed.

## Files changed

- `src/fsrs_exam_optimizer/contracts/models.py` — serialization methods and `from_dict`.
- `tests/contract/test_scenario_roundtrip.py` (new, 12 tests).
- `docs/contracts/schemas/exam_scenario.schema.json`, all generated examples regenerated.
- `docs/architecture/02_CONTRACTS.md`, `docs/contracts/README.md`,
  `docs/tasks/slice-roadmap.md`, `CLAUDE.md`, `docs/README.md`,
  `docs/tasks/slices/README.md`.

## Commands and actual results

```powershell
uv run ruff check .          # All checks passed!
uv run mypy src              # Success: no issues found in 50 source files
uv run pytest tests/contract/test_scenario_roundtrip.py -q   # 12 passed
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                             # 554 passed
```

## Known limitations

- There is still no `ScheduleResult.from_dict()`; results are outputs, not persisted inputs.
- Legacy payloads without `schema_version` are accepted, so a malformed old payload can only be
  caught by field validation.
- Unknown additive keys are ignored on read, consistent with `MemorySnapshot`.

## Status

**Complete.** The scenario contract is complete and round-trip tested.
