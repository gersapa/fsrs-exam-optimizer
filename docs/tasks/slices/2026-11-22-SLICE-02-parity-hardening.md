---
title: "SLICE-02 — Parity hardening"
summary: "Calendar/DST, adversarial transition, and configuration parity against fsrs-core 0.4.0, plus preflight preset validation."
status: "Complete"
date: "2026-11-22"
---

# SLICE-02 — Parity hardening

- **Date:** 2026-11-22
- **Objective:** Harden exact parity with `fsrs-full` 0.4.0 across calendar/DST semantics,
  adversarial card/config states, and engine-boundary failures; refuse invalid presets before
  any planning work.
- **Requirement IDs / ADRs:** REQ-MEM-001; ADR-0003, ADR-0024, ADR-0027.
- **Workstream / owned paths:** library core — `src/fsrs_exam_optimizer/{ports,adapters,api}.py`,
  `tests/`.
- **In scope:** parity tests and one preflight-validation hardening change. Out of scope: the
  25k benchmark, property/statistical layers, and any optimizer behavior change.

## Code change

Added `MemoryModel.validate_preset` (port), implemented with `engine.validate_config` in
`FsrsMemoryModel`, and called it for every snapshot preset in the public facade before
evaluation or optimization. Previously an out-of-bounds 21-weight vector could pass DTO
construction and surface only at the first simulated review — or never, when no review was
needed (e.g. an all-NEW snapshot baseline). It now raises `InvalidMemorySnapshot` before any
planning, with the engine's own message.

No FSRS formula or state-machine behavior was changed.

## Parity tests added

| Area | Coverage |
|---|---|
| Calendar | 6 zones × 4 day-start hours compared to `StudyCalendar` across DST and generic instants; study-day labels, day starts, elapsed counts, day partitioning |
| DST specifics | Berlin 23 h/25 h days, Lord Howe 23.5 h/24.5 h days, Chatham spring-forward gap boundary, Kathmandu +5:45 boundary, `day_start_hour` 0 and 23 |
| Typed calendar errors | naive datetime, invalid zone, and invalid hour raise `InvalidScenario` |
| Domain projection | fall-back week allowed days, strictly increasing review instants, 25-hour day, blackout on the DST day, explicit dates, plan-start clamp |
| Transitions | same-day vs next-day; learning/relearning steps at and past the end; Again restart; empty learning/relearning step lists; maximum interval 1 (including no clamping of learning steps); stability 0.001 and 1e9; difficulty 1.0/10.0; retention 0.7/0.99; ten consecutive lapses; exact half-to-even interval ties; preview parity |
| Configuration | field-by-field preset mapping, parameter-hash parity, empty step conversion, interval/retention bounds, rejection parity for malformed configs, out-of-bounds weights accepted at construction but rejected by the engine |
| Preflight | invalid preset rejected by `validate_preset`, `no_extra_reviews`, and `optimize_schedule` |

## Commands executed and actual results

```powershell
uv run ruff check .
# All checks passed!

uv run mypy src
# Success: no issues found in 20 source files

uv run pytest tests/unit tests/contract tests/parity tests/architecture
# 286 passed in 0.62s
```

Per layer: unit 61, contract 7, parity 215, architecture 3.

## Sibling state

`fsrs-full` source remained clean (`git status --porcelain` empty); only its build artifacts
are reused by the editable install.

## Known limitations / unverified assumptions

- Still no application/real-data validation (the app database remains empty).
- The 25,000-card, 10-day benchmark was not run; Gate 1 stays open.
- Fuzzing remains disabled for simulated transitions by design; fuzzed scheduling is the
  application's own path, not the optimizer's.
- Property-based and statistical layers do not exist yet.
- The parity tests compare the adapter to the pinned Rust engine, not to the independent
  py-fsrs oracle; that oracle already protects the engine upstream.

## Status

**Complete.** Gate 1 still requires SLICE-03–05 and the offline 25k benchmark.
