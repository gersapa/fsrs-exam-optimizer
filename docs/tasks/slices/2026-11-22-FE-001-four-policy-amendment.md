---
title: "FE DE ERRATAS 001 — Four-policy specification amendment"
summary: "Current-state assessment, documentation reconciliation, and implementation plan for ADR-0029."
status: "Documented; implementation pending"
date: "2026-11-22"
---

# FE DE ERRATAS 001 — Four-policy specification amendment

- **Date:** 2026-11-22
- **Type:** specification amendment / documentation reconciliation, not a completed code slice.
- **Authority:** owner-supplied FE DE ERRATAS 001, recorded as
  [ADR-0029](../../decisions/0029-four-policy-evaluation.md) (Accepted).
- **Branch:** `feat/slice-01-05-vertical-slice` with uncommitted SLICE-06 and amendment changes.

## A. Current-state assessment

| Area | State |
|---|---|
| Package | `fsrs-exam-optimizer` 0.1.0; SLICE-01–06 complete |
| Policy A | Implemented as `evaluate_no_extra_reviews` / `no_extra_reviews`, semantic `NO_REVIEWS` |
| Policy D | Greedy prototype only (`GreedyOptimizer`); Monte Carlo not implemented |
| Policy B | Not implemented; `CONTINUE_STANDARD_POLICY` was only a legacy scenario label |
| Policy C | Not implemented |
| `compare_policies` | Not implemented |
| Simulator | Implemented and reusable by B, C, D |
| Grade model | Generic fallback only; calibration blocked on reset-safe history (F-01) |
| Benchmark | Original Gate 1 passed for A vs greedy D only |

## B. Conflicts identified and resolved in documentation

1. `NO_EXTRA_REVIEWS` was used as the baseline name; its semantics are Policy A, but the name
   invites confusion with "continue the regular schedule". Canonical name is now `NO_REVIEWS`;
   `NO_EXTRA_REVIEWS`/`no_extra_reviews` are compatibility aliases.
2. `CONTINUE_STANDARD_POLICY` was an optional baseline, not a first-class policy. It is now the
   legacy label for `REGULAR_FSRS` (B), the reference for the primary comparison.
3. The primary comparison was ambiguous. It is now explicitly `Δ_optimizer = E_D − E_B`.
4. Only two policies were mentioned in the benchmark and orchestration docs. All active docs
   now use the four canonical names and all five comparisons.
5. ADR-0011 is marked superseded by ADR-0029; its historical text is preserved.
6. Gate 1's A-vs-greedy result is retained as historical evidence but is insufficient for
   cross-policy claims; `GATE-1B` is added to the roadmap and transition plan.
7. Documentation claimed no implementation or stale gap status in places; status sections were
   reconciled with SLICE-01–06.

No source code or behavior was changed by this amendment. The existing API remains additive:
`no_extra_reviews` and `optimize_schedule` keep their current behavior.

## C. Documentation updated

- `CLAUDE.md`, `README.md`
- `docs/product/PROJECT_BRIEF.md`
- `docs/architecture/{00_INVARIANTS,01_ARCHITECTURE,02_CONTRACTS,04_BEHAVIOR_AND_MEMORY,05_MONTE_CARLO_ENGINE,06_ORCHESTRATION_AND_OBJECTIVES,07_SCENARIOS_AND_EXAMPLES,08_VALIDATION,09_INTEGRATION_AND_OPERATIONS,10_IMPLEMENTATION_PLAN}.md`
- `docs/architecture/diagrams/system_architecture.mmd` (policy framework and A evaluator added)
- `docs/contracts/README.md`, `docs/contracts/examples/scenario.json`,
  new `docs/contracts/examples/policy_comparison.json`
- `docs/decisions/README.md`, new `docs/decisions/0029-four-policy-evaluation.md`,
  `docs/decisions/0011-baseline-definitions.md` (superseded notice)
- `docs/glossary.md`
- `docs/reference/audit-traceability.md` (amendment note; audit findings preserved)
- `docs/testing.md`
- `docs/tasks/slice-roadmap.md`, `docs/tasks/transition-plan.md`
- `docs/README.md`, `docs/tasks/slices/README.md`

The non-editable `docs/reference/architecture-infographic.png` was **not** updated; the editable
Mermaid source now carries the policy framework and the PNG should be regenerated before being
presented as current.

## D. Policies present and added

Present before this amendment:

- Policy A semantics (`no_extra_reviews` evaluator).
- A greedy Policy-D prototype.
- A reusable event simulator and fallback grade model.

Added as specification (not yet code):

- Four canonical policy identifiers and legacy alias rules.
- `PolicyComparison` DTO shape, five comparison values, primary `E_D − E_B`.
- `compare_policies` facade.
- `REGULAR_FSRS` selection adapter and `FSRS_PLUS_OPTIMIZED` composition requirements.
- Fair-comparison rules and the required edge-case tests.

## E. Remaining work and dependencies

| Order | Slice | Deliverable |
|---|---|---|
| 1 | POLICY-01 | IDs, DTOs, five deltas, aliases, facade shell, contract tests |
| 2 | POLICY-02 | `REGULAR_FSRS` adapter with verified/documented selection rules |
| 3 | POLICY-03 | `FSRS_PLUS_OPTIMIZED` residual-capacity composition |
| 4 | POLICY-04 | `FULLY_OPTIMIZED` greedy adapter and end-to-end comparison |
| 5 | GATE-1B | Four-policy 25k benchmark, paired seeds, capacity allowed/used |
| 6 | SLICE-08 | Monte Carlo `FULLY_OPTIMIZED` and paired comparison |
| Blocked | SLICE-07 | Real calibration; needs reset-safe history (F-01) or an explicit synthetic decision |

## F. Verification

Documentation-only amendment; code was not changed. The existing suite was re-run:

```powershell
uv run ruff check .                    # All checks passed
uv run mypy src                        # Success: 26 source files
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property
                                       # 342 passed
uv run pytest tests/performance -m slow  # 2 passed
```

No policy-comparison implementation tests exist yet; they belong to POLICY-01..04 and
GATE-1B. No existing test or application behavior was altered.

## G. Compatibility

- Additive only: `optimize_schedule` and `no_extra_reviews` keep working.
- Policy aliases are accepted at input boundaries; canonical names are emitted.
- No database migration and no change to the application or its review path.
- The contract schema advances only when `PolicyComparison` is implemented (POLICY-01).

## H. Consistency confirmation

All active documentation now uses the same four names and meanings:
`NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, `FULLY_OPTIMIZED`; the primary metric is
`E_D − E_B`; the five comparison names are consistent. Historical slice records and ADR-0011
retain pre-amendment terminology and are explicitly historical.
