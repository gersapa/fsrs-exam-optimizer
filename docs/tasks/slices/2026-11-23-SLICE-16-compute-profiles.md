---
title: "SLICE-16 — published batch and interactive compute profiles"
summary: "Publish ADR-0018 starting profiles and their option builders."
status: "Complete"
date: "2026-11-23"
---

# SLICE-16 — published batch and interactive compute profiles

- **Date:** 2026-11-23
- **Objective:** Close the last ADR-0018 follow-up by publishing concrete batch and interactive
  starting settings that exercise the implemented work-unit and wall-clock guards.
- **ADRs / requirements:** ADR-0018, NFR-PERF-001.
- **Scope:** a small public `profiles` module, tests, and documentation.
- **Out of scope:** declaring SLOs, tuning the numbers to a specific machine, and app UI.

## Profiles

| Profile | Evaluation / search rollouts | Work-unit cap | Deadline | Notes |
|---|---|---|---|---|
| `BATCH_COMPUTE_PROFILE` | 5 / 1 | none | none | Mirrors the GATE-1B shape; deterministic for a fixed seed |
| `INTERACTIVE_COMPUTE_PROFILE` | 1 / 1 | 500 attempts per rollout | 30 s per comparison | A hit returns a labeled partial result |

`ComputeProfile.comparison_options(...)` and `.optimizer_options(...)` build the corresponding
DTOs with optional seed overrides. Both are explicitly **starting points, not SLOs**.

## Files changed

- `src/fsrs_exam_optimizer/profiles.py` (new), package exports.
- `tests/unit/test_profiles.py` (5 tests): profile values, option builders, invalid values, and
  a small four-policy run using the interactive profile.
- `docs/architecture/05_MONTE_CARLO_ENGINE.md`, `02_CONTRACTS.md`, `CLAUDE.md`,
  `docs/tasks/slice-roadmap.md`, `docs/README.md`, `docs/tasks/slices/README.md`.

## Commands and actual results

```powershell
uv run ruff check .          # All checks passed!
uv run mypy src              # Success: no issues found in 51 source files
uv run pytest tests/unit/test_profiles.py -q   # 5 passed
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                             # 559 passed
```

## Known limitations

- The interactive values are a conservative starting point; they are not a measured latency
  objective. Tune against the target machine.
- The batch profile inherits the GATE-1B timing sensitivity; use a clean machine for release
  evidence.
- Profiles are code constants, not persisted contract payloads; no schema change.

## Status

**Complete.** ADR-0018's profile follow-up is delivered.
