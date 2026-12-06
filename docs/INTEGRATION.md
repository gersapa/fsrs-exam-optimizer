# Integration guide

## Boundary

FSRS Cards should import `revision_planner` only from
`apps/api/src/fsrs_cards_api/infrastructure/exam_optimizer/`. Nothing else in the app may
import it. The library is read-only: it computes plans and forecasts; only the app commits
reviews, applies undo, and persists state.

## Import identity

- Distribution: `revision-planner` (version 0.2.1).
- Import package: `revision_planner`.
- Engine: `fsrs-full==0.4.1`; `revision_planner/__init__.py` raises `ImportError` if
  `fsrs_core.__version__` is not exactly `0.4.1`.
- Local development resolves `fsrs-full` from `../Kuremo/fsrs-full` via
  `[tool.uv.sources]`.

When the app rewires, it must change its dependency name from `fsrs-exam-optimizer` to
`revision-planner`, and its PyInstaller spec plus import-boundary guard from
`fsrs_exam_optimizer` to `revision_planner`.

## Snapshot contract

The caller must supply a consistent snapshot:

- Card, preset, and subject IDs are UUID strings.
- Every card references a preset present in `MemorySnapshot.presets`.
- Each card carries its latest FSRS state, due time, and selection metadata
  (`deck_id`, `tags`).
- `user_priority` is the tier input, not opaque scope metadata: **1 = Vital**,
  **2 = High-Yield**, **3 = Testable**; `None` means Tier C. The planner derives
  tier sizes, protected floors, new-card eligibility, and per-tier reassessment
  from it, so values outside 1–3 are rejected.
- The snapshot timestamp is at or before the earliest planning instant it will be used for.
- A replan uses a fresh snapshot observed at the same point as the committed ledger.

## Run and replan

```python
planner = RevisionPlanner(snapshot, scenario, options, progress=progress)
plan = planner.plan()
session = planner.session(day, policy, now=aware_instant)
while (attempt := session.next()) is not None:
    session.rate(attempt, rating, at=actual_time)
    # The app commits the review; on replan, rebuild from a fresh snapshot + Progress.
```

Pass real attendance and workload through `Progress` (or `Progress.from_committed`) rather
than mutating the snapshot.

## Result provenance

Persist or display, with every result:

- `snapshot_fingerprint`, `memory_version`, `grade_model_id`, `grade_model_version` from
  `Plan`.
- The `Options.seed` and rollout counts.
- The scenario instant, timezone, and caps.
- The engine version (`fsrs_core` 0.4.1).

Do not present a forecast as a guarantee or as a globally optimal plan.

## Process and resource notes

- **Multicore scoring** is opt-in: wrap the job's planning/search calls in
  `ParallelScoring(planner.scheduler, workers=N)`. The app can expose N as a job setting.
  The pool uses the `spawn` context and each worker builds its own memory model; only
  batches of at least 256 uncached scores parallelize, so small runs gain nothing.
- The app's job process should own the pool lifetime (`with` block or explicit shutdown).
  A frozen desktop build historically had trouble with multiprocessing spawn on Windows;
  prefer one worker there unless the build is verified. Presets and the grade model must be
  picklable to reach workers.
- `RolloutCache` is per-search; do not share it across snapshots, seeds, or engine versions.
- Search surfaces accept `max_points`, `on_candidate`, and a `memoize` hook for app-side
  progress and caching; scope caches to identical provenance inputs.

## Current app status

FSRS Cards currently imports neither `revision_planner` nor the archived package. The Exam
activity has placeholder Simulator/Scheduler panes, and the app pins the blank library commit
`d01c614`. Rewiring is a later slice, after the Scheduler contract is agreed.

## Excluded from this package

The simulator distribution (browser UI, local server, settings, simulation cache) is not
imported. FSRS Cards owns its own UI; the library is the engine.
