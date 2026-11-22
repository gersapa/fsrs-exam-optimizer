---
title: "Project initialization report"
summary: "Dated baseline audit of the FSRS Exam Optimization Library at 2026-11-22."
status: "Baseline"
date: "2026-11-22"
---

# Project initialization report — 2026-11-22

**Status:** Baseline audit. Point-in-time and non-normative; supersede with a later dated
report when the repository changes materially.

## 1. Scope of this audit

This report records the state of `D:\_Projects\fsrs-exam-optimizer` and the two integration
targets it depends on:

| Repository | Path | Verified commit | Branch |
|---|---|---|---|
| Application / data source | `D:\_Projects\fsrs_cards` | `055f41a` | `master` |
| FSRS-6 engine | `D:\_Projects\Kuremo\fsrs-full` | `6c2670a` | `master` |

`D:\_Projects\Kuremo\exam_revision` (`66997e7`) exists but is **out of scope and
superseded** by this library (ADR-0023).

## 2. Repository state

The repository contains **documentation, contract illustrations, diagrams, and reference
material only**. There is no package manifest, source code, test suite, CI configuration, or
built artifact.

| Asset | State |
|---|---|
| Product brief and requirements | Present (`docs/product/PROJECT_BRIEF.md`) |
| Architecture and contracts | Present (`docs/architecture/01`–`10`) |
| ADR register | 10 accepted + 1 accepted boundary + 12 open/proposed (`docs/decisions/`) |
| Validation criteria | Present (`docs/architecture/08_VALIDATION.md`, `docs/testing.md`) |
| Contract examples | 2 draft JSON files (`docs/contracts/examples/`) |
| Diagrams | 3 Mermaid sources (`docs/architecture/diagrams/`) |
| Audit evidence | HTML audit + traceability note (`docs/reference/`) |
| Process governance | Adapted from `fsrs_cards` (`docs/SDLC-GOVERNANCE.md`) |
| Source package | **Absent** |
| Tests | **Absent** |
| CI | **Absent** |
| Git history | Initialized on 2026-11-22 with this baseline commit |

## 3. Readiness matrix

| Capability | Audit-reported source | Verified in current code | Status |
|---|---|---|---|
| FSRS-6 pure `review`/`preview`/`retrievability_at` | `fsrs-full` / `fsrs_core` | Not yet re-inspected line-by-line | **AUDIT REPORTED** |
| Card state fields (S, D, state, step, due) | `fsrs_cards` ORM | Not yet re-inspected | **AUDIT REPORTED** |
| Review-log fields and per-attempt rows | `fsrs_cards` | Not yet re-inspected | **AUDIT REPORTED** |
| Study-day / timezone / DST calendar | `fsrs_cards` | Not yet re-inspected | **AUDIT REPORTED** |
| RSD at a target study day | `fsrs_cards` content module | Not yet re-inspected | **AUDIT REPORTED** |
| Authoritative review submission | `fsrs_cards` review service | Not yet re-inspected | **AUDIT REPORTED** |
| Conditional grade model | — | — | **MISSING** |
| All-attempt global capacity model | — | — | **MISSING** |
| Event simulator / MC policy search | — | — | **MISSING** |
| Library contracts and facade | — | Docs only | **PARTIAL** |
| Populated real-profile evidence | — | Audit database was 0 bytes | **UNVERIFIED** |
| Performance at 25k cards | — | — | **UNVERIFIED** |

The audit traceability note is retained at
[`reference/audit-traceability.md`](reference/audit-traceability.md); its paths and line
numbers are **findings reported by a prior agent**, not re-verified in this session.

## 4. Documentation reorganization (2026-11-22)

The original numbered package was reorganized to the governance document model:

| Before | After |
|---|---|
| `docs/00_PRODUCT_SCOPE.md` | `docs/product/PROJECT_BRIEF.md` (IDs and integration targets added) |
| `docs/01`–`10_*.md` | `docs/architecture/01`–`10_*.md` |
| `docs/11_AUDIT_TRACEABILITY.md` | `docs/reference/audit-traceability.md` |
| `docs/12_ADRS_AND_OPEN_DECISIONS.md` | `docs/decisions/README.md` + `0001`–`0023` |
| `docs/13_AGENT_HANDOFF.md` | `docs/tasks/handoff.md` |
| `docs/14_GLOSSARY.md` | `docs/glossary.md` |
| `SDLC-GOVERNANCE.md` (root) | `docs/SDLC-GOVERNANCE.md` (adapted) |
| `docs/tasks/parallel-delivery-program-report.md` | `docs/reference/parallel-delivery-program-report.md` (adaptation note added) |
| `diagrams/` | `docs/architecture/diagrams/` |
| `examples/` | `docs/contracts/examples/` |
| `reference/` | `docs/reference/` |

New documents: `docs/README.md`, `docs/PROJECT-INITIALIZATION-REPORT.md`, `docs/testing.md`,
`docs/contracts/README.md`, `docs/tasks/slice-roadmap.md`, `docs/tasks/ownership.md`,
`docs/tasks/slices/README.md`.

## 5. Risks

| ID | Risk | Impact | Likelihood | Score | Mitigation | Verification | Owner | Status | Review |
|---|---|---|---|---|---|---|---|---|---|
| R-001 | Sibling checkouts drift from the audit; cited APIs no longer exist | 5 | 3 | 15 | Re-inspect both checkouts at Phase 0 before any adapter work | Documented diff against audit | Owner | Open | Phase 0 exit |
| R-002 | Empty audit database means no evidence of sufficient grade data | 5 | 4 | 20 | Read-only profile coverage report before statistical claims | G0 gate | Owner | Open | Phase 3 |
| R-003 | FSRS parity cannot be reproduced across all states/ratings | 5 | 2 | 10 | Parity test against `fsrs_core` at a pinned commit | G1 gate | Owner | Open | Phase 1 |
| R-004 | Monte Carlo cost at 25k cards exceeds interactive budget | 4 | 3 | 12 | Benchmark early; candidate shortlist; declared compute budget | ADR-0018 evidence | Owner | Open | Phase 5 |
| R-005 | Off-policy extrapolation invalidates simulated gains | 4 | 4 | 16 | Held-out evaluation; calibration; prospective validation | G3/G5, ADR-0020 | Owner | Open | Phase 8 |
| R-006 | Library accidentally writes or mutates source data | 5 | 1 | 5 | Immutable DTOs; no DB dependency; no-write tests | G1/G2 | Owner | Open | Phase 1 |
| R-007 | Sibling pin and lockfile drift breaks reproducibility | 3 | 3 | 9 | Pin commits; lockfile check in CI | CI green | Owner | Open | Per release |
| R-008 | Contract examples diverge from the normative result schema | 3 | 4 | 12 | Reconcile examples before freezing v1 | Contract test | Owner | Open | Phase 6 |
| R-009 | New-card allocation invents gains without a first-learning model | 4 | 2 | 8 | Return `unsupported`/`insufficient_data` | Contract test | Owner | Open | Phase 6 |
| R-010 | Documentation links/indexes drift after reorganization | 2 | 4 | 8 | `docs/README.md` index; future `docs:check` test | Link check | Owner | Open | Each slice |

## 6. Confirmed gaps

| ID | Gap |
|---|---|
| G-001 | No package manifest, source, tests, or CI. |
| G-002 | Real-profile review coverage is unverified. |
| G-003 | Requirement-to-test traceability cannot be completed until implementation exists. |
| G-004 | `examples/result.json` omits fields required by `ScheduleResult` in `02_CONTRACTS.md`. |
| G-005 | The original ADR source file is retained as `_source-12_ADRS_AND_OPEN_DECISIONS.md` and should be deleted once the register is accepted as authoritative. |

## 7. Changes made in this session

- Reorganized documentation into the SDLC structure and added the missing canonical documents.
- Adapted `SDLC-GOVERNANCE.md` to the library: removed application/UI/persistence scope,
  replaced the architecture of record, sibling policy, testing, and CI sections; added the
  local-sibling integration rule and requirement ID scheme.
- Added an applicability note to the `fsrs_cards` parallel-delivery report; marked
  non-transferable sections.
- Added requirement IDs (REQ/NFR) and gap IDs (G) to the product brief.
- Split the ADR table into individual records (`ADR-0001`–`ADR-0023`).
- Initialized version control and committed the documentation baseline.

**No production files, sibling repositories, or user data were modified.** No optimizer code
was implemented.

## 8. Recommended next step

Run the read-only Phase 0 verification against `fsrs_cards@055f41a` and
`fsrs-full@6c2670a`: confirm the audit's paths and interfaces, test the reset-sequence risk,
confirm calendar/exam semantics, and profile a populated library read-only if the owner
provides access. Then propose the first implementation slice (read-only FSRS adapter, snapshot
contract, no-review RSD evaluator, greedy baseline).
