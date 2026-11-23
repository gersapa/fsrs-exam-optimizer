---
title: "SLICE-01 — Read-only vertical slice"
summary: "Package skeleton, contracts, FSRS adapter, no-review evaluator, and greedy baseline with parity, determinism, and no-write evidence."
status: "Complete"
date: "2026-11-22"
---

# SLICE-01 — Read-only vertical slice

- **Date:** 2026-11-22
- **Objective:** Stand up the library offline: versioned DTOs, ports, typed errors, the
  authoritative `fsrs_core` adapter, the ADR-0026 no-review evaluator, and a deterministic
  greedy baseline behind `ScheduleOptimizer`.
- **Requirement IDs / ADRs:** REQ-API-001, REQ-MEM-001, REQ-SIM-001, REQ-OBJ-001;
  ADR-0001/0003/0005/0021/0024/0025/0026/0028.
- **Workstream / owned paths:** library core — `pyproject.toml`, `src/fsrs_exam_optimizer/`,
  `tests/`.
- **In scope:** package skeleton; neutral DTOs and validation; ports; typed errors; FSRS
  adapter; no-extra-review baseline; greedy gain-per-attempt baseline; parity, determinism,
  feasibility, and import-boundary tests.
- **Out of scope:** Monte Carlo, behavior fitting, simulation of relearning costs, time caps,
  new-card allocation, scenario comparison, rolling replan, app adapter, 25k benchmark.

## Files created

| Path | Purpose |
|---|---|
| `pyproject.toml`, `uv.lock`, `.python-version` | Hatchling package `fsrs-exam-optimizer` 0.1.0; Python 3.11; `fsrs-full>=0.4.0,<0.5` via editable sibling |
| `src/fsrs_exam_optimizer/__init__.py`, `api.py`, `version.py` | Public facade: `optimize_schedule`, `no_extra_reviews` |
| `src/fsrs_exam_optimizer/contracts/{models,errors}.py` | Neutral DTOs, validations, typed errors |
| `src/fsrs_exam_optimizer/ports/` | `MemoryModel`, `CalendarPort`, `ScheduleOptimizer` |
| `src/fsrs_exam_optimizer/adapters/fsrs.py` | `FsrsCalendar`, `FsrsMemoryModel` over `PyFsrsEngine` 0.4.0 |
| `src/fsrs_exam_optimizer/domain/` | Allowed-day projection, scope, terminal objective |
| `src/fsrs_exam_optimizer/evaluation/baseline.py` | No-extra-review evaluator |
| `src/fsrs_exam_optimizer/optimizers/greedy.py` | Deterministic gain-per-attempt baseline |
| `tests/` | `unit` (54), `contract` (7), `parity` (28), `architecture` (3) |

## Acceptance criteria and results

| Criterion | Evidence |
|---|---|
| Exact parity with `fsrs_core` 0.4.0 | 4 states × 4 ratings review transitions, previews, engine retrievability, RSD primitive, elapsed rule, retention override, and `parameter_hash` all match the direct engine call |
| Simulated transitions never fuzz | Adapter passes `fuzzing=False`; repeated transitions are identical even with `enable_fuzzing=True` |
| Deterministic output | Same snapshot/scenario/model produce identical `to_dict()` and `run_id` |
| Feasible plans | Daily/total caps respected; only allowed, non-blackout days before the exam; never more than one action per card |
| No writes | No storage imports; `fsrs_core` confined to `adapters/`; snapshot fingerprint unchanged after optimization; preset map and result maps immutable |
| Typed refusals | New-card policy, time cap, non-no-review baseline, and unknown optimizer raise `UnsupportedCapability` |
| ADR-0026 terminal rule | NEW = `0.0` and counted as unlearned; REVIEW = RSD primitive; LEARNING/RELEARNING = engine retrievability |

## Commands executed and actual results

```powershell
uv sync
# Resolved 16 packages; installed fsrs-exam-optimizer 0.1.0 and fsrs-full 0.4.0 (editable).
# Python pinned to 3.11 via .python-version; fsrs_core._native imports on CPython 3.11.6.

uv run ruff check .
# All checks passed!

uv run mypy src
# Success: no issues found in 20 source files

uv run pytest tests/unit tests/contract tests/parity tests/architecture
# 92 passed in 0.26s
```

Per layer: unit 54 passed, contract 7 passed, parity 28 passed, architecture 3 passed.

End-to-end smoke on a synthetic snapshot (one REVIEW card, one NEW card, one attempt/day,
total cap 2): status `feasible`, `run_id` `run-5f5168987e4d0a60`, baseline weighted recall
0.8406 → optimized 0.9875, one action on 2026-12-01 (the last allowed day). Values are
`VERIFIED CURRENT CODE` for this synthetic input, not a real-world forecast.

## Sibling state

- `fsrs_cards` and `fsrs-full` were treated as read-only. `git status` in `fsrs-full` is
  clean after `uv sync`; no source file was modified.
- The editable install reuses the sibling's abi3 native extension; `fsrs_core.__version__` is
  `0.4.0`.

## Design decisions recorded

- `MemoryModel` binds its `CalendarPort` at construction rather than accepting it on every
  call. The elapsed rule stays in `fsrs_core`; callers cannot pass a mismatched calendar.
- A planned action is a submitted rating; daily and total caps count one attempt per action.
  Relearning attempts induced by failures are **not** simulated yet (SLICE-05).
- Greedy evaluates one deterministic `Good` transition per card/day and schedules at most one
  action per card. `quality.deterministic_estimate = True` and warnings state the proxy.
- `new_card_policy.mode != "none"`, time caps, and non-`no_extra_reviews` baselines are
  refused rather than ignored.

## Known limitations / unverified assumptions

- Predictions are a deterministic Good-outcome proxy, not a calibrated expectation; no
  aleatoric or Monte Carlo uncertainty is reported.
- No relearning-cost simulation; expected attempts equal planned actions, not the eventual
  number of submissions after failures.
- No time-budget model; no new-card pool; no scenario comparison, inverse workload, or rolling
  replan (proposal only).
- The application database is still 0 bytes; no real-data validation was possible.
- The 25,000-card benchmark was **not** run in this slice; Gate 1 remains open.
- G1 is partial: transition/retrievability parity and no-write are proven; calendar/DST
  hardening is SLICE-02.

## Status

**Complete.** Gate 1 (Phase 1) is not passed: it still needs SLICE-02–05 and the 25k
benchmark.
