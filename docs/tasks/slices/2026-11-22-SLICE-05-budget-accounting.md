---
title: "SLICE-05 — Greedy budget accounting"
summary: "Deterministic Good-path episodes make learning and relearning follow-up attempts consume daily and total budgets."
status: "Complete"
date: "2026-11-22"
---

# SLICE-05 — Greedy budget accounting

- **Date:** 2026-11-22
- **Objective:** Make hard attempt budgets count every planned submission, including
  learning/relearning follow-ups, and rank candidates by gain per attempt.
- **Requirement IDs / ADRs:** REQ-BUD-001; ADR-0006, ADR-0009.
- **Workstream / owned paths:** library core — `optimizers/greedy.py`, tests, docs.
- **In scope:** episode-aware greedy accounting. Out of scope: stochastic grade behavior,
  failure-induced relearning reserve, time budgets, the 25k benchmark.

## Behavior change

Each planned review is now expanded into a deterministic **Good episode**:

1. The first attempt happens at the planned review instant.
2. If the result is `LEARNING` or `RELEARNING`, the next attempt is placed at the engine's own
   next due instant (the preset step interval) and simulated with `Good` again.
3. The episode ends at `REVIEW` graduation, at the exam, at a disallowed/blackout study day,
   or after the safety cap of 64 attempts.
4. Every simulated attempt consumes one unit of that study day's cap and of the total cap
   (ADR-0006). An episode is scheduled only when its **entire** cost fits current capacity;
   otherwise the candidate tries its next-best start day, then is skipped.

Other consequences:

- Candidates are ranked by **gain per attempt**, matching the greedy gain/cost baseline
  (ADR-0009), with deterministic tie-breaks.
- An action's `estimated_marginal_gain` is the episode gain divided by its attempt count.
- A daily plan may list the same card more than once when a learning/relearning episode
  requires a follow-up; actions within a day are ordered chronologically.
- Predicted terminal recall uses the final state of the full episode, not the first attempt.
- Diagnostics add `selected_cards`, `planned_attempts`, and `episodes_with_followups`.
- Warnings now state that budgets count deterministic Good-path follow-ups, and that unexpected
  failures may require further attempts that are not reserved.

NEW cards remain unscheduled; new-card allocation is still refused.

## Tests added

- Learning episode at step 0 consumes two same-day attempts; a one-attempt budget refuses it.
- Learning card at its last step completes in one attempt.
- An episode can cross into the next study day.
- A blackout stops the episode; already-made attempts remain counted.
- Predicted terminal recall equals a manual two-`Good` simulation.
- Mixed REVIEW/LEARNING/RELEARNING cards never exceed a 2/day, 5-total budget; every action day
  is allowed and not blacked out; `planned_attempts` matches the plan.
- Existing cap, determinism, scope, new-card, and refusal tests still pass.

## Commands executed and actual results

```powershell
uv run ruff check .
# All checks passed!

uv run mypy src
# Success: no issues found in 20 source files

uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration
# 325 passed
```

Per layer: unit 74, contract 22, parity 222, architecture 3, integration 4.

## Known limitations / unverified assumptions

- Episodes assume every outcome is Good. Failures, lapses, and their extra relearning attempts
  are not modeled; the warning says the budget does not reserve for them (SLICE-06/07).
- An incomplete episode (exam, blackout, or cap reached) is reported through its final state,
  but the plan does not schedule a fallback for the missing steps.
- No time-budget model, no new cards, no Monte Carlo, no rolling replan.
- The 25k/10-day benchmark has not been run, so **Gate 1 is not yet passed**.
- No real-data validation; the application database remains reported as 0 bytes.

## Status

**Complete.** Gate 1 now needs only the offline 25k benchmark.
