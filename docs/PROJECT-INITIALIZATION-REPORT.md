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
| Application / data source | `D:\_Projects\fsrs_cards` | `37ba588` | `master` |
| FSRS-6 engine | `D:\_Projects\Kuremo\fsrs-full` | `70d897e` (0.4.0) | `master` |

`D:\_Projects\Kuremo\exam_revision` (`66997e7`) exists but is **out of scope and
superseded** by this library (ADR-0023).

**Pin update (2026-11-23):** `fsrs-full` is re-pinned from `70d897e` (0.4.0) to `5e3910e`
(0.4.1) under ADR-0031; the 0.4.0 verification statements in this dated report remain
historical.

**App pin update (2026-11-23):** `fsrs_cards` was pinned at `master` @ `c3781ed` under ADR-0033
and later corrected to **`master` @ `7673faf`** under ADR-0035 after the completed optimizer
integration was verified (APP-PIN-01E). This supersedes the `37ba588` row above, the interim
`7ac9307` checkout, ADR-0032's `146c671`, and ADR-0033's `c3781ed`. The `37ba588` verification
statements in this dated report remain historical.

**F-01 update (2026-11-23):** the app fixed the reset/sequence collision at `c3781ed` (app ADR
0180); risk R-011 below is resolved app-side. The library's reset-episode guardrails remain in
force for historical observations.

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

Updated 2026-11-22 after SLICE-00 read-only verification. See
[`tasks/slices/2026-11-22-SLICE-00-verification.md`](tasks/slices/2026-11-22-SLICE-00-verification.md).

| Capability | Verified location | Status |
|---|---|---|
| FSRS-6 pure `review`/`preview`/`retrievability` | `fsrs-full/.../ports/scheduler_engine.py:15`; `adapters/fsrs/engine.py:70` | **VERIFIED (0.4.0)** |
| Card state fields (S, D, state, step, due) | `fsrs_cards/.../fsrs_adapter/models.py:73` | **VERIFIED** |
| Review-log fields and per-attempt rows | `.../fsrs_adapter/models.py:139` | **VERIFIED** |
| Study-day / timezone / DST calendar | `fsrs-full/.../kernel/study_calendar.py:21` | **VERIFIED** |
| RSD at a target study day | `fsrs_cards/.../modules/content/rsd.py:253` | **VERIFIED** |
| Authoritative review submission | `.../modules/reviews/service.py:172`; `api.py:99` | **VERIFIED** |
| Deck/tags/suspension/burial read model | `.../infrastructure/content/models.py:273,774,826` | **VERIFIED** |
| Behavior fallback (`SimulationProfile`, `R` sampler) | `fsrs-full/.../domain/simulation.py`; `forecast_service.py:1251` | **VERIFIED (global fallback)** |
| Profile extraction | `.../adapters/fsrs/simulation.py:259` | **AVAILABLE, NOT WIRED** |
| Conditional grade model | — | **MISSING** |
| All-attempt global capacity model | — | **MISSING** |
| Event simulator / MC policy search | — | **MISSING** |
| Library contracts and facade | Docs only | **PARTIAL** |
| Populated real-profile evidence | Active `apps/api/data/library.sqlite`; 193 reset-safe reviews, 43 cards | **VERIFIED 2026-11-23 (APP-DATA-01)**; the root `data/library.sqlite` cited here was the empty default |
| Performance at 25k cards | — | **UNVERIFIED** |

The audit traceability note is retained at
[`reference/audit-traceability.md`](reference/audit-traceability.md); its paths were confirmed
at the commits above during SLICE-00.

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
| R-001 | Sibling checkouts drift from the audit; cited APIs no longer exist | 5 | 3 | 15 | Re-inspect both checkouts at Phase 0 before any adapter work | SLICE-00 verified every citation; minor line offsets only | Owner | **Closed** | 2026-11-22 |
| R-002 | Empty audit database means no evidence of sufficient grade data | 5 | 4 | 20 | Read-only profile coverage report before statistical claims | G0 gate | Owner | Open | Phase 3 |
| R-003 | FSRS parity cannot be reproduced across all states/ratings | 5 | 2 | 10 | Parity test against `fsrs_core` at a pinned commit | G1 gate | Owner | Open | Phase 1 |
| R-004 | Monte Carlo cost at 25k cards exceeds interactive budget | 4 | 3 | 12 | Benchmark early; candidate shortlist; declared compute budget | ADR-0018 evidence | Owner | Open | Phase 5 |
| R-005 | Off-policy extrapolation invalidates simulated gains | 4 | 4 | 16 | Held-out evaluation; calibration; prospective validation | G3/G5, ADR-0020 | Owner | Open | Phase 8 |
| R-006 | Library accidentally writes or mutates source data | 5 | 1 | 5 | Immutable DTOs; no DB dependency; no-write tests | G1/G2 | Owner | Open | Phase 1 |
| R-007 | Sibling pin and lockfile drift breaks reproducibility | 3 | 3 | 9 | Pin commits; lockfile check in CI | CI green | Owner | Open | Per release |
| R-008 | Contract examples diverge from the normative result schema | 3 | 4 | 12 | Reconcile examples before freezing v1 | Contract test | Owner | Open | Phase 6 |
| R-009 | New-card allocation invents gains without a first-learning model | 4 | 2 | 8 | Return `unsupported`/`insufficient_data` | Contract test | Owner | Open | Phase 6 |
| R-010 | Documentation links/indexes drift after reorganization | 2 | 4 | 8 | `docs/README.md` index; future `docs:check` test | Link check | Owner | Open | Each slice |
| R-011 | Reset sets `reps=0` but keeps logs; the next review reuses `sequence=0` against `UNIQUE(user_id, card_id, sequence)` and may fail. The app now orders logs by `sequence`, so reset also breaks the "latest review" assumption. | 4 | 3 | 12 | Treat reset as an episode break; app owner must add a regression test and choose a sequence policy | **Resolved app-side at `c3781ed` (app ADR 0180):** review/reset/review, undo, and reschedule regression tests; library guardrails remain | Owner/app | **Resolved (app-side)** | Closed 2026-11-23 |
| R-012 | The app `planning` module still imports `exam_revision`; live integration would depend on the superseded planner | 4 | 5 | 20 | Replace/adapt `modules/planning` and keep app-owned plan persistence | Integration test with the new adapter | Owner | Open | Before SLICE-11 |
| R-013 | Terminal R for NEW cards is undefined in the app RSD path (`None`) while the engine returns `0.0` | 3 | 4 | 12 | Define the rule in an ADR and test it | Terminal-reward test | Owner | Open | SLICE-01 |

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

## 8. Phase 0 outcome (2026-11-22)

SLICE-00 and the post-update re-verification SLICE-00R are complete. Every audited path and
interface was verified at the then-current pins (`fsrs_cards@37ba588`, `fsrs-full@70d897e` /
0.4.0; `fsrs-full` re-pinned to `5e3910e` / 0.4.1 on 2026-11-23, ADR-0031);
the audit had only line-number offsets. The DTOs map with four corrections (`browser_cards`
join, boolean fuzz, priority separation, optional `source_kind`). Calendar, elapsed-day, and
all-attempt semantics are confirmed. The library must adopt the app's canonical review-log
order `(review_time, sequence, log_id)` and segment at resets.

Three high/medium findings need attention before live integration: the reset/sequence defect
(F-01), the `exam_revision` import in the app planning module (F-02), and terminal R for NEW
cards (F-03, resolved for the library by ADR-0026). **Correction (2026-11-23, APP-DATA-01):**
the active app database `apps/api/data/library.sqlite` is populated (193 reviews across 43
cards); the "0 bytes" file was the root-level `data/library.sqlite` default. Coverage is now
measurable, and SLICE-07B is unblocked.

**Recommended next step:** owner approval of SLICE-01 — a read-only vertical slice with the
package skeleton, DTOs, ports, FSRS adapter, no-review RSD evaluator, and greedy baseline. No
optimizer or live integration until SLICE-01 evidence is accepted. Full detail:
[`tasks/slices/2026-11-22-SLICE-00-verification.md`](tasks/slices/2026-11-22-SLICE-00-verification.md)
and [`tasks/slices/2026-11-22-SLICE-00R-reverification.md`](tasks/slices/2026-11-22-SLICE-00R-reverification.md).
