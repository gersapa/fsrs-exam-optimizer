---
title: "ADR-DECISIONS-03 — ADR-0015, ADR-0016, and ADR-0019 decisions"
summary: "Ratify the time-cap and new-card refusals and the generic calibration fallback."
status: "Complete"
date: "2026-11-23"
---

# ADR-DECISIONS-03 — ADR-0015, ADR-0016, and ADR-0019 decisions

- **Date:** 2026-11-23
- **Objective:** Record the owner's decisions for the capability-gating batch and cover the
  public facade's typed refusals.
- **ADRs:** ADR-0015, ADR-0016, ADR-0019 (accepted); ADR-0006, ADR-0007, ADR-0029.
- **Workstream:** ADR decisions (ownership register).
- **Scope:** ADR status and decision sections; two facade-level refusal tests; register,
  roadmap, and evidence updates.
- **Out of scope:** implementing time budgets, new-card allocation, or real calibration.

## Decisions recorded

| ADR | Decision | Consequence |
|---|---|---|
| ADR-0015 | **Keep time caps unsupported in v0**; revisit the admission feature later | Attempts remain the only hard budget; a duration model and admission rule must be decided before any time-cap code |
| ADR-0016 | **Option 1 — no new cards in v0** | NEW cards stay `0.0` and unlearned; `optimize_new_card_allocation` stays typed unsupported; Options 2/3 remain future work |
| ADR-0019 | **Option 1 now — generic uncalibrated fallback**; per-user fit (Option 2) left for future review | Every stochastic result keeps the `uncalibrated_grade_model` warning; no personal or pooled claim is authorized |

## Files changed

- `docs/decisions/0015-time-budget-admission.md`, `0016-new-card-model.md`,
  `0019-model-pooling-calibration.md` — accepted status and decision sections.
- `docs/decisions/README.md` — the three rows moved to the adopted table; only 0013, 0014,
  0018, and 0020 remain open.
- `tests/integration/test_policy_comparison.py` — two facade tests: `compare_policies` raises
  `UnsupportedCapability` for a time cap and for a capped new-card mode.
- `docs/tasks/slice-roadmap.md`, `CLAUDE.md` — status and next-slice text.
- `docs/README.md`, `docs/tasks/slices/README.md` — index links.

## Commands and actual results

```powershell
uv run ruff check .          # All checks passed!
uv run mypy src              # Success: no issues found in 49 source files
uv run pytest tests/integration/test_policy_comparison.py -q   # 5 passed
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                             # 492 passed
uv run pytest tests/performance -m slow   # 5 passed, 2 deselected
```

GATE-1B was not re-run: no selection, memory, or runtime path changed.

## Known limitations and follow-ups

- **Time budgets:** unsupported until a duration model and admission rule are accepted; this is
  explicitly left for review.
- **New cards:** no pool, first-learning model, or denominator exists; allocation remains typed
  unsupported.
- **Calibration:** per-user fitting needs the reset/sequence fix, a populated read-only database,
  and a coverage report; no pooling is approved.
- Remaining open ADRs: 0013, 0014, 0018, 0020.

## Status

**Complete.** The next decision batch is ADR-0018 (compute budget), ADR-0020 (validation), and
then the live-mode pair ADR-0013/ADR-0014.
