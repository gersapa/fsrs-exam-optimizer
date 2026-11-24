# Changelog

All notable changes to `fsrs-exam-optimizer` are recorded here. The package is pre-1.0; the
public contracts are versioned separately (`SCHEMA_VERSION` 0.1.0, `POLICY_SCHEMA_VERSION`
0.2.0, orchestration/calibration 0.1.0).

## [0.1.0] — 2026-11-23

First complete offline release candidate.

### Contracts and engines
- Neutral, versioned DTOs and typed errors; no app, ORM, or `exam_revision` dependency.
- Authoritative FSRS-6 adapter over `fsrs-full` 0.4.1 (`5e3910e`); parity covers every state
  and rating, calendar/DST, both retrievability paths, and seeded fuzz draws.
- Greedy and bounded Monte Carlo optimization engines behind `ScheduleOptimizer`.

### Policies and orchestration
- Four-policy evaluation: `NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`,
  `FULLY_OPTIMIZED`; all five comparisons, primary `E_D − E_B`.
- Scenario comparison, inverse-workload frontier, and rolling replanning with a versioned
  `ProgressLedger`.
- New-card allocation and time-budget admission remain typed unsupported by decision
  (ADR-0016/ADR-0015).

### Evidence and correctness
- GATE-1B four-policy 25k benchmark; clean release run passed staggered 454.5 s and legacy
  190.5 s, with 55.5 MiB (one-rollout proxy) and 61.7 MiB (five-rollout) Python memory.
- Deterministic work-unit budget and optional wall-clock guard with partial-result labels
  (ADR-0018); published batch/interactive starting profiles.
- Fuzz sensitivity preview with a seedable draw, separate from the primary comparison
  (ADR-0012).
- Canonical review-log ordering and reset-episode exclusion in calibration (F-10/F-01
  guardrail).
- JSON Schemas for all twelve JSON-emitting DTOs; full `ExamScenario` JSON round-trip.

### Known limitations
- Synthetic and uncalibrated only; no real fitted grade model.
- No app adapter in this repository. CI is a fast gate; performance and GATE-1B remain manual
  release checks.
- Fuzz preview requires `fsrs-full>=0.4.1,<0.5`.
- GATE-1B timing is environment-sensitive; the clean release run passed, but re-measure on
  release hardware.
- No license file is declared yet.
