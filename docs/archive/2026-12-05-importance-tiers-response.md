---
title: "Response to the importance-tiers boundary handoff (2026-11-24)"
summary: "Acknowledgement and correction for the app's importance-tiers handoff; no optimizer contract change required."
status: "Archived"
date: "2026-12-05"
---

# Response to the importance-tiers boundary handoff (2026-11-24)

- **Archived:** 2026-12-06 — closed; no optimizer contract change resulted.

Date: 2026-12-05. Library: revision-planner 0.2.1.
Status: **Acknowledged; no optimizer contract change required.** The app archived the
handoff on 2026-12-06.

This responds to the app handoff
`fsrs_cards/docs/archive/2026-11-24-importance-tiers-fsrs-exam-optimizer.md`.

## Confirmed

- No optimizer change is requested or required for the app-side `plan_order` rename.
  `revision_planner` defines and consumes neither `plan_order` nor a plan-action
  `priority`; `plan_order` is app-facing. The app archived the handoff on 2026-12-06. The
  residual "`priority` / `user_priority` contract" phrase in the archived record's "What
  did not change" section is a point-in-time wording artifact, superseded by this
  response; it is left intact because the app treats archived records as read-only.
- Passing tier 1–3 as `user_priority` is the optimizer's intended tier input. The app's
  a/b/c → 1/2/3 mapping is exactly the expected contract.

## Correction: `user_priority` is tiering metadata, not opaque scope metadata

- `user_priority` selects the tier: **1 = Vital (a)**, **2 = High-Yield (b)**,
  **3 = Testable (c)**; `None` means Tier C (`orchestrator.py:327-331`).
- The planner consumes it to compute tier sizes, existing-tier sizes, protection floors,
  new-card tier eligibility, and per-tier reassessment. It is not ordering-only or opaque.
- Values outside 1–3 are rejected. `CardMemoryState` now rejects them at construction
  (`models.py:283-284`), matching the planner's `ValueError` at `orchestrator.py:330`;
  previously the model accepted 1–5 and deferred the failure until planning. The app is
  unaffected because it clamps the resolved importance tier to 1–3 before building the
  snapshot.

## `priority` clarification

- The only `priority` field in the package is `PlannedAction.priority`
  (`models.py:1089`), an unexported legacy model that no current planning path
  constructs. The active public scheduling surface is `Attempt.tier`
  (`scheduler.py:27-31`). No `plan_order` field exists in the library and none is needed.

## App-side documentation

- The archived handoff and its `docs/README.md` summary now use "existing tiering
  metadata" and "existing tiering input". The one remaining "`priority` / `user_priority`
  contract" phrase in its "What did not change" section is intentionally left as archived
  historical text and is superseded by this response.
- The handoff's statement that request/response shapes are unchanged is accurate; its
  reference to an optimizer `priority` contract is stale (see above). No code or schema
  change is needed.

## Verification

- `uv run ruff check .`
- `uv run mypy src`
- `uv run pytest`
- `uv run python -m revision_planner.selftest`
- `uv build --clear`

## Boundary

This response is recorded in the optimizer repository. No files in `fsrs_cards` were
edited.
