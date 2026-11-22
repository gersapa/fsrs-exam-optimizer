---
title: "Slice roadmap"
summary: "Current milestone, slice table, handoff order, and verification baseline."
status: "Active"
date: "2026-11-22"
---

# Slice roadmap

**Baseline:** documentation-only repository at the initialization commit. `fsrs_cards` @
`055f41a`; `fsrs-full` @ `6c2670a` (both `master`). See
[`../PROJECT-INITIALIZATION-REPORT.md`](../PROJECT-INITIALIZATION-REPORT.md).

**Current milestone:** M1 — first read-only vertical slice (SLICE-01) awaiting owner approval.
**Active workstreams:** none.
**Last evidence:** SLICE-00 verification complete — see
[`slices/2026-11-22-SLICE-00-verification.md`](slices/2026-11-22-SLICE-00-verification.md).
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
| SLICE-00 | Read-only Phase 0 verification of `fsrs_cards` and `fsrs-full`; confirm audit paths, semantics, and drift | ADR-0023, R-001 | **Complete** (2026-11-22) |
| SLICE-01 | Read-only vertical slice: package skeleton, DTOs, ports, typed errors, FSRS adapter, no-review evaluator, greedy baseline | REQ-API-001, REQ-MEM-001, REQ-SIM-001, REQ-OBJ-001, ADR-0001/0003/0005 | **Ready for owner approval** |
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

## Handoff order

1. SLICE-00 — **complete**; verification only, no production code.
2. Owner reviews the verification matrix and approves the first implementation slice.
3. SLICE-01 (read-only adapter + baseline + greedy), then SLICE-02 (parity hardening), each
   ending with evidence and a review pause.

Do not begin SLICE-01 until the owner accepts the SLICE-00 evidence. Do not implement
optimizers before the contract and parity slices pass. F-01 (reset/sequence) and F-02
(`exam_revision` import) must be resolved before any live integration.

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
