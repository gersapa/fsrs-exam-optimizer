---
title: "POLICY-04 — FULLY_OPTIMIZED and end-to-end comparison"
summary: "Whole-budget greedy Policy D, default four-policy comparison, edge cases, and the statistical test layer."
status: "Complete"
date: "2026-11-22"
---

# POLICY-04 — `FULLY_OPTIMIZED` and end-to-end comparison

- **Date:** 2026-11-22
- **Objective:** Register `FULLY_OPTIMIZED`, make the default `compare_policies` call return all
  four results and five comparisons, and cover the required comparison edge cases.
- **Requirement IDs / ADRs:** REQ-POL-004, REQ-API-006, REQ-OBJ-001; ADR-0029.
- **Workstream / owned paths:** `policies/full_optimized.py`,
  `evaluation/policy_comparison.py`, tests (unit/integration/statistical), docs.
- **Out of scope:** Monte Carlo replacement of D's greedy engine (SLICE-08); GATE-1B benchmark.

## Implementation

- `FullOptimizedPolicy` applies the one-step deterministic Good gain selector across the whole
  budget, with no regular due queue. It is independent of due priority and reviews nothing when
  no candidate has positive gain. Its policy id is `fully_optimized_v1`.
- The default registry now contains all four policies. `compare_policies()` with no policy
  argument returns:
  - canonical order `NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, `FULLY_OPTIMIZED`;
  - all five comparisons, including the primary `optimized_vs_regular`;
  - capacity allowed/used, uncertainty, provenance, and a representative schedule for
    stochastic policies.
- Added `tests/statistical/` to validate pairing metadata, uncertainty, primary denominator, and
  same-seed reproducibility. It makes no superiority claim.

## Edge cases covered

- No due card under B but D has positive value.
- B consumes the full budget, leaving no supplementation.
- Relearning consumes capacity and displaces cards.
- D stops without positive gain (flat stub model).
- D can lose to B (fake evaluator delta test).
- Equal policies produce a zero difference.
- All study days unavailable.
- Learning cards without an ordinary RSD estimate.
- Fallback grade model is labelled `fsrs_profile_defaults` and warns `uncalibrated`.
- Same seed reproduces the comparison; input fingerprint unchanged.

## Commands executed and actual results

```powershell
uv run ruff check .
# All checks passed!

uv run mypy src
# Success: no issues found in 36 source files

uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
# 406 passed in 1.28s

uv run pytest tests/performance -m slow
# 4 passed in 39.22s
```

Per layer: unit 129, contract 30, parity 223, architecture 3, integration 13, property 4,
statistical 4, performance 4.

## Known limitations

- D is a one-step deterministic Good-gain greedy policy, not Monte Carlo; no full-horizon
  expected value or policy search.
- The fallback grade model remains uncalibrated.
- Comparisons are model-based; no four-policy benchmark has run, so no cross-policy claim is
  valid yet (GATE-1B).
- Time caps and new-card introduction remain refused.
- The daily schedule is a representative rollout, not an expectation.

## Status

**Complete.** Next: GATE-1B (four-policy 25k benchmark with paired seeds and uncertainty).
