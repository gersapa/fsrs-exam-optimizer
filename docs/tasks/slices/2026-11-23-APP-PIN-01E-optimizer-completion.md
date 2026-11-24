---
title: "APP-PIN-01E — exam-optimizer completion re-verification"
summary: "Verify the integrated optimizer at app HEAD 7673faf; re-pin awaits owner approval."
status: "Complete (pin correction pending owner approval)"
date: "2026-11-23"
---

# APP-PIN-01E — exam-optimizer completion re-verification

- **Date:** 2026-11-23
- **Objective:** Re-verify the app's completed exam-optimizer integration at the new app HEAD
  before any documented pin change.
- **Scope:** read-only app inspection, targeted app tests, lockfile check, optimizer commit
  ancestry, and documentation/evidence.
- **Out of scope:** editing the app; changing the documented app pin (owner-gated); opening the
  app database.

## Verified app state

- App HEAD: `7673faf6872118e669eae194e7ede689e947b7b3` (`Merge branch
  'chore/optimizer-pin-7373c40'`).
- Integration commits: program `fb6ee56`, merge `5a7afe4`, pin `a42552b`, final merge `7673faf`.
- `FSRS_EXAM_OPTIMIZER_REF` is reported as `7373c404de43b84b60484a94e685bc254c3586be`.
- Working tree clean except the untracked `fsrs cards workspace.code-workspace`.
- `apps/api/uv.lock` is re-locked against the editable optimizer; `uv lock --check` passes.

## Optimizer pin ancestry

`7373c40` is an ancestor of this library's HEAD and includes:

- SLICE-16 compute profiles (`fe3edb6`);
- SLICE-18 budget properties (`fbf23e8`);
- GATE-1B-RELEASE-RUN evidence (`41a4164`).

Only later docs/CI commits (`6a7dcad` onward) are outside the app-pinned optimizer commit.
The pin is therefore code-current for the release-candidate features.

## Targeted tests executed

```powershell
apps/api/.venv/Scripts/python.exe -m pytest `
  apps/api/tests/integration/exam_optimizer/test_snapshot.py `
  apps/api/tests/integration/exam_planning/test_exam_planning_api.py `
  apps/api/tests/unit/exam_planning/test_advisory.py `
  apps/api/tests/integration/sessions/test_optimizer_sessions.py `
  apps/api/tests/integration/sessions/test_reset_reviews.py `
  apps/api/tests/architecture/test_import_boundaries.py -p no:cacheprovider -q
```

Actual result: **25 passed**, exit 0. The app tree remained clean after the run.

Peer-reported, not re-run here: `ci:backend` 1296 passed / 7 skipped, frontend pass, four
Playwright specs, and the docs/ownership/help gates.

## Findings

| Finding | Status |
|---|---|
| Exam-optimizer completion integrated | **Verified** at `7673faf` |
| Optimizer pin `7373c40` includes release-candidate code | **Verified** by ancestry |
| Lockfile current | **Verified** by `uv lock --check` |
| APP-PIN-03 (`ignore_missing_imports`) | **No match** in `apps/api/pyproject.toml`; no longer observed |
| Review-time caps | Hidden per app ADR-0182 / ADR-0034; compute deadline remains separate |
| Live/plan-aware queue mode | Not asserted by this verification; treat as app-owned unless the app records it |

## Pin decision

The owner approved the re-pin. The documented app pin is corrected from `c3781ed` to
**`master` @ `7673faf`** under **ADR-0035**; ADR-0033 and earlier records keep their historical
pins.

## Declaration

No library source, app source, or user data was modified. The app database was not opened.

## Status

**Complete** — verification passed and the app pin is corrected to `7673faf` under ADR-0035.
