---
title: "Slice roadmap"
summary: "Current milestone, slice table, handoff order, and verification baseline."
status: "Active"
date: "2026-11-22"
---

# Slice roadmap

**Baseline:** documentation-only repository at the initialization commit. `fsrs_cards` @
`37ba588`; `fsrs-full` @ `70d897e` (0.4.0), both `master`. See
[`../PROJECT-INITIALIZATION-REPORT.md`](../PROJECT-INITIALIZATION-REPORT.md).

**Current milestone:** M1 — first read-only vertical slice (SLICE-01) awaiting owner approval.
**Active workstreams:** none.
**Last evidence:** SLICE-00 verification complete, then re-verified after the sibling update
(SLICE-00R) — see
[`slices/2026-11-22-SLICE-00-verification.md`](slices/2026-11-22-SLICE-00-verification.md)
and [`slices/2026-11-22-SLICE-00R-reverification.md`](slices/2026-11-22-SLICE-00R-reverification.md).
No implementation, build, or test run exists yet.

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
| SLICE-01 | Read-only vertical slice: package skeleton (`fsrs-full>=0.4.0,<0.5`), DTOs, ports, typed errors, FSRS adapter, no-review evaluator, greedy baseline | REQ-API-001, REQ-MEM-001, REQ-SIM-001, REQ-OBJ-001, ADR-0001/0003/0005/0024/0025/0026/0028 | **Ready for owner approval** |
| SLICE-02 | `MemoryModel` adapter over `fsrs_core` with parity tests | REQ-MEM-001, ADR-0003 | Planned |
| SLICE-03 | Snapshot contract and no-write integration test | REQ-SIM-001, NFR-DATA-001 | Planned |
| SLICE-04 | No-extra-review RSD evaluator and baseline result | REQ-OBJ-001, ADR-0011 | Planned |
| SLICE-05 | Greedy marginal-gain scheduler with hard attempt budgets | REQ-BUD-001, ADR-0009 | Planned |
| SLICE-06 | Stochastic event simulator with invariant/property tests | REQ-SIM-001, REQ-CAL-001 | Planned |
| SLICE-07 | Grade/relearning behavior model with calibration report | REQ-BEH-001, ADR-0019 | Planned |
| SLICE-08 | Monte Carlo policy search and paired policy comparison | ADR-0002, ADR-0009, ADR-0018 | Planned |
| SLICE-09 | Orchestration: scenarios, frontier, new-card allocation | REQ-API-002..004 | Planned |
| SLICE-10 | Rolling replanning with progress ledger | REQ-API-005, ADR-0008 | Planned |
| SLICE-11 | Optional application adapter and live-mode ADR | ADR-0013 | Future |

## Transition

The app-side migration from `exam_revision` is sequenced in
[`transition-plan.md`](transition-plan.md) with the app half in
[`transition-plan-app-side.md`](transition-plan-app-side.md): library offline → read-only
adapter → shadow → advisory preview → live cutover → cleanup. The two sides cross the same
gates (L0–L5) and record paired commits. F-01 must be fixed before real-history fitting; F-02
is removed at live cutover.

## Handoff order

1. SLICE-00 — **complete**; verification only, no production code.
2. Owner reviews the verification matrix and approves the first implementation slice.
3. SLICE-01 (read-only adapter + baseline + greedy), then SLICE-02 (parity hardening), each
   ending with evidence and a review pause.

Do not begin SLICE-01 until the owner accepts the SLICE-00 evidence. Do not implement
optimizers before the contract and parity slices pass. F-01 (reset/sequence) and F-02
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
ADR-0018 (compute budget), ADR-0019 (model pooling), ADR-0021 (distribution name),
ADR-0022 (exam time resolution). None blocks SLICE-00 or SLICE-01 except the package name.

## Verification baseline

```powershell
# After SLICE-01 exists:
uv sync
uv run pytest tests/unit tests/contract -q
uv run ruff check .
uv run mypy src
```

Until then the only verification is documentation-link and repository-state inspection.
Records of completed slices are appended to [`slices/`](slices/README.md).
