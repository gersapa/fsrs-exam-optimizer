---
title: "SLICE-18 — budget property invariants"
summary: "Property-test the work-unit budget, determinism, and partial-result bounds."
status: "Complete"
date: "2026-11-23"
---

# SLICE-18 — budget property invariants

- **Date:** 2026-11-23
- **Objective:** Add property-level assurance for the ADR-0018 work-unit budget beyond the
  example-based tests.
- **ADRs / requirements:** ADR-0018, NFR-REL-001.
- **Scope:** three Hypothesis properties over small synthetic workloads.
- **Out of scope:** wall-clock deadline properties (time-dependent) and performance.

## Properties

1. A simulator run never exceeds its work-unit budget; `work_units_used == total_attempts`; a
   truncated result reports `work_unit_budget`, `status=partial`, and exactly the budget used.
2. A generous budget (10,000 attempts) produces a result identical to the unbounded run for the
   same seed and fresh policy.
3. A four-policy comparison with a per-rollout budget is bit-for-bit reproducible
   (`run_id` and `to_dict()`), `work_units_allowed == budget × rollouts`, and every stochastic
   policy stays within it; `NO_REVIEWS` remains feasible.

All policies are generated fresh per run; `SequencePolicy` is stateful, and reusing one would
silently empty its queue.

## Files changed

- `tests/property/test_budget_invariants.py` (new, 3 properties).
- `docs/tasks/slice-roadmap.md`, `CLAUDE.md`, `docs/README.md`,
  `docs/tasks/slices/README.md`.

## Commands and actual results

```powershell
uv run ruff check .          # All checks passed!
uv run pytest tests/property/test_budget_invariants.py -q   # 3 passed
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                             # 564 passed
```

## Known limitations

- Deadline truncation is not property-tested; it is deterministic only with a patched clock and
  is covered by the unit/integration tests.
- The properties use small synthetic workloads; they assert semantics, not performance.

## Status

**Complete.**
