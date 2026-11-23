---
title: "ADR-DECISIONS-02 — ADR-0012, ADR-0017, and ADR-0022 decisions"
summary: "Record three owner decisions and add the modeling disclosures they require."
status: "Complete"
date: "2026-11-23"
---

# ADR-DECISIONS-02 — ADR-0012, ADR-0017, and ADR-0022 decisions

- **Date:** 2026-11-23
- **Objective:** Record the owner's decisions for the first decision batch and implement the
  small library consequences; schedule the larger follow-up as a future slice.
- **ADRs:** ADR-0012, ADR-0017, ADR-0022 (all accepted); ADR-0004, ADR-0029.
- **Workstream:** ADR decisions (ownership register).
- **Scope:** ADR status and decision sections; disclosure warnings in the baseline, greedy
  result, and simulator result; register, roadmap, and evidence updates.
- **Out of scope:** implementing the fuzz sensitivity preview, exact-clock retrievability, any
  weight source, and every remaining open ADR.

## Decisions recorded

| ADR | Decision | Consequence |
|---|---|---|
| ADR-0012 | **Option 4** — deterministic fuzz off for all comparisons; a separately labeled sensitivity preview is approved in principle | Primary comparisons stay reproducible; results now carry a `fuzz_convention` warning; the preview is a future slice |
| ADR-0017 | **Option 1** — every eligible card keeps `w = 1`; weighted support is retained for future development | No high-yield claim; explicit auditable weights remain the future Option 2; zero-weight exclusion stays enforced |
| ADR-0022 | **Option 1** — study-day resolution at the exam instant | Results now carry an `exam_time_resolution` warning; exact-clock and sensitivity-band work is deferred |

## Files changed

- `src/fsrs_exam_optimizer/domain/disclosures.py` (new) and `domain/__init__.py` — shared
  `FUZZ_DISCLOSURE` and `EXAM_TIME_DISCLOSURE` strings.
- `src/fsrs_exam_optimizer/evaluation/baseline.py` — baseline warnings include both.
- `src/fsrs_exam_optimizer/optimizers/greedy.py` — schedule warnings include both.
- `src/fsrs_exam_optimizer/simulation/events.py` — simulation warnings include both; these flow
  into B/C/D policy results.
- `docs/decisions/0012-scheduling-fuzz.md`, `0017-weighted-objective.md`,
  `0022-exam-time-resolution.md` — accepted status and decision sections.
- `docs/decisions/README.md` — rows moved to the adopted table.
- `docs/tasks/slice-roadmap.md`, `CLAUDE.md` — status and next-slice text.
- `docs/README.md`, `docs/tasks/slices/README.md` — index links.
- Tests: `tests/unit/test_objective.py`, `tests/unit/test_greedy.py`,
  `tests/unit/test_simulator.py` one disclosure test each.

## Commands and actual results

```powershell
uv run ruff check .          # All checks passed!
uv run mypy src              # Success: no issues found in 49 source files
uv run pytest tests/unit/test_objective.py tests/unit/test_greedy.py tests/unit/test_simulator.py -q
                             # targeted tests passed
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                             # 490 passed
uv run pytest tests/performance -m slow   # 5 passed, 2 deselected
```

GATE-1B was not re-run: this slice changes only warning strings, not selection, memory
transitions, or runtime. The known staggered timing guard from ADR-DECISIONS-01 still stands.

## Known limitations and follow-ups

- **Fuzz sensitivity preview (ADR-0012):** not implemented. It needs a separate result path,
  a fuzz port/seed, and an explicit label; it must never replace the primary comparison.
- **Exact-clock exam time (ADR-0022):** not implemented; the day-level approximation is now
  disclosed.
- **Weights (ADR-0017):** no trusted source exists; `w = 1` remains the only default.
- Remaining open ADRs: 0013, 0014, 0015, 0016, 0018, 0019, 0020.

## Status

**Complete.** The next decision batch is ADR-0015 (time caps), ADR-0016 (new cards), and
ADR-0019 (calibration).
