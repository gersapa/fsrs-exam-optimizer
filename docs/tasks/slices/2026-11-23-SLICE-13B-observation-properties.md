---
title: "SLICE-13B — observation ordering and episode property tests"
summary: "Prove the F-10 invariants over randomized observation sets."
status: "Complete"
date: "2026-11-23"
---

# SLICE-13B — observation ordering and episode property tests

- **Date:** 2026-11-23
- **Objective:** Add property-level assurance for the F-10 guardrail beyond the fixed unit
  cases.
- **ADRs / requirements:** F-10, NFR-REL-001.
- **Scope:** two Hypothesis properties over randomized cards, timestamps, sequences, log ids,
  and NEW/REVIEW pre-states.
- **Out of scope:** any runtime change.

## Properties checked

1. `sort_observations` is canonical (matches the explicit key), idempotent, and preserves the
   multiset of observations.
2. `split_reset_episodes` partitions all observations exactly once, keeps each episode on one
   card, never leaves a `NEW` transition after the first observation of an episode, keeps
   sequences strictly increasing within an episode where present, and numbers each card's
   episodes contiguously from zero with the initial episode not marked as a reset.

## Files changed

- `tests/property/test_observation_ordering.py` (new).
- `docs/tasks/slice-roadmap.md`, `CLAUDE.md`, `docs/README.md`,
  `docs/tasks/slices/README.md`.

## Commands and actual results

```powershell
uv run ruff check .          # All checks passed!
uv run pytest tests/property/test_observation_ordering.py -q   # 2 passed
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                             # 536 passed
```

## Known limitations

- The generator produces unique log ids; duplicate-id rejection is covered by a unit test.
- The properties describe the guardrail's current contract; they do not validate the app's
  actual log order.

## Status

**Complete.**
