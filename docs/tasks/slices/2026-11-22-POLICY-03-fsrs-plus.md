---
title: "POLICY-03 — FSRS_PLUS_OPTIMIZED composition"
summary: "Regular FSRS reviews first, online positive-gain extras only from residual capacity, with no-displacement invariants."
status: "Complete"
date: "2026-11-22"
---

# POLICY-03 — `FSRS_PLUS_OPTIMIZED` composition

- **Date:** 2026-11-22
- **Objective:** Implement Policy C as mandatory `REGULAR_FSRS` selection followed by
  optimizer extras only when residual capacity exists and the extra has positive deterministic
  gain; never displace regular reviews in the default form.
- **Requirement IDs / ADRs:** REQ-POL-003, REQ-SIM-001; ADR-0029, D1-A, D8.
- **Workstream / owned paths:** `policies/greedy_gain.py`,
  `policies/fsrs_plus_optimized.py`, `evaluation/policy_comparison.py`,
  `ports/policy.py` (full card in candidate), tests, docs.
- **Out of scope:** capacity reservation variants (D8), Policies D, Monte Carlo.

## Implementation

- `GreedyGainPolicy` builds one shortlist per study day from `PolicyView.all_candidates`:
  - one deterministic Good transition at the decision instant;
  - gain = terminal recall after the transition minus terminal recall now;
  - only positive-gain cards are eligible; order is gain descending, then card id;
  - reviewed/pending cards disappear through the simulator's live eligibility set;
  - the shortlist is not rebuilt within a day, so the policy stops when it is exhausted.
- `FsrsPlusOptimizedPolicy`:
  - delegates to `RegularFsrsPolicy` first;
  - returns a due card whenever one exists, regardless of any extra's gain;
  - only when B returns `None` does it consult the greedy shortlist;
  - `FsrsPlusConfig(extras_enabled=False)` returns exactly B's operational path;
  - nonzero `reserve_attempts`/`reserve_fraction` is refused with `UnsupportedCapability`
    because reserving capacity would displace mandatory regular reviews and needs a separately
    named variant/ADR (D8).
- Registered as `FSRS_PLUS_OPTIMIZED` with multi-rollout aggregation. The default
  `compare_policies` call now fails closed naming only `FULLY_OPTIMIZED`.
- `PolicyCandidate.card` carries the full neutral state for scoring policies.

## Tests

- Unit: B-first selection; extras only after the due queue empties; disabled extras match B;
  zero gain selects nothing (flat stub model); reserve config refused; invalid config refused;
  policy ids stable.
- Property: C with extras disabled matches B on attempts, actions, grade counts, and recall
  across random caps/seeds; C with extras enabled preserves caps and input fingerprints.
- Integration: A/B/C comparison with a not-due extra card; C uses at least B's attempts,
  respects caps, has a schedule, and produces `supplemental_vs_regular`.
- Performance: 2,000-card online shortlist build under a generous bound.

## Commands executed and actual results

```powershell
uv run ruff check .
# All checks passed!

uv run mypy src
# Success: no issues found in 35 source files

uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property
# 392 passed in 5.08s

uv run pytest tests/performance -m slow
# 4 passed in 47.16s
```

Per layer: unit 125, contract 30, parity 223, architecture 3, integration 7, property 4,
performance 4.

## Known limitations

- Extras use a one-step deterministic Good proxy, not a full-horizon/expected-attempt value;
  downstream obligations are enforced by the simulator but not priced in the ranking.
- The shortlist is built once per day and not re-scored after each extra.
- `extras_enabled=False` matches B's operational path, not its policy/run identifiers.
- No capacity-reservation variant; D8 requires an ADR.
- Policy D and the four-policy benchmark remain unimplemented.

## Status

**Complete.** Next: POLICY-04 (`FULLY_OPTIMIZED` greedy adapter and end-to-end comparison).
