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
| [2026-11-22-GATE-1-25k-benchmark.md](2026-11-22-GATE-1-25k-benchmark.md) | Passed — offline 25k/10-day benchmark |
| [2026-11-22-SLICE-06-event-simulator.md](2026-11-22-SLICE-06-event-simulator.md) | Complete — stochastic event simulator and property tests |
| [2026-11-22-FE-001-four-policy-amendment.md](2026-11-22-FE-001-four-policy-amendment.md) | Documented — four-policy specification amendment; implementation pending |
| [2026-11-22-POLICY-01-policy-contract.md](2026-11-22-POLICY-01-policy-contract.md) | Complete — policy IDs, comparison DTOs, five deltas, facade shell |
| [2026-11-22-POLICY-02-regular-fsrs.md](2026-11-22-POLICY-02-regular-fsrs.md) | Complete — Regular FSRS policy, view/index, aggregation |
| [2026-11-22-POLICY-03-fsrs-plus.md](2026-11-22-POLICY-03-fsrs-plus.md) | Complete — residual-capacity supplemental policy |
| [2026-11-22-POLICY-04-full-optimized.md](2026-11-22-POLICY-04-full-optimized.md) | Complete — Policy D, four-policy comparison, statistical layer |
| [2026-11-23-GATE-1B-four-policy-benchmark.md](2026-11-23-GATE-1B-four-policy-benchmark.md) | Passed with limitations — paired four-policy benchmark |
| [2026-11-23-SLICE-08-monte-carlo.md](2026-11-23-SLICE-08-monte-carlo.md) | Complete — bounded Monte Carlo Policy D |
| [2026-11-23-SLICE-07A-synthetic-calibration.md](2026-11-23-SLICE-07A-synthetic-calibration.md) | Complete — synthetic calibration pipeline validation |
| [2026-11-23-SLICE-07B-real-calibration.md](2026-11-23-SLICE-07B-real-calibration.md) | Complete — real per-user calibration; personalized label; 195 observations, test log loss 1.2373 / Brier 0.6849 |
| [2026-11-23-REAL-SENSITIVITY-01.md](2026-11-23-REAL-SENSITIVITY-01.md) | Complete — fallback vs real fitted model; pilot `E_D − E_B` +1.7995 vs +0.2082; sensitivity only |
| [2026-11-23-APP-OPTIMIZER-PIN-C4EB449.md](2026-11-23-APP-OPTIMIZER-PIN-C4EB449.md) | Complete — app optimizer ref moved to `c4eb449`; 37 app tests pass; default model unchanged |
| [2026-11-23-PERSONALIZATION-OPTIN-01.md](2026-11-23-PERSONALIZATION-OPTIN-01.md) | Complete (library) — fallback default, explicit opt-in, sufficiency guardrail; app wiring pending |
| [2026-11-23-EXPORT-LOADER-01.md](2026-11-23-EXPORT-LOADER-01.md) | Complete — app `exam_calibration_observations/1` loader, schema, and contract tests |
| [2026-11-23-LEARNING-CURVE-01.md](2026-11-23-LEARNING-CURVE-01.md) | Complete — growing-prefix held-out log-loss/Brier vs empirical prior; 214 observations, no plateau yet |
| [2026-11-24-APP-CONSUMPTION-01.md](2026-11-24-APP-CONSUMPTION-01.md) | Complete — app opt-in/provenance, schema 51, 1321 backend + 1203 workbench tests, pin `c6ada86` |
| [2026-11-24-GREEDY-EXPECTED-VALUE-01.md](2026-11-24-GREEDY-EXPECTED-VALUE-01.md) | Complete — expected-value `greedy_v2`, optional `last_rating`, MC `expected_gain`; 658 fast tests, 25k greedy 108.7 s |
| [2026-11-24-RELEASE-0.2.0.md](2026-11-24-RELEASE-0.2.0.md) | Complete — 0.2.0 packaging and gates; 658 fast, 6 slow, GATE-1B 793.5 / 289.0 s under ADR-0042 |
| [2026-11-24-DOCS-TRUTH-PASS-03.md](2026-11-24-DOCS-TRUTH-PASS-03.md) | Complete — current pins reconciled; machine-readable pin guard and 60-day truth-pass cadence |
| [2026-11-23-SLICE-09-orchestration.md](2026-11-23-SLICE-09-orchestration.md) | Complete — scenario comparison, frontier, allocation refusal |
| [2026-11-23-SLICE-10-rolling-replan.md](2026-11-23-SLICE-10-rolling-replan.md) | Complete — future-only rolling replanning with a progress ledger |
| [2026-11-23-SLICE-10A-ledger-roundtrip.md](2026-11-23-SLICE-10A-ledger-roundtrip.md) | Complete — versioned ledger JSON round-trip |
| [2026-11-23-SLICE-10B-typed-package.md](2026-11-23-SLICE-10B-typed-package.md) | Complete — `py.typed` marker ships in the wheel |
| [2026-11-23-SLICE-10C-release-hygiene.md](2026-11-23-SLICE-10C-release-hygiene.md) | Complete — version/dependency/docs-index invariants |
| [2026-11-23-SLICE-10D-replan-instant.md](2026-11-23-SLICE-10D-replan-instant.md) | Complete — explicit `replan_at` closes the future-only gap |
| [2026-11-23-ADR-0013-proposal.md](2026-11-23-ADR-0013-proposal.md) | Complete — live-mode options; ADR-0013 remains open |
| [2026-11-23-ADR-0014-proposal.md](2026-11-23-ADR-0014-proposal.md) | Complete — replan-cadence options; ADR-0014 remains open |
| [2026-11-23-ADR-0015-proposal.md](2026-11-23-ADR-0015-proposal.md) | Complete — time-budget options; ADR-0015 remains open |
| [2026-11-23-ADR-0016-proposal.md](2026-11-23-ADR-0016-proposal.md) | Complete — new-card options; ADR-0016 remains open |
| [2026-11-23-ADR-0018-proposal.md](2026-11-23-ADR-0018-proposal.md) | Complete — compute-budget options; ADR-0018 remains open |
| [2026-11-23-ADR-0019-proposal.md](2026-11-23-ADR-0019-proposal.md) | Complete — calibration/pooling options; ADR-0019 remains open |
| [2026-11-23-ADR-0022-proposal.md](2026-11-23-ADR-0022-proposal.md) | Complete — exam-time resolution options; ADR-0022 remains open |
| [2026-11-23-ADR-0012-proposal.md](2026-11-23-ADR-0012-proposal.md) | Complete — fuzz options; ADR-0012 remains open |
| [2026-11-23-ADR-0020-proposal.md](2026-11-23-ADR-0020-proposal.md) | Complete — validation-strategy options; ADR-0020 remains open |
| [2026-11-23-ADR-0017-proposal.md](2026-11-23-ADR-0017-proposal.md) | Complete — weighted-objective options; ADR-0017 remains open |
| [2026-11-23-ADR-DECISIONS-01-truth-pass.md](2026-11-23-ADR-DECISIONS-01-truth-pass.md) | Complete — stale-status reconciliation and weighted selection enforcement |
| [2026-11-23-ADR-DECISIONS-02-decisions.md](2026-11-23-ADR-DECISIONS-02-decisions.md) | Complete — ADR-0012/0017/0022 accepted; modeling disclosures added |
| [2026-11-23-ADR-DECISIONS-03-decisions.md](2026-11-23-ADR-DECISIONS-03-decisions.md) | Complete — ADR-0015/0016/0019 accepted; facade refusals covered |
| [2026-11-23-ADR-DECISIONS-04-decisions.md](2026-11-23-ADR-DECISIONS-04-decisions.md) | Complete — ADR-0013/0014/0018/0020 accepted; register closed |
| [2026-11-23-ADR-0018-implementation.md](2026-11-23-ADR-0018-implementation.md) | Complete — work-unit budget and optional time guard with partial labels |
| [2026-11-23-EVIDENCE-01-f11-memory.md](2026-11-23-EVIDENCE-01-f11-memory.md) | Complete — F-11 dual-path parity closed; Gate-1 25k memory measured |
| [2026-11-23-SLICE-12-json-schemas.md](2026-11-23-SLICE-12-json-schemas.md) | Complete — four v1 JSON Schemas; examples regenerated and validated |
| [2026-11-23-SLICE-12A-baseline-schema.md](2026-11-23-SLICE-12A-baseline-schema.md) | Complete — BaselineForecast schema completes the public result set |
| [2026-11-23-SLICE-13-f10-observations.md](2026-11-23-SLICE-13-f10-observations.md) | Complete — F-10 canonical ordering and reset-episode segmentation |
| [2026-11-23-SLICE-12B-ledger-schema.md](2026-11-23-SLICE-12B-ledger-schema.md) | Complete — ProgressLedger schema extends the persisted contract |
| [2026-11-23-GATE-1B-memory.md](2026-11-23-GATE-1B-memory.md) | Complete — GATE-1B four-policy Python memory measured (55.6 MiB historical proxy; clean rerun 55.5) |
| [2026-11-23-SLICE-12C-orchestration-schemas.md](2026-11-23-SLICE-12C-orchestration-schemas.md) | Complete — ten public payload schemas frozen |
| [2026-11-23-SLICE-12D-observation-simulation-schemas.md](2026-11-23-SLICE-12D-observation-simulation-schemas.md) | Complete — all twelve JSON-emitting DTOs covered |
| [2026-11-23-SLICE-13A-reset-exclusion.md](2026-11-23-SLICE-13A-reset-exclusion.md) | Complete — calibration excludes post-reset history by default |
| [2026-11-23-SLICE-13B-observation-properties.md](2026-11-23-SLICE-13B-observation-properties.md) | Complete — property tests for canonical ordering and episodes |
| [2026-11-23-SLICE-14-fuzz-preview.md](2026-11-23-SLICE-14-fuzz-preview.md) | Complete — seedable fuzz sensitivity preview against fsrs-full 0.4.1 |
| [2026-11-23-SIBLING-PIN-01-0-4-1.md](2026-11-23-SIBLING-PIN-01-0-4-1.md) | Complete — fsrs-full re-pinned to 0.4.1 (`5e3910e`) |
| [2026-11-23-SLICE-15-scenario-roundtrip.md](2026-11-23-SLICE-15-scenario-roundtrip.md) | Complete — ExamScenario full serialization and round-trip |
| [2026-11-23-SLICE-16-compute-profiles.md](2026-11-23-SLICE-16-compute-profiles.md) | Complete — batch and interactive compute profiles |
| [2026-11-23-SLICE-17-packaging.md](2026-11-23-SLICE-17-packaging.md) | Complete — wheel/sdist build, metadata, changelog |
| [2026-11-23-GATE-1B-release-run.md](2026-11-23-GATE-1B-release-run.md) | Complete — clean GATE-1B timing and five-rollout memory |
| [2026-11-23-SLICE-18-budget-properties.md](2026-11-23-SLICE-18-budget-properties.md) | Complete — work-unit budget property invariants |
| [2026-11-23-DOC-AUDIT-01.md](2026-11-23-DOC-AUDIT-01.md) | Complete — documentation consistency audit |
| [2026-11-23-ANKI-00-coverage.md](2026-11-23-ANKI-00-coverage.md) | Complete — aggregate Anki coverage; 23,542 usable reviews, 9,474 since 2025-08 |
| [2026-11-23-ANKI-01-observations.md](2026-11-23-ANKI-01-observations.md) | Complete — revlog importer; 10,862 external observations since 2025-01-01 |
| [2026-11-23-ANKI-02-external-calibration.md](2026-11-23-ANKI-02-external-calibration.md) | Complete — labelled external calibration; primary window beats full history held-out |
| [2026-11-23-ANKI-03-duration-model.md](2026-11-23-ANKI-03-duration-model.md) | Complete — exploratory duration summaries; model-only, no time admission |
| [2026-11-23-APP-DATA-01-profile-verification.md](2026-11-23-APP-DATA-01-profile-verification.md) | Complete — active app profile is populated; the "0 bytes" claim corrected |
| [2026-11-23-DOC-TRUTH-PASS-02.md](2026-11-23-DOC-TRUTH-PASS-02.md) | Complete — current-state docs reconciled after ADR decisions |
| [2026-11-23-ADR-0034-time-cap-boundary.md](2026-11-23-ADR-0034-time-cap-boundary.md) | Complete — review-time caps hidden in the app v0 |
| [2026-11-23-CI-01-github-actions.md](2026-11-23-CI-01-github-actions.md) | Complete — fast GitHub Actions gate; green run in CI-01B |
| [2026-11-23-CI-01A-private-sibling-token.md](2026-11-23-CI-01A-private-sibling-token.md) | Complete via CI-01B — token configured; green run |
| [2026-11-23-CI-01B-first-green-run.md](2026-11-23-CI-01B-first-green-run.md) | Complete — first green Actions run (1m5s) |
| [2026-11-23-APP-PIN-01-reverification.md](2026-11-23-APP-PIN-01-reverification.md) | Complete — app re-verified at `2e86b2c`; re-pin then pending (historical) |
| [2026-11-23-APP-PIN-01A-adapter-reverification.md](2026-11-23-APP-PIN-01A-adapter-reverification.md) | Complete — adapter committed at `b877a99`, Gate 2 tests pass; re-pin then pending (historical) |
| [2026-11-23-APP-PIN-01B-advisory-reverification.md](2026-11-23-APP-PIN-01B-advisory-reverification.md) | Complete — advisory integration at `7ac9307`; targeted tests pass; re-pin then pending (historical) |
| [2026-11-23-APP-PIN-01C-pin-correction.md](2026-11-23-APP-PIN-01C-pin-correction.md) | Complete — app pin corrected to `146c671` (ADR-0032); 21 targeted app tests pass |
| [2026-11-23-APP-PIN-01D-f01-pin-correction.md](2026-11-23-APP-PIN-01D-f01-pin-correction.md) | Complete — pin corrected to `c3781ed` (ADR-0033); F-01 resolved app-side; 24 targeted app tests pass |
| [2026-11-23-APP-PIN-01E-optimizer-completion.md](2026-11-23-APP-PIN-01E-optimizer-completion.md) | Complete — verified at `7673faf`; pin corrected to `7673faf` (ADR-0035) |

Records dated before FE DE ERRATAS 001 use the legacy baseline names (`NO_EXTRA_REVIEWS`,
`CONTINUE_STANDARD_POLICY`); they are historical evidence and are not rewritten. The canonical
names are defined in [ADR-0029](../../decisions/0029-four-policy-evaluation.md).
- [2026-11-29 REV-01..08 — revision engine](2026-11-29-REV-01-revision-engine.md)
