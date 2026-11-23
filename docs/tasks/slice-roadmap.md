---
title: "Slice roadmap"
summary: "Current milestone, slice table, handoff order, and verification baseline."
status: "Active"
date: "2026-11-22"
---

# Slice roadmap

**Baseline:** repository after SLICE-03. `fsrs_cards` @ `37ba588`;
`fsrs-full` @ `70d897e` (0.4.0), both `master`. See
[`../PROJECT-INITIALIZATION-REPORT.md`](../PROJECT-INITIALIZATION-REPORT.md).

**Current milestone:** M2 complete — Gate 1's offline 25k/10-day benchmark is the next unit.
**Active workstreams:** none.
**Last evidence:** SLICE-05 greedy budget accounting
([`slices/2026-11-22-SLICE-05-budget-accounting.md`](slices/2026-11-22-SLICE-05-budget-accounting.md)):
325 tests pass (unit 74, contract 22, parity 222, architecture 3, integration 4); deterministic
Good-path learning/relearning follow-ups now consume daily and total budgets, and candidates
rank by gain per attempt. Earlier: SLICE-04, SLICE-03, SLICE-02, SLICE-01, transition Gate 0,
SLICE-00, and SLICE-00R.

## Milestones

| Milestone | Objective | Exit |
|---|---|---|
| M0 — Verify | Confirm sibling interfaces, DTO mapping, semantics, and data coverage | Phase 0 verification matrix approved |
| M1 — Foundations | Package skeleton, contracts, FSRS adapter, no-write proof | G0/G1 gates |
| M2 — Baseline | No-review evaluator and greedy scheduler | G2 partial |
| M3 — Stochastic | Behavior model and event simulator | G2 |
| M4 — Optimization | Monte Carlo engine and policy comparison | G3 |
| M5 — Orchestration | Scenarios, frontier, allocation, rolling replan | G4 |
| M6 — Integration | Optional live adapter in `fsrs_cards` | G5 |
| M7 — Validation | Prospective evidence | ADR-0020 satisfied |

## Slice table

| Slice | Objective | Requirements / ADRs | Status |
|---|---|---|---|
| SLICE-00 | Read-only Phase 0 verification of `fsrs_cards` and `fsrs-full`; confirm audit paths, semantics, and drift | ADR-0023/0027, R-001 | **Complete; re-verified (SLICE-00R)** |
| SLICE-01 | Read-only vertical slice: package skeleton (`fsrs-full>=0.4.0,<0.5`), DTOs, ports, typed errors, FSRS adapter, no-review evaluator, greedy baseline | REQ-API-001, REQ-MEM-001, REQ-SIM-001, REQ-OBJ-001, ADR-0001/0003/0005/0021/0024/0025/0026/0028 | **Complete** |
| SLICE-02 | Parity hardening: every state/rating, calendar/DST, empty step lists, maximum interval, and adversarial configs against 0.4.0 | REQ-MEM-001, ADR-0003/0027 | **Complete** |
| SLICE-03 | Snapshot contract round-trip and the no-write integration test (adapter-level import path) | REQ-SIM-001, NFR-DATA-001 | **Complete** |
| SLICE-04 | Baseline result with full provenance and the ADR-0026 terminal rule across all states | REQ-OBJ-001, ADR-0011/0026 | **Complete** |
| SLICE-05 | Greedy budget accounting including simulated learning/relearning attempts | REQ-BUD-001, ADR-0006/0009 | **Complete** |
| SLICE-06 | Stochastic event simulator with invariant/property tests | REQ-SIM-001, REQ-CAL-001 | Planned |
| SLICE-07 | Grade/relearning behavior model with calibration report | REQ-BEH-001, ADR-0019 | Planned |
| SLICE-08 | Monte Carlo policy search and paired policy comparison | ADR-0002, ADR-0009, ADR-0018 | Planned |
| SLICE-09 | Orchestration: scenarios, frontier, new-card allocation | REQ-API-002..004 | Planned |
| SLICE-10 | Rolling replanning with progress ledger | REQ-API-005, ADR-0008 | Planned |
| SLICE-11 | Optional application adapter and live-mode ADR | ADR-0013 | Future |

## Transition

The app-side migration from `exam_revision` is sequenced in
[`transition-plan.md`](transition-plan.md): library offline → read-only adapter → shadow →
advisory preview → live cutover → cleanup. Phase 0 / Gate 0 passed 2026-11-22; Phase 1 is
underway with SLICE-01 complete. F-01 must be fixed before real-history fitting; F-02 is
removed at live cutover.

## Handoff order

1. SLICE-00 — **complete**; verification only, no production code.
2. Transition Phase 0 / Gate 0 — **complete**; decisions and prerequisites recorded.
3. SLICE-01 — **complete**; package, contracts, FSRS adapter, baseline, greedy, 92 tests.
4. SLICE-02 — **complete**; calendar/DST, adversarial transitions, config parity, 286 tests.
5. SLICE-03 — **complete**; snapshot JSON round-trip and zero-write read-only integration.
6. SLICE-04 — **complete**; labeled, provenance-bearing baseline and ADR-0026 across states.
7. SLICE-05 — **complete**; episode-aware learning/relearning attempt budgets.
8. Gate 1 — run the offline 25k/10-day benchmark and record provenance/no-write evidence.

Do not implement Monte Carlo before the contract and parity slices pass. Gate 1 additionally
requires SLICE-01–05 and the offline 25k/10-day benchmark. F-01 (reset/sequence) and F-02
(`exam_revision` import) must be resolved before any live integration.

## Deferred prerequisites (decision 2026-11-22)

SLICE-01 may proceed without fixing F-01 or F-02. They are real, but neither blocks read-only
library work. They are sequenced as follows:

| Finding | Blocks | Not blocked | Required guardrail |
|---|---|---|---|
| F-01 reset/sequence collision | Real-history behavior fitting (SLICE-07), read-only profile coverage (G0), live integration | SLICE-01 package, contracts, FSRS adapter, no-review evaluator, greedy baseline | Snapshot adapter must treat a reset (`state=NEW`, `reps=0`, prior logs exist) as an episode boundary; never assume `sequence` is monotonic or unique after reset; order logs by the app's canonical `(review_time, sequence, log_id)`. Do not train behavior models on post-reset history until the app fix is characterized. |
| F-02 app `planning` module imports `exam_revision` | Live application integration (SLICE-11) | All offline library work | Do not import or depend on `exam_revision` in this library. Plan an app-side adapter that replaces `PlanningService`'s planner while keeping app-owned plan persistence. |
| F-03 terminal R for NEW cards | SLICE-01 terminal objective | Nothing else | Adopt a default now: NEW cards contribute `0.0` and are reported separately; LEARNING/RELEARNING use the engine `retrievability` from S/D; REVIEW use RSD. See ADR-0026. |

F-01 is an **application defect** and must be fixed or explicitly accepted by the app owner
before any live optimizer mode ships. It does not change the library's contracts, which are
already reset-safe if the adapter follows the guardrail above.

## Open decisions blocking scope

ADR-0011 (baseline), ADR-0012 (fuzz), ADR-0015 (time admission), ADR-0016 (new cards),
ADR-0018 (compute budget), ADR-0019 (model pooling), ADR-0022 (exam time resolution). None
blocks SLICE-01–05.

## Verification baseline

```powershell
uv sync
uv run ruff check .
uv run mypy src
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration
```

SLICE-01 result: 92 passed. SLICE-02: 286. SLICE-03: 304. SLICE-04: 319. SLICE-05: 325.
Statistical, property, and performance layers do not exist yet. Records of completed slices are
appended to [`slices/`](slices/README.md).
