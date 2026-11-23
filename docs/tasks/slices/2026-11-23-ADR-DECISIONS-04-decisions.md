---
title: "ADR-DECISIONS-04 — Final ADR batch; the register is closed"
summary: "Accept ADR-0013, ADR-0014, ADR-0018, and ADR-0020; no decision remains open."
status: "Complete"
date: "2026-11-23"
---

# ADR-DECISIONS-04 — Final ADR batch; the register is closed

- **Date:** 2026-11-23
- **Objective:** Record the final four owner decisions and close the open-decision register.
- **ADRs:** ADR-0013, ADR-0014, ADR-0018, ADR-0020 (accepted); ADR-0008, ADR-0029, ADR-0030.
- **Workstream:** ADR decisions (ownership register).
- **Scope:** ADR status and decision sections; register, roadmap, CLAUDE.md, and index updates.
- **Out of scope:** implementing the ADR-0018 budget (next slice), app-side live mode, and any
  deferred capability.

## Decisions recorded

| ADR | Decision | Consequence |
|---|---|---|
| ADR-0013 | **Advisory first** with an app-owned ledger and the normal review path; a direct optimizer session is required later | Live integration remains app-gated; the library stays read-only; Option 2 is a committed future step, not an option |
| ADR-0014 | **Hybrid cadence** — cheap next-card shortcut after each rating; full replans at day start, on material change, or on request | The next card never waits on a full search; service targets are app-side |
| ADR-0018 | **Deterministic work-unit budget** plus an **optional app-configured wall-clock guard** | Both settings default off; hits produce labeled partial results with a termination reason; implementation is the next slice |
| ADR-0020 | **Staged validation** — offline, then shadow, then optional randomized comparison | No real-benefit claim beyond the stage reached; GATE-1B remains synthetic evidence |

## Files changed

- `docs/decisions/0013-live-submission-mode.md`, `0014-replan-cadence.md`,
  `0018-compute-budget.md`, `0020-validation-strategy.md` — accepted status and decision
  sections.
- `docs/decisions/README.md` — all four moved to the adopted table; the open table now contains
  only the superseded ADR-0011, with a "no decision is open" statement.
- `docs/tasks/slice-roadmap.md`, `CLAUDE.md` — register closure, next slice, and status text.
- `docs/README.md`, `docs/tasks/slices/README.md` — index links.

## Commands and actual results

```powershell
uv run pytest tests/architecture -q   # docs-index tests pass
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                                     # 492 passed (no code changed in this slice)
```

## Known limitations and follow-ups

- ADR-0018 is a decision, not yet a capability; the work-unit/time-guard implementation is the
  next slice.
- ADR-0013's direct optimizer session, ADR-0012's fuzz preview, ADR-0015's time admission, and
  ADR-0019's per-user fit remain deferred and are tracked as future slices.
- Live/app work still depends on the `fsrs_cards` re-pin, F-01, and an app workstream.

## Status

**Complete.** The ADR register has no open decisions.
