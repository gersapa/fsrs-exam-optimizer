---
title: "ADR-0033 — App pin corrected to fsrs_cards c3781ed (F-01 resolved app-side)"
status: "Accepted"
date: "2026-11-23"
---

# ADR-0033 — App pin corrected to `fsrs_cards` `c3781ed`

- **Status:** Accepted (2026-11-23)
- **Supersedes in part:** ADR-0032 (app pin value). ADR-0027/ADR-0031 remain historical.

## Context

ADR-0032 corrected the app pin to `146c671` and recorded that a concurrent app workstream
began modifying F-01/reset-related source in the sibling working tree after the verification
run. That work has since landed and been merged:

- `f1d308e` — *Make review sequences reset-safe*: allocate the review-log `sequence` past the
  stored per-card maximum, keep legacy numbering for truncated histories, re-read the persisted
  log after submit, make undo reset-aware, and replay only the current reset episode when
  rescheduling;
- merge `c3781ed` (`c3781ed413fba50000ee8920814a8d24a1635cb4`, 2026-11-23) — app `master`,
  clean except one untracked workspace file;
- app ADR **0180** records the decision; no schema, API, OpenAPI, or frontend change.

The app reports 1265 passed / 7 skipped for `pnpm ci:backend`, with ruff and mypy clean
(**APP-REPORTED**). This resolves the optimizer's F-01 finding app-side: a reset card can be
reviewed again without violating `UNIQUE(user_id, card_id, sequence)`.

## Decision

Adopt `fsrs_cards` **`master` @ `c3781ed`** as the current verified app pin. `146c671` becomes
historical.

- Mark **F-01 resolved app-side** at `c3781ed` (app ADR 0180).
- Keep the library-side ordering and reset-episode guardrails (F-10, SLICE-13) in force for
  historical observation adapters.
- Real calibration (SLICE-07B) is no longer blocked by F-01; it remains blocked on a populated,
  reset-safe read-only database.
- No library source, contract, or behavior changes.

## Evidence

- App: `master` @ `c3781ed413fba50000ee8920814a8d24a1635cb4`; `f1d308e` is the fix; app ADR 0180
  and `docs/tasks/slices/2026-11-23-reset-safe-review-sequences.md` (sibling repository).
- Optimizer-side targeted tests executed at `c3781ed`:

  ```powershell
  apps/api/.venv/Scripts/python.exe -m pytest `
    apps/api/tests/integration/exam_optimizer/test_snapshot.py `
    apps/api/tests/integration/exam_planning/test_exam_planning_api.py `
    apps/api/tests/unit/exam_planning/test_advisory.py `
    apps/api/tests/integration/sessions/test_optimizer_sessions.py `
    apps/api/tests/integration/sessions/test_reset_reviews.py `
    apps/api/tests/architecture/test_import_boundaries.py -v
  ```

  Result: **24 passed in 17.49 s**, exit 0. The three new reset-regression tests are included.
- Slice record: [`../tasks/slices/2026-11-23-APP-PIN-01D-f01-pin-correction.md`](../tasks/slices/2026-11-23-APP-PIN-01D-f01-pin-correction.md).

## Consequences

- Current-state documents cite `c3781ed`; F-01 is marked resolved app-side.
- Historical records (`37ba588`, `7ac9307`, `146c671`) keep their original evidence.
- Re-pinning remains a deliberate owner-approved act; this ADR covers only the
  `146c671` → `c3781ed` correction.
- SLICE-11 live/plan-aware queue mode still requires an app workstream and the accepted
  ADR-0013/0014 decisions.
