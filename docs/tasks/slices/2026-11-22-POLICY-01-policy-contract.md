---
title: "POLICY-01 — Policy identity and comparison contract"
summary: "Canonical policy IDs, five-delta comparison DTOs, aliases, and a fail-closed compare_policies facade shell."
status: "Complete"
date: "2026-11-22"
---

# POLICY-01 — Policy identity and comparison contract

- **Date:** 2026-11-22
- **Objective:** Add the canonical four-policy vocabulary and a versioned comparison contract
  without changing existing APIs; fail closed for unimplemented policies.
- **Requirement IDs / ADRs:** REQ-API-006, REQ-OBJ-001; ADR-0029, D5 accepted.
- **Workstream / owned paths:** library core — `contracts/policy_ids.py`,
  `contracts/policy.py`, `evaluation/policy_comparison.py`, `api.py`, exports, tests, docs.
- **Out of scope:** `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, `FULLY_OPTIMIZED` evaluators;
  Monte Carlo; statistical layer; scenario field for policies (rejected by D5).

## Contract implemented

- `PolicyId`: exact values `NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`,
  `FULLY_OPTIMIZED`; ordered canonically by `ALL_POLICIES`.
- Aliases: `NO_EXTRA_REVIEWS`/`no_extra_reviews` → `NO_REVIEWS`;
  `CONTINUE_STANDARD_POLICY`/`continue_standard_policy` → `REGULAR_FSRS`. Unknown values raise
  `InvalidScenario`. Canonical names are the only emitted values.
- `POLICY_SCHEMA_VERSION = "0.2.0"` for the new DTOs; snapshot/schedule remain `0.1.0`.
- D5 accepted: policy selection is a `compare_policies` argument, **not** an `ExamScenario`
  field. Scenario serialization and legacy run IDs are unchanged.
- `PolicyUncertainty`, `PolicyProvenance`, `PolicyResult`, `PolicyComparisonValue`,
  `PolicyComparison`, `PolicyComparisonOptions`.
- `PolicyResult` reports weighted/unweighted/mean recall, attempts used and allowed, optional
  time, attempts by day, optional schedule, uncertainty, provenance, warnings, and optional
  per-rollout recalls.
- `PolicyComparison` reports canonical-order results, all five comparison names, the fixed
  primary `optimized_vs_regular`, shared-conditions fingerprint, seeds, rollout count, pairing,
  and warnings. `to_dict()` is JSON-serializable.
- Five deltas: `regular_vs_none`, `supplemental_vs_regular`, `optimized_vs_regular` (primary),
  `optimized_vs_none`, `optimized_vs_supplemental`. Differences are signed; relative values name
  their denominator policy; zero denominators yield `None`.
- Paired-by-index uncertainty uses per-rollout differences; independent comparison uses
  `sqrt(se_left² + se_right²)`; deterministic pairs report zero error. 95% normal interval.
- `compare_policies(snapshot, scenario, policies=ALL_POLICIES, *, options=None, ...)`:
  POLICY-01 registers only `NO_REVIEWS`. The default four policies raise
  `UnsupportedCapability` naming the missing implementations. A single-policy comparison is
  allowed and reports no pairwise values.

No `ExamScenario` field was added; legacy `optimize_schedule`/`no_extra_reviews` payloads and
run IDs are unchanged.

## Tests added

`tests/unit/test_policy_ids.py`, `tests/unit/test_policy_comparison.py`,
`tests/contract/test_policy_contract.py`:

- canonical values/order, aliases, deduplication, unknown rejection;
- no `policies` scenario field;
- all five deltas, negative results, zero denominator, relative values;
- paired vs independent standard errors, deterministic zero error, single-policy behavior;
- missing-policy typed failure naming B/C/D;
- default facade raises; A-only comparison succeeds;
- deterministic and policy-sensitive run IDs; schema separation;
- serialization and validation errors;
- existing schedule/baseline payloads unchanged.

## Commands executed and actual results

```powershell
uv run ruff check .
# All checks passed!

uv run mypy src
# Success: no issues found in 29 source files

uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property
# 371 passed in 0.95s
```

Per layer: unit 113, contract 28, parity 222, architecture 3, integration 4, property 1.

## Known limitations

- Only Policy A is registered; B/C/D raise `UnsupportedCapability`.
- The default `compare_policies` call therefore fails closed until POLICY-02..04.
- No statistical test layer yet; paired/unpaired arithmetic is unit-tested only.
- `compare_policies` accepts a `grade_model` argument for future use but Policy A does not
  consume it.
- No benchmark/performance claim in this slice.

## Status

**Complete.** Next: POLICY-02 (`REGULAR_FSRS` adapter, policy view, scale index).
