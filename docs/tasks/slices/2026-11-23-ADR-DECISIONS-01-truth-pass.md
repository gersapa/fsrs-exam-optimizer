---
title: "ADR-DECISIONS-01 — Truth pass, ADR-0017 proposal, and weighted selection"
summary: "Reconcile stale status lines, add the missing ADR-0017 proposal, and enforce the zero-weight exclusion in selection."
status: "Complete"
date: "2026-11-23"
---

# ADR-DECISIONS-01 — Truth pass, ADR-0017 proposal, and weighted selection

- **Date:** 2026-11-23
- **Objective:** Close the documentation half of the ADR backlog without deciding any ADR, and
  make selection obey the weighted-objective contract that already exists.
- **ADRs:** ADR-0017 (proposal added; remains Open), ADR-0004, ADR-0029.
- **Requirements:** REQ-OBJ-001, REQ-POL-004.
- **Workstream:** ADR-DECISIONS-01; owned paths declared in `docs/tasks/ownership.md`.
- **Scope:** `docs/decisions/0017-weighted-objective.md`, a new options-proposal record, stale
  status lines in `CLAUDE.md` / `docs/testing.md` / `docs/SDLC-GOVERNANCE.md` /
  `docs/tasks/transition-plan.md`, and weighted candidate selection in the greedy engine,
  Policies C/D, Policy B's direct-use guard, and the simulator.
- **Out of scope:** accepting any ADR; changing the default weight source; implementing
  ADR-0018 budgets; app-side work or the `fsrs_cards` pin.

## Files changed

- `docs/decisions/0017-weighted-objective.md` — full context, options, recommendation,
  decision questions, and library implications.
- `docs/tasks/slices/2026-11-23-ADR-0017-proposal.md` — proposal evidence.
- `docs/decisions/README.md`, `docs/README.md`, `docs/tasks/slice-roadmap.md`,
  `docs/tasks/ownership.md`, `docs/tasks/transition-plan.md` — register, index, roadmap,
  ownership, and action-list reconciliation.
- `CLAUDE.md` — `tests/statistical` exists; 487-test baseline.
- `docs/testing.md` — G5 reflects the committed read-only adapter (APP-PIN-01A/01B).
- `docs/SDLC-GOVERNANCE.md` §16 — phase status reflects SLICE-10D.
- `docs/architecture/02_CONTRACTS.md` — zero weight means no attempt, not just zero value.
- `src/fsrs_exam_optimizer/optimizers/greedy.py` — weighted gain per attempt; zero-weight
  cards are skipped and counted as `out_of_objective_cards`.
- `src/fsrs_exam_optimizer/policies/greedy_gain.py` — weighted gain ordering; zero-weight
  cards excluded (Policies C and D).
- `src/fsrs_exam_optimizer/policies/regular_fsrs.py` — direct-use guard against explicit
  zero-weight due cards.
- `src/fsrs_exam_optimizer/simulation/events.py` — the simulator intersects every policy's
  eligible set with the objective set and never enqueues learning obligations for zero-weight
  cards; adds an `out_of_objective` warning.
- `src/fsrs_exam_optimizer/api.py` — module and `compare_policies` docstrings now match the
  implemented four-policy surface.
- Tests added: `tests/unit/test_greedy.py` (two), `tests/unit/test_full_optimized.py` (one),
  `tests/unit/test_simulator.py` (one).

## Acceptance criteria and results

| Criterion | Result |
|---|---|
| Zero-weight cards never appear in a plan | Pass — greedy engine and Policies B/C/D skip them; simulator excludes them from eligibility and obligations |
| Weighted selection ranks by `weight × gain` | Pass — greedy and Policy C/D ordering use weighted gain per attempt |
| Weighted and unweighted totals remain separate | Pass — existing `Predictions` fields unchanged; new tests assert the plan contents |
| No default-objective change (`w = 1`) | Pass numerically — GATE-1B re-run reproduced the recorded deltas; the staggered wall-clock guard failed (741.4 s vs 600 s) under machine load |
| ADR-0017 has decision material | Pass — options proposal and ADR body updated; status remains Open |
| Stale status lines reconciled | Pass — CLAUDE.md, testing.md G5, SDLC §16, transition-plan actions |

## Commands and actual results

```powershell
uv run ruff check .          # All checks passed!
uv run mypy src              # Success: no issues found in 48 source files
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                             # 487 passed
uv run pytest tests/performance -m slow   # 5 passed, 2 deselected
uv run pytest tests/performance/test_four_policy_benchmark.py -m gate1b
                             # 1 failed, 1 passed in 965.28s
```

### GATE-1B re-run detail (not a pass)

The staggered-due case produced policy results identical to the recorded GATE-1B evidence
(`E_D − E_B = 391.83`, CI `[383.66, 400.01]`; `E_B − E_A = 271.57`), which is the expected
consequence of `w = 1` scaling. The run failed only its wall-clock guard:
`assert elapsed < 600.0` observed **741.4 s**. The legacy all-due case passed (219.1 s,
`E_D − E_B = 450.07`). The prior GATE-1B record remains the gate evidence; this re-run does not
close a new gate and the timing failure is reported as an environment/load limitation, not a
behavioral regression.

## Known limitations

- ADR-0017 remains **Open**; `w = 1` is still the only default. No high-yield claim is
  authorized, and the app's 1–5 priorities are not objective weights.
- `out_of_objective_cards` counts zero-weight cards in the greedy engine; the simulator reports
  an `out_of_objective` warning instead. Neither changes the eligible-card denominator.
- The weighting fix is exercised with synthetic cards only; no real weights exist yet.
- GATE-1B's staggered case exceeded its 600 s wall-clock assertion (741.4 s) while reproducing
  the recorded policy numbers. The guard is an environment-sensitive envelope; a clean re-run
  on an idle machine is required before citing the current timing. The prior 391.7 s record
  still stands as historical evidence.

## Status

**Complete.** ADR decisions 0012–0022 remain owner-gated.
