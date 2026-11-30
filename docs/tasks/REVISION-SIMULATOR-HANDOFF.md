---
title: "Revision Simulator page handoff — fsrs_cards workstream"
summary: "What the app must build, and what it must delete, now that the revision engine exists in the library."
status: "Open"
date: "2026-11-29"
---

# Revision Simulator page handoff

- **Library side:** `fsrs-exam-optimizer` 0.3.0 adds `run_revision_simulation`,
  `plan_revision`, `RevisionRequest`, and `RevisionSimulationResult` (ADR-0044).
- **App side:** `fsrs_cards`. This document is a handoff; **no app file was edited**.
- **Decision:** the current Exam Planner is discarded and replaced by a Revision Simulator
  page (ADR-0046).

## 1. What the library now provides

```python
from fsrs_exam_optimizer import RevisionRequest, run_revision_simulation

result = run_revision_simulation(request, workers=settings.scoring_workers)
payload = result.to_dict()                  # -> revision_simulation/0.1.0 JSON
```

`request.to_dict()` accepts the exact shape in
`docs/contracts/schemas/revision_simulation_request.schema.json`; the result matches
`revision_simulation_result.schema.json`. Both examples are next to the schemas.

The result already contains everything the page renders: the chosen protection policy, the
four-strategy forecasts per absence pattern, the starting-recall projection, the no-study
projection, per-card traces with timelines, and (when requested) a backward search.

**The request must carry every value.** The library has no option defaults: mode, seed,
attempt duration, rollout counts, timing search, absence model, pass threshold, new-card
controls, goals, tier memory profiles, deck ids and weights, strategies, projection instant
and card sample size are all required. Map each one from the app's own settings; do not let the page
omit a field and rely on a fallback — there is none. Pass the app's selected grade model
(calibrated or generic) explicitly instead of accepting the library fallback.

## 2. New page

Add `apps/workbench/src/panels/revisionSimulator/`:

| File | Purpose |
|---|---|
| `definition.ts` | `type: "revision-simulator"`, `lazyPanel` import |
| `RevisionSimulatorPanel.tsx` | Scenario form, forward/backward tabs, results, card comparison |
| `revisionSimulatorModel.ts` | Request building, response mapping, formatting |
| `RevisionSimulatorPanel.module.css` | Panel styles |

Reuse `src/charts/charts`, `HelpButton`, and `useServices`; do not add a chart library.

Wiring (all existing files):

- `apps/workbench/src/shell/layout/schema.ts:55` — add the activity id, the panel-config
  schema near `:152`, and the panel union near `:271`.
- `apps/workbench/src/shell/activities.ts:5` and `:19` — activity → panel and title.
- `apps/workbench/src/shell/ActivityBar.tsx:41` — icon and label.
- `apps/workbench/src/shell/Workbench.tsx:181` — component map; command palette near `:1725`.

## 3. Backend

Add `apps/api/src/fsrs_cards_api/modules/revision_simulator/` with a create-and-poll pair:

- `POST /v1/revision-simulations` → `{job_id}` (202), validating the request schema.
- `GET /v1/revision-simulations/{job_id}` → `{status, progress, result}`.

Run the simulation in a **dedicated background worker**, never inline in the request. A 40k-card
fully optimized run takes minutes, and `workers > 1` spawns processes:
`ProcessPoolExecutor` inside an ASGI request worker is a hang and leak hazard.

`workers` is **required** and the library has no default: read it from the app's own settings
(the simulator settings already carry `scoring_workers`, default 8 in the prototype) and pass
it. Create the pool only in the worker process.

Add the generated types to `packages/api-client` from the two JSON Schemas, not by hand.

## 4. Full removal of the Exam Planner

Delete, in this order:

1. `apps/workbench/src/panels/examPlanner/` and the `examPlanner` activity id, title, icon,
   panel-config schema, panel union, component map entry, and command-palette entry.
2. `apps/api/src/fsrs_cards_api/modules/exam_planning/` and
   `apps/api/src/fsrs_cards_api/modules/exam_compare/`; unregister both routers in
   `app_factory.py:109-110`.
3. `apps/api/src/fsrs_cards_api/infrastructure/exam_optimizer/` and
   `infrastructure/exam_planning/` once nothing imports them.
4. The `ExamPlanRecord` table and its repository, with a new Alembic revision.
5. The app tests and the api-client methods for `/v1/exam-plans`.

**Mandatory dependency audit before step 2.** These features currently depend on the planner
and must either keep a supported path or be removed deliberately:

- `modules/sessions/api.py:231` — optimizer replan (`OptimizerReplanSchema`,
  `OptimizerReplanOut`).
- App ADRs 0188/0190/0191 — personalization opt-in, disclosure, and plan provenance.
- `modules/exam_compare` — the four-policy comparison endpoint used by the current panel.

Record the audit outcome in an app ADR before deleting anything, and keep
`infrastructure/exam_optimizer/result.py` (or its successor) if sessions still read
`PolicyComparison` values.

## 5. Acceptance criteria

- The page produces a request that validates against
  `revision_simulation_request.schema.json`.
- A completed job's payload validates against `revision_simulation_result.schema.json`.
- Two identical submissions return identical payloads (the library is deterministic).
- Long runs show progress and never block the API event loop.
- After removal, no route, page, or client method references `/v1/exam-plans`.
