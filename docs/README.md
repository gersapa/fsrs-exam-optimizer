# Documentation index

**Status:** Active. **Date:** 2026-11-22.

Every Markdown document under `docs/` is linked here. Every ADR is also linked from the
[ADR register](decisions/README.md). Start with [`../CLAUDE.md`](../CLAUDE.md) for the agent
entry point.

## Read order

1. [`product/PROJECT_BRIEF.md`](product/PROJECT_BRIEF.md) — mission, requirements, exclusions.
2. [`architecture/00_INVARIANTS.md`](architecture/00_INVARIANTS.md) — rules, gates, routing.
3. [`architecture/01_ARCHITECTURE.md`](architecture/01_ARCHITECTURE.md) — boundaries and flows.
4. [`architecture/02_CONTRACTS.md`](architecture/02_CONTRACTS.md) — DTOs and errors.
5. [`architecture/03_DATA_MAPPING.md`](architecture/03_DATA_MAPPING.md) — source mapping.
6. [`architecture/04_BEHAVIOR_AND_MEMORY.md`](architecture/04_BEHAVIOR_AND_MEMORY.md) — memory and behavior.
7. [`architecture/05_MONTE_CARLO_ENGINE.md`](architecture/05_MONTE_CARLO_ENGINE.md) — simulation and search.
8. [`architecture/06_ORCHESTRATION_AND_OBJECTIVES.md`](architecture/06_ORCHESTRATION_AND_OBJECTIVES.md) — orchestration.
9. [`architecture/07_SCENARIOS_AND_EXAMPLES.md`](architecture/07_SCENARIOS_AND_EXAMPLES.md) — benchmark scenarios.
10. [`testing.md`](testing.md) and [`architecture/08_VALIDATION.md`](architecture/08_VALIDATION.md) — gates.
11. [`architecture/09_INTEGRATION_AND_OPERATIONS.md`](architecture/09_INTEGRATION_AND_OPERATIONS.md) — integration.
12. [`architecture/10_IMPLEMENTATION_PLAN.md`](architecture/10_IMPLEMENTATION_PLAN.md) — phases.
13. [`architecture/11_DEPENDENCY_MAP.md`](architecture/11_DEPENDENCY_MAP.md) — dependency topology and version policy.
13a. [`architecture/12_REVISION_PLANNER.md`](architecture/12_REVISION_PLANNER.md) — revision planner engine, determinism, envelope.
14. [`decisions/README.md`](decisions/README.md) — decisions and open questions.
15. [`tasks/slice-roadmap.md`](tasks/slice-roadmap.md) — current work.

## Governance and baseline

| Document | Purpose |
|---|---|
| [SDLC-GOVERNANCE.md](SDLC-GOVERNANCE.md) | Process authority: roles, slices, gates, evidence, change control |
| [CONTEXT-DISCIPLINE.md](CONTEXT-DISCIPLINE.md) | Keep Bash/Read/test output small; token-budget rules |
| [tasks/docs-truth-pass.md](tasks/docs-truth-pass.md) | Current-state pin reconciliation runbook and cadence |
| [PROJECT-INITIALIZATION-REPORT.md](PROJECT-INITIALIZATION-REPORT.md) | Dated baseline audit, readiness matrix, risks, gaps |
| [testing.md](testing.md) | Test layers, local gates, coverage expectations |
| [glossary.md](glossary.md) | Shared terminology and metric definitions |

## Product

| Document | Purpose |
|---|---|
| [product/PROJECT_BRIEF.md](product/PROJECT_BRIEF.md) | Mission, objective, requirements, exclusions, success |

## Architecture

| Document | Purpose |
|---|---|
| [architecture/00_INVARIANTS.md](architecture/00_INVARIANTS.md) | Canonical invariants, capabilities, acceptance gates, stop conditions, routing |
| [architecture/01_ARCHITECTURE.md](architecture/01_ARCHITECTURE.md) | Boundaries, adapters, runtime flows, swappability |
| [architecture/02_CONTRACTS.md](architecture/02_CONTRACTS.md) | Versioned input/output contracts and validation |
| [architecture/03_DATA_MAPPING.md](architecture/03_DATA_MAPPING.md) | Source-to-domain mapping and data-quality risks |
| [architecture/04_BEHAVIOR_AND_MEMORY.md](architecture/04_BEHAVIOR_AND_MEMORY.md) | FSRS transition, outcome/cost estimation, uncertainty |
| [architecture/05_MONTE_CARLO_ENGINE.md](architecture/05_MONTE_CARLO_ENGINE.md) | Event simulation, search, rolling replanning |
| [architecture/06_ORCHESTRATION_AND_OBJECTIVES.md](architecture/06_ORCHESTRATION_AND_OBJECTIVES.md) | Other user questions from one engine |
| [architecture/07_SCENARIOS_AND_EXAMPLES.md](architecture/07_SCENARIOS_AND_EXAMPLES.md) | 25k cards, 12-day horizon, 10 study days, 500 attempts |
| [architecture/08_VALIDATION.md](architecture/08_VALIDATION.md) | Functional, statistical, comparative, performance criteria |
| [architecture/09_INTEGRATION_AND_OPERATIONS.md](architecture/09_INTEGRATION_AND_OPERATIONS.md) | Integration, persistence ownership, safety |
| [architecture/10_IMPLEMENTATION_PLAN.md](architecture/10_IMPLEMENTATION_PLAN.md) | Phased deliverables and definition of done |
| [architecture/11_DEPENDENCY_MAP.md](architecture/11_DEPENDENCY_MAP.md) | Canonical dependency topology, version policy, import rules |
| [architecture/12_REVISION_PLANNER.md](architecture/12_REVISION_PLANNER.md) | Revision planner: contracts, semantics, determinism, performance |
| [architecture/diagrams/system_architecture.mmd](architecture/diagrams/system_architecture.mmd) | Editable system diagram |
| [architecture/diagrams/rolling_horizon_sequence.mmd](architecture/diagrams/rolling_horizon_sequence.mmd) | Editable replanning sequence |
| [architecture/diagrams/inverse_workload.mmd](architecture/diagrams/inverse_workload.mmd) | Editable inverse-workload diagram |

## Decisions

| Document | Purpose |
|---|---|
| [decisions/README.md](decisions/README.md) | ADR register and status index |
| [decisions/0001-independent-installable-library.md](decisions/0001-independent-installable-library.md) | Independent installable library |
| [decisions/0002-replaceable-schedule-optimizer.md](decisions/0002-replaceable-schedule-optimizer.md) | Replaceable `ScheduleOptimizer` |
| [decisions/0003-authoritative-fsrs-adapter.md](decisions/0003-authoritative-fsrs-adapter.md) | Authoritative FSRS-6 adapter |
| [decisions/0004-objective-expected-recalled-cards.md](decisions/0004-objective-expected-recalled-cards.md) | Expected recalled cards objective |
| [decisions/0005-read-only-simulation.md](decisions/0005-read-only-simulation.md) | Read-only simulation |
| [decisions/0006-all-attempt-budget.md](decisions/0006-all-attempt-budget.md) | All-attempt budget |
| [decisions/0007-scenario-variables.md](decisions/0007-scenario-variables.md) | Scenario variables |
| [decisions/0008-rolling-replanning.md](decisions/0008-rolling-replanning.md) | Rolling replanning |
| [decisions/0009-baseline-comparisons.md](decisions/0009-baseline-comparisons.md) | Baseline comparisons |
| [decisions/0010-no-migration-v0.md](decisions/0010-no-migration-v0.md) | No migration for v0 |
| [decisions/0011-baseline-definitions.md](decisions/0011-baseline-definitions.md) | Baseline definitions |
| [decisions/0012-scheduling-fuzz.md](decisions/0012-scheduling-fuzz.md) | Scheduling fuzz |
| [decisions/0013-live-submission-mode.md](decisions/0013-live-submission-mode.md) | Live submission mode |
| [decisions/0014-replan-cadence.md](decisions/0014-replan-cadence.md) | Replan cadence |
| [decisions/0015-time-budget-admission.md](decisions/0015-time-budget-admission.md) | Time-budget admission |
| [decisions/0016-new-card-model.md](decisions/0016-new-card-model.md) | New-card model |
| [decisions/0017-weighted-objective.md](decisions/0017-weighted-objective.md) | Weighted objective |
| [decisions/0018-compute-budget.md](decisions/0018-compute-budget.md) | Compute budget |
| [decisions/0019-model-pooling-calibration.md](decisions/0019-model-pooling-calibration.md) | Model pooling and calibration |
| [decisions/0020-validation-strategy.md](decisions/0020-validation-strategy.md) | Validation strategy |
| [decisions/0021-package-placement.md](decisions/0021-package-placement.md) | Package placement and distribution |
| [decisions/0022-exam-time-resolution.md](decisions/0022-exam-time-resolution.md) | Exam time resolution |
| [decisions/0023-local-sibling-integration.md](decisions/0023-local-sibling-integration.md) | Local sibling integration; `exam_revision` superseded |
| [decisions/0024-reuse-fsrs-primitives.md](decisions/0024-reuse-fsrs-primitives.md) | Reuse `fsrs_core` behavior and planning primitives |
| [decisions/0025-snapshot-read-model.md](decisions/0025-snapshot-read-model.md) | Snapshot extraction read model |
| [decisions/0026-terminal-recall-rule.md](decisions/0026-terminal-recall-rule.md) | Terminal recall for NEW, LEARNING, and REVIEW states |
| [decisions/0027-sibling-pins-0-4-0.md](decisions/0027-sibling-pins-0-4-0.md) | Sibling pins updated to `fsrs-full` 0.4.0 |
| [decisions/0028-dependency-topology.md](decisions/0028-dependency-topology.md) | Dependency topology and the shared `fsrs-full` diamond |
| [decisions/0029-four-policy-evaluation.md](decisions/0029-four-policy-evaluation.md) | Four-policy evaluation framework (FE DE ERRATAS 001) |
| [decisions/0030-rolling-replan-policy-aware.md](decisions/0030-rolling-replan-policy-aware.md) | Rolling replanning returns a policy-aware comparison |
| [decisions/0031-sibling-pins-0-4-1.md](decisions/0031-sibling-pins-0-4-1.md) | Sibling pin updated to `fsrs-full` 0.4.1 |
| [decisions/0032-app-pin-146c671.md](decisions/0032-app-pin-146c671.md) | App pin corrected to `fsrs_cards` `146c671` |
| [decisions/0033-app-pin-c3781ed.md](decisions/0033-app-pin-c3781ed.md) | App pin corrected to `fsrs_cards` `c3781ed` (F-01) |
| [decisions/0034-app-time-cap-boundary.md](decisions/0034-app-time-cap-boundary.md) | App planner hides review-time caps in v0 |
| [decisions/0035-app-pin-7673faf.md](decisions/0035-app-pin-7673faf.md) | App pin corrected to `fsrs_cards` `7673faf` |
| [decisions/0036-external-anki-corpus.md](decisions/0036-external-anki-corpus.md) | External same-user Anki corpus for behavior calibration |
| [decisions/0037-real-profile-calibration.md](decisions/0037-real-profile-calibration.md) | Real per-user `fsrs_cards` calibration; personalized label |
| [decisions/0038-app-optimizer-pin-c4eb449.md](decisions/0038-app-optimizer-pin-c4eb449.md) | App optimizer checkout ref moved to `c4eb449` |
| [decisions/0039-personalization-opt-in.md](decisions/0039-personalization-opt-in.md) | Fallback default; explicit personalization opt-in and sufficiency guardrail |
| [decisions/0040-app-consumption-pin-c6ada86.md](decisions/0040-app-consumption-pin-c6ada86.md) | App consumes the opt-in; persisted provenance; optimizer ref `c6ada86` |
| [decisions/0042-gate1b-runtime-envelope.md](decisions/0042-gate1b-runtime-envelope.md) | GATE-1B runtime guards after expected-value greedy |
| [decisions/0043-license-choice.md](decisions/0043-license-choice.md) | Open license choice before distribution |
| [decisions/0044-revision-planning-engine.md](decisions/0044-revision-planning-engine.md) | Revision planning engine and composite entry |
| [decisions/0045-synthetic-revision-inputs.md](decisions/0045-synthetic-revision-inputs.md) | Synthetic revision inputs |
| [decisions/0046-revision-simulator-page-handoff.md](decisions/0046-revision-simulator-page-handoff.md) | Revision Simulator supersedes the Exam Planner |
| [decisions/0041-expected-value-greedy.md](decisions/0041-expected-value-greedy.md) | Expected-value greedy valuation; `last_rating`; MC `expected_gain` mode |
| [decisions/_source-12_ADRS_AND_OPEN_DECISIONS.md](decisions/_source-12_ADRS_AND_OPEN_DECISIONS.md) | Provenance copy of the original ADR table (delete after acceptance) |

## Tasks

| Document | Purpose |
|---|---|
| [tasks/slice-roadmap.md](tasks/slice-roadmap.md) | Milestones, slice table, handoff order, baseline |
| [tasks/four-policy-implementation-plan.md](tasks/four-policy-implementation-plan.md) | Detailed sequential plan for POLICY-01..04, GATE-1B, and downstream slices |
| [tasks/ownership.md](tasks/ownership.md) | Active workstreams, owned paths, integrator |
| [tasks/handoff.md](tasks/handoff.md) | First coding-agent task (SLICE-00) |
| [tasks/transition-plan.md](tasks/transition-plan.md) | Phased transition from `exam_revision`, gates, rollback |
| [tasks/fsrs-full-fuzz-draw-request.md](tasks/fsrs-full-fuzz-draw-request.md) | Sibling request: expose a seedable fuzz draw for ADR-0012 |
| [tasks/REVISION-SIMULATOR-HANDOFF.md](tasks/REVISION-SIMULATOR-HANDOFF.md) | App workstream: Revision Simulator page and Exam Planner removal |
| [tasks/slices/README.md](tasks/slices/README.md) | Append-only slice-record template and log |
| [tasks/slices/2026-11-29-REV-01-revision-engine.md](tasks/slices/2026-11-29-REV-01-revision-engine.md) | REV-01..08 revision engine evidence |
| [tasks/slices/2026-11-22-SLICE-00-verification.md](tasks/slices/2026-11-22-SLICE-00-verification.md) | Phase 0 verification evidence and first-slice plan |
| [tasks/slices/2026-11-22-SLICE-00R-reverification.md](tasks/slices/2026-11-22-SLICE-00R-reverification.md) | Re-verification at `fsrs-full` 0.4.0 |
| [tasks/slices/2026-11-22-TRANSITION-P0-gate0.md](tasks/slices/2026-11-22-TRANSITION-P0-gate0.md) | Transition Phase 0 / Gate 0 decisions |
| [tasks/slices/2026-11-22-SLICE-01-readonly-vertical-slice.md](tasks/slices/2026-11-22-SLICE-01-readonly-vertical-slice.md) | SLICE-01 implementation evidence |
| [tasks/slices/2026-11-22-SLICE-02-parity-hardening.md](tasks/slices/2026-11-22-SLICE-02-parity-hardening.md) | SLICE-02 parity evidence |
| [tasks/slices/2026-11-22-SLICE-03-snapshot-contract.md](tasks/slices/2026-11-22-SLICE-03-snapshot-contract.md) | SLICE-03 snapshot and no-write evidence |
| [tasks/slices/2026-11-22-SLICE-04-baseline-result.md](tasks/slices/2026-11-22-SLICE-04-baseline-result.md) | SLICE-04 baseline provenance and terminal rule |
| [tasks/slices/2026-11-22-SLICE-05-budget-accounting.md](tasks/slices/2026-11-22-SLICE-05-budget-accounting.md) | SLICE-05 episode-aware budget accounting |
| [tasks/slices/2026-11-22-GATE-1-25k-benchmark.md](tasks/slices/2026-11-22-GATE-1-25k-benchmark.md) | Gate 1 offline benchmark evidence |
| [tasks/slices/2026-11-22-SLICE-06-event-simulator.md](tasks/slices/2026-11-22-SLICE-06-event-simulator.md) | SLICE-06 stochastic simulator evidence |
| [tasks/slices/2026-11-22-FE-001-four-policy-amendment.md](tasks/slices/2026-11-22-FE-001-four-policy-amendment.md) | FE-001 four-policy amendment and plan |
| [tasks/slices/2026-11-22-POLICY-01-policy-contract.md](tasks/slices/2026-11-22-POLICY-01-policy-contract.md) | POLICY-01 policy contract evidence |
| [tasks/slices/2026-11-22-POLICY-02-regular-fsrs.md](tasks/slices/2026-11-22-POLICY-02-regular-fsrs.md) | POLICY-02 Regular FSRS evidence |
| [tasks/slices/2026-11-22-POLICY-03-fsrs-plus.md](tasks/slices/2026-11-22-POLICY-03-fsrs-plus.md) | POLICY-03 supplemental policy evidence |
| [tasks/slices/2026-11-22-POLICY-04-full-optimized.md](tasks/slices/2026-11-22-POLICY-04-full-optimized.md) | POLICY-04 Policy D and comparison evidence |
| [tasks/slices/2026-11-23-GATE-1B-four-policy-benchmark.md](tasks/slices/2026-11-23-GATE-1B-four-policy-benchmark.md) | GATE-1B four-policy benchmark evidence |
| [tasks/slices/2026-11-23-SLICE-08-monte-carlo.md](tasks/slices/2026-11-23-SLICE-08-monte-carlo.md) | SLICE-08 Monte Carlo Policy D evidence |
| [tasks/slices/2026-11-23-SLICE-07A-synthetic-calibration.md](tasks/slices/2026-11-23-SLICE-07A-synthetic-calibration.md) | SLICE-07A synthetic calibration evidence |
| [tasks/slices/2026-11-23-SLICE-09-orchestration.md](tasks/slices/2026-11-23-SLICE-09-orchestration.md) | SLICE-09 orchestration evidence |
| [tasks/slices/2026-11-23-SLICE-10-rolling-replan.md](tasks/slices/2026-11-23-SLICE-10-rolling-replan.md) | SLICE-10 rolling replanning evidence |
| [tasks/slices/2026-11-23-SLICE-10A-ledger-roundtrip.md](tasks/slices/2026-11-23-SLICE-10A-ledger-roundtrip.md) | SLICE-10A ledger round-trip evidence |
| [tasks/slices/2026-11-23-SLICE-10B-typed-package.md](tasks/slices/2026-11-23-SLICE-10B-typed-package.md) | SLICE-10B typed-package evidence |
| [tasks/slices/2026-11-23-SLICE-10C-release-hygiene.md](tasks/slices/2026-11-23-SLICE-10C-release-hygiene.md) | SLICE-10C release-metadata and docs-index evidence |
| [tasks/slices/2026-11-23-SLICE-10D-replan-instant.md](tasks/slices/2026-11-23-SLICE-10D-replan-instant.md) | SLICE-10D explicit replan-instant evidence |
| [tasks/slices/2026-11-23-ADR-0013-proposal.md](tasks/slices/2026-11-23-ADR-0013-proposal.md) | ADR-0013 live-mode options proposal |
| [tasks/slices/2026-11-23-ADR-0014-proposal.md](tasks/slices/2026-11-23-ADR-0014-proposal.md) | ADR-0014 replan-cadence options proposal |
| [tasks/slices/2026-11-23-ADR-0015-proposal.md](tasks/slices/2026-11-23-ADR-0015-proposal.md) | ADR-0015 time-budget options proposal |
| [tasks/slices/2026-11-23-ADR-0016-proposal.md](tasks/slices/2026-11-23-ADR-0016-proposal.md) | ADR-0016 new-card options proposal |
| [tasks/slices/2026-11-23-ADR-0017-proposal.md](tasks/slices/2026-11-23-ADR-0017-proposal.md) | ADR-0017 weighted-objective options proposal |
| [tasks/slices/2026-11-23-ADR-DECISIONS-01-truth-pass.md](tasks/slices/2026-11-23-ADR-DECISIONS-01-truth-pass.md) | ADR-DECISIONS-01 truth pass and weighted selection |
| [tasks/slices/2026-11-23-ADR-DECISIONS-02-decisions.md](tasks/slices/2026-11-23-ADR-DECISIONS-02-decisions.md) | ADR-0012/0017/0022 decisions and modeling disclosures |
| [tasks/slices/2026-11-23-ADR-DECISIONS-03-decisions.md](tasks/slices/2026-11-23-ADR-DECISIONS-03-decisions.md) | ADR-0015/0016/0019 decisions and facade refusals |
| [tasks/slices/2026-11-23-ADR-DECISIONS-04-decisions.md](tasks/slices/2026-11-23-ADR-DECISIONS-04-decisions.md) | Final ADR batch; the register is closed |
| [tasks/slices/2026-11-23-ADR-0018-implementation.md](tasks/slices/2026-11-23-ADR-0018-implementation.md) | ADR-0018 compute budgets and partial results |
| [tasks/slices/2026-11-23-EVIDENCE-01-f11-memory.md](tasks/slices/2026-11-23-EVIDENCE-01-f11-memory.md) | F-11 parity closure and 25k memory envelope |
| [tasks/slices/2026-11-23-ADR-0018-proposal.md](tasks/slices/2026-11-23-ADR-0018-proposal.md) | ADR-0018 compute-budget options proposal |
| [tasks/slices/2026-11-23-ADR-0019-proposal.md](tasks/slices/2026-11-23-ADR-0019-proposal.md) | ADR-0019 calibration/pooling options proposal |
| [tasks/slices/2026-11-23-ADR-0022-proposal.md](tasks/slices/2026-11-23-ADR-0022-proposal.md) | ADR-0022 exam-time resolution options proposal |
| [tasks/slices/2026-11-23-ADR-0012-proposal.md](tasks/slices/2026-11-23-ADR-0012-proposal.md) | ADR-0012 fuzz options proposal |
| [tasks/slices/2026-11-23-ADR-0020-proposal.md](tasks/slices/2026-11-23-ADR-0020-proposal.md) | ADR-0020 validation-strategy options proposal |
| [tasks/slices/2026-11-23-APP-PIN-01-reverification.md](tasks/slices/2026-11-23-APP-PIN-01-reverification.md) | APP-PIN-01 application re-verification |
| [tasks/slices/2026-11-23-APP-PIN-01A-adapter-reverification.md](tasks/slices/2026-11-23-APP-PIN-01A-adapter-reverification.md) | APP-PIN-01A committed-adapter re-verification |
| [tasks/slices/2026-11-23-APP-PIN-01B-advisory-reverification.md](tasks/slices/2026-11-23-APP-PIN-01B-advisory-reverification.md) | APP-PIN-01B advisory-integration re-verification |
| [tasks/slices/2026-11-23-SLICE-12-json-schemas.md](tasks/slices/2026-11-23-SLICE-12-json-schemas.md) | JSON Schema assets and regenerated contract examples |
| [tasks/slices/2026-11-23-SLICE-12A-baseline-schema.md](tasks/slices/2026-11-23-SLICE-12A-baseline-schema.md) | BaselineForecast schema and example |
| [tasks/slices/2026-11-23-SLICE-13-f10-observations.md](tasks/slices/2026-11-23-SLICE-13-f10-observations.md) | F-10 observation ordering and reset episodes |
| [tasks/slices/2026-11-23-SLICE-12B-ledger-schema.md](tasks/slices/2026-11-23-SLICE-12B-ledger-schema.md) | ProgressLedger schema and example |
| [tasks/slices/2026-11-23-GATE-1B-memory.md](tasks/slices/2026-11-23-GATE-1B-memory.md) | GATE-1B four-policy memory measurement |
| [tasks/slices/2026-11-23-SLICE-12C-orchestration-schemas.md](tasks/slices/2026-11-23-SLICE-12C-orchestration-schemas.md) | Orchestration and calibration output schemas |
| [tasks/slices/2026-11-23-SLICE-12D-observation-simulation-schemas.md](tasks/slices/2026-11-23-SLICE-12D-observation-simulation-schemas.md) | Observation and simulation result schemas |
| [tasks/slices/2026-11-23-SLICE-13A-reset-exclusion.md](tasks/slices/2026-11-23-SLICE-13A-reset-exclusion.md) | Reset-episode exclusion enforced in calibration |
| [tasks/slices/2026-11-23-SLICE-13B-observation-properties.md](tasks/slices/2026-11-23-SLICE-13B-observation-properties.md) | Observation ordering/episode property tests |
| [tasks/slices/2026-11-23-SLICE-14-fuzz-preview.md](tasks/slices/2026-11-23-SLICE-14-fuzz-preview.md) | Fuzz sensitivity preview implementation |
| [tasks/slices/2026-11-23-SIBLING-PIN-01-0-4-1.md](tasks/slices/2026-11-23-SIBLING-PIN-01-0-4-1.md) | Re-pin `fsrs-full` to 0.4.1 |
| [tasks/slices/2026-11-23-SLICE-15-scenario-roundtrip.md](tasks/slices/2026-11-23-SLICE-15-scenario-roundtrip.md) | ExamScenario serialization round-trip |
| [tasks/slices/2026-11-23-SLICE-16-compute-profiles.md](tasks/slices/2026-11-23-SLICE-16-compute-profiles.md) | Batch and interactive compute profiles |
| [tasks/slices/2026-11-23-SLICE-17-packaging.md](tasks/slices/2026-11-23-SLICE-17-packaging.md) | Release packaging and metadata |
| [tasks/slices/2026-11-23-GATE-1B-release-run.md](tasks/slices/2026-11-23-GATE-1B-release-run.md) | Clean GATE-1B timing and five-rollout memory |
| [tasks/slices/2026-11-23-SLICE-18-budget-properties.md](tasks/slices/2026-11-23-SLICE-18-budget-properties.md) | Budget property invariants |
| [tasks/slices/2026-11-23-DOC-AUDIT-01.md](tasks/slices/2026-11-23-DOC-AUDIT-01.md) | Documentation consistency audit |
| [tasks/slices/2026-11-23-ANKI-00-coverage.md](tasks/slices/2026-11-23-ANKI-00-coverage.md) | Aggregate Anki collection coverage |
| [tasks/slices/2026-11-23-ANKI-01-observations.md](tasks/slices/2026-11-23-ANKI-01-observations.md) | Anki revlog importer to external observations |
| [tasks/slices/2026-11-23-ANKI-02-external-calibration.md](tasks/slices/2026-11-23-ANKI-02-external-calibration.md) | External Anki calibration comparison and label |
| [tasks/slices/2026-11-23-ANKI-03-duration-model.md](tasks/slices/2026-11-23-ANKI-03-duration-model.md) | Exploratory per-state/rating duration summaries; model-only, no time admission |
| [tasks/slices/2026-11-23-APP-DATA-01-profile-verification.md](tasks/slices/2026-11-23-APP-DATA-01-profile-verification.md) | Active app profile verification; corrects the 0-byte claim |
| [tasks/slices/2026-11-23-SLICE-07B-real-calibration.md](tasks/slices/2026-11-23-SLICE-07B-real-calibration.md) | Real per-user calibration; personalized label and aggregate metrics |
| [tasks/slices/2026-11-23-REAL-SENSITIVITY-01.md](tasks/slices/2026-11-23-REAL-SENSITIVITY-01.md) | Fallback versus real fitted model sensitivity check |
| [tasks/slices/2026-11-23-APP-OPTIMIZER-PIN-C4EB449.md](tasks/slices/2026-11-23-APP-OPTIMIZER-PIN-C4EB449.md) | App optimizer ref moved to `c4eb449`; 37 app tests pass |
| [tasks/slices/2026-11-23-PERSONALIZATION-OPTIN-01.md](tasks/slices/2026-11-23-PERSONALIZATION-OPTIN-01.md) | Fallback default, explicit opt-in, and sufficiency guardrail; app wiring pending |
| [tasks/slices/2026-11-23-EXPORT-LOADER-01.md](tasks/slices/2026-11-23-EXPORT-LOADER-01.md) | Loader for the app `exam_calibration_observations/1` export |
| [tasks/slices/2026-11-23-LEARNING-CURVE-01.md](tasks/slices/2026-11-23-LEARNING-CURVE-01.md) | Growing-prefix learning curve and plateau check |
| [tasks/slices/2026-11-24-RELEASE-0.2.0.md](tasks/slices/2026-11-24-RELEASE-0.2.0.md) | 0.2.0 packaging, fast/slow gates, and GATE-1B runtime envelope |
| [tasks/slices/2026-11-24-DOCS-TRUTH-PASS-03.md](tasks/slices/2026-11-24-DOCS-TRUTH-PASS-03.md) | Current-pin reconciliation and enforced docs truth-pass cadence |
| [tasks/slices/2026-11-24-APP-CONSUMPTION-01.md](tasks/slices/2026-11-24-APP-CONSUMPTION-01.md) | App opt-in, provenance migration, UI notice, pin `c6ada86` |
| [tasks/slices/2026-11-24-GREEDY-EXPECTED-VALUE-01.md](tasks/slices/2026-11-24-GREEDY-EXPECTED-VALUE-01.md) | Expected-value greedy, optional `last_rating`, MC `expected_gain` |
| [tasks/APP-CONSUMPTION-HANDOFF.md](tasks/APP-CONSUMPTION-HANDOFF.md) | App workstream handoff for real model consumption and opt-in |
| [tasks/slices/2026-11-23-DOC-TRUTH-PASS-02.md](tasks/slices/2026-11-23-DOC-TRUTH-PASS-02.md) | Current-state documentation reconciliation |
| [tasks/slices/2026-11-23-ADR-0034-time-cap-boundary.md](tasks/slices/2026-11-23-ADR-0034-time-cap-boundary.md) | App time-cap boundary decision |
| [tasks/slices/2026-11-23-CI-01-github-actions.md](tasks/slices/2026-11-23-CI-01-github-actions.md) | Fast GitHub Actions CI gate |
| [tasks/slices/2026-11-23-CI-01A-private-sibling-token.md](tasks/slices/2026-11-23-CI-01A-private-sibling-token.md) | CI private-sibling token preflight |
| [tasks/slices/2026-11-23-CI-01B-first-green-run.md](tasks/slices/2026-11-23-CI-01B-first-green-run.md) | First green CI run |
| [tasks/slices/2026-11-23-APP-PIN-01C-pin-correction.md](tasks/slices/2026-11-23-APP-PIN-01C-pin-correction.md) | App pin corrected to `146c671` |
| [tasks/slices/2026-11-23-APP-PIN-01D-f01-pin-correction.md](tasks/slices/2026-11-23-APP-PIN-01D-f01-pin-correction.md) | App pin corrected to `c3781ed`; F-01 resolved |
| [tasks/slices/2026-11-23-APP-PIN-01E-optimizer-completion.md](tasks/slices/2026-11-23-APP-PIN-01E-optimizer-completion.md) | Optimizer completion verified at `7673faf`; pin corrected |

## Contracts

| Document | Purpose |
|---|---|
| [contracts/README.md](contracts/README.md) | Contract-asset rules and status |
| [contracts/examples/snapshot.json](contracts/examples/snapshot.json) | Synthetic `MemorySnapshot` |
| [contracts/examples/baseline_forecast.json](contracts/examples/baseline_forecast.json) | Generated `BaselineForecast` |
| [contracts/examples/progress_ledger.json](contracts/examples/progress_ledger.json) | Illustrative `ProgressLedger` |
| [contracts/examples/scenario_comparison.json](contracts/examples/scenario_comparison.json) | Generated `ScenarioComparison` |
| [contracts/examples/workload_frontier.json](contracts/examples/workload_frontier.json) | Generated `WorkloadFrontier` |
| [contracts/examples/allocation_result.json](contracts/examples/allocation_result.json) | Generated typed-unsupported `AllocationResult` |
| [contracts/examples/calibration_report.json](contracts/examples/calibration_report.json) | Generated synthetic `CalibrationReport` |
| [contracts/examples/duration_model_report.json](contracts/examples/duration_model_report.json) | Generated exploratory `DurationModelReport` |
| [contracts/examples/calibration_observations_export.json](contracts/examples/calibration_observations_export.json) | Synthetic app calibration-observations export |
| [contracts/examples/review_observation.json](contracts/examples/review_observation.json) | Generated `ReviewObservation` |
| [contracts/examples/simulation_result.json](contracts/examples/simulation_result.json) | Generated `SimulationResult` |
| [contracts/examples/policy_comparison.json](contracts/examples/policy_comparison.json) | Generated four-policy comparison |
| [contracts/examples/policy_comparison_fuzz_preview.json](contracts/examples/policy_comparison_fuzz_preview.json) | Generated fuzz sensitivity preview |
| [contracts/examples/scenario.json](contracts/examples/scenario.json) | Generated `ExamScenario` |
| [contracts/examples/result.json](contracts/examples/result.json) | Generated synthetic `ScheduleResult` |
| [contracts/schemas/memory_snapshot.schema.json](contracts/schemas/memory_snapshot.schema.json) | `MemorySnapshot` JSON Schema |
| [contracts/schemas/exam_scenario.schema.json](contracts/schemas/exam_scenario.schema.json) | `ExamScenario` JSON Schema |
| [contracts/schemas/schedule_result.schema.json](contracts/schemas/schedule_result.schema.json) | `ScheduleResult` JSON Schema |
| [contracts/schemas/baseline_forecast.schema.json](contracts/schemas/baseline_forecast.schema.json) | `BaselineForecast` JSON Schema |
| [contracts/schemas/progress_ledger.schema.json](contracts/schemas/progress_ledger.schema.json) | `ProgressLedger` JSON Schema |
| [contracts/schemas/scenario_comparison.schema.json](contracts/schemas/scenario_comparison.schema.json) | `ScenarioComparison` JSON Schema |
| [contracts/schemas/workload_frontier.schema.json](contracts/schemas/workload_frontier.schema.json) | `WorkloadFrontier` JSON Schema |
| [contracts/schemas/allocation_result.schema.json](contracts/schemas/allocation_result.schema.json) | `AllocationResult` JSON Schema |
| [contracts/schemas/calibration_report.schema.json](contracts/schemas/calibration_report.schema.json) | `CalibrationReport` JSON Schema |
| [contracts/schemas/duration_model_report.schema.json](contracts/schemas/duration_model_report.schema.json) | `DurationModelReport` JSON Schema (duration `0.1.0`) |
| [contracts/schemas/calibration_observations_export.schema.json](contracts/schemas/calibration_observations_export.schema.json) | App `exam_calibration_observations/1` artifact schema |
| [contracts/schemas/review_observation.schema.json](contracts/schemas/review_observation.schema.json) | `ReviewObservation` JSON Schema |
| [contracts/schemas/simulation_result.schema.json](contracts/schemas/simulation_result.schema.json) | `SimulationResult` JSON Schema |
| [contracts/schemas/policy_comparison.schema.json](contracts/schemas/policy_comparison.schema.json) | `PolicyComparison` JSON Schema |

## Reference

| Document | Purpose |
|---|---|
| [reference/audit-traceability.md](reference/audit-traceability.md) | Audit-reported source map and caveats |
| [reference/mc-exam-optimizer-audit.html](reference/mc-exam-optimizer-audit.html) | Original supplied audit |
| [reference/architecture-infographic.png](reference/architecture-infographic.png) | Prior visual orientation (non-authoritative) |
| [reference/parallel-delivery-program-report.md](reference/parallel-delivery-program-report.md) | `fsrs_cards` parallel-delivery playbook, with applicability note |
