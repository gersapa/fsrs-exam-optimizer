---
title: "Slice records"
summary: "Append-only evidence records for completed slices."
status: "Active"
date: "2026-11-22"
---

# Slice records

Each completed slice gets one append-only file named
`YYYY-MM-DD-SLICE-NN-<slug>.md`. Do not rewrite a delivered record; add a correction as a new
record that references it.

## Template

```text
Slice NN — <name>
- Date:
- Objective:
- Requirement IDs / ADRs:
- Workstream / owned paths:
- Files changed:
- In scope / out of scope:
- Acceptance criteria:
- Tests and commands executed:
- Results (actual output, not expectations):
- Documentation updated:
- Known limitations / unverified assumptions:
- Status: complete | partial | blocked
```

## Records

| Record | Status |
|---|---|
| [2026-11-22-SLICE-00-verification.md](2026-11-22-SLICE-00-verification.md) | Complete — read-only interface verification |
| [2026-11-22-SLICE-00R-reverification.md](2026-11-22-SLICE-00R-reverification.md) | Complete — re-verification at `fsrs-full` 0.4.0 |
| [2026-11-22-TRANSITION-P0-gate0.md](2026-11-22-TRANSITION-P0-gate0.md) | Complete — transition Phase 0 / Gate 0 decisions |
| [2026-11-22-SLICE-01-readonly-vertical-slice.md](2026-11-22-SLICE-01-readonly-vertical-slice.md) | Complete — package, contracts, FSRS adapter, baseline, greedy |
| [2026-11-22-SLICE-02-parity-hardening.md](2026-11-22-SLICE-02-parity-hardening.md) | Complete — calendar/DST, adversarial transition, config parity |
| [2026-11-22-SLICE-03-snapshot-contract.md](2026-11-22-SLICE-03-snapshot-contract.md) | Complete — snapshot round-trip and zero-write integration |
| [2026-11-22-SLICE-04-baseline-result.md](2026-11-22-SLICE-04-baseline-result.md) | Complete — baseline provenance, labels, terminal rule |
| [2026-11-22-SLICE-05-budget-accounting.md](2026-11-22-SLICE-05-budget-accounting.md) | Complete — episode-aware attempt budgets |
