# Revision Planner 0.2.1

Exam revision forecasting and one-card-at-a-time advisory scheduling over FSRS-6.
This repository contains the planner source, a runnable example, and the planner's
regression suite. It runs independently of the simulator, FSRS Cards, and the source
checkouts.

## Documentation

See [docs/README.md](docs/README.md) for the architecture, API reference, and integration
guide; earlier handoffs and audits are kept in [docs/archive](docs/archive/README.md).

## Install and verify in this repository

This repository contains the Revision Planner 0.2.1 release. It uses uv and the sibling
`fsrs-full` checkout at `../Kuremo/fsrs-full` (`fsrs-full==0.4.1`):

```powershell
uv sync
uv run pytest
uv run python -m revision_planner.selftest
uv run python -m revision_planner.example
uv build --clear
```

The distribution name is `revision-planner` and the import name is `revision_planner`. The
package checks at import that `fsrs_core` is exactly 0.4.1. See `PROVENANCE.md` and
`LICENSE-NOTICE.md` for provenance and license status.

CI runs this gate on Ubuntu and additionally builds the distributions, checks the wheel's
license files and metadata version, and runs the installed-wheel selftest.

## Build a plan

The runnable example constructs real request objects for a 12-card collection.
Open `src/revision_planner/example.py` to see every input. Once installed, the
same code is available as `revision_planner.example`.

```python
from revision_planner import compare_strategies, find_daily_workload
from revision_planner.example import build_planner

planner = build_planner()
plan = planner.plan()
forecast = plan.adaptive.forecasts[0]
comparison = compare_strategies(planner, optimized_policy=plan.adaptive.policy)
workload = find_daily_workload(planner, (0, 2, 4, 6))
```

Use `RevisionPlanner(snapshot, scenario, options)` with your own data.

| Input | What the caller supplies |
| --- | --- |
| `MemorySnapshot` | A consistent, timestamped export of eligible cards and their referenced presets. Card, preset, and subject IDs use UUID strings. Preserve each card's latest FSRS state, due time, and tier input (`user_priority`: 1 = Vital, 2 = High-Yield, 3 = Testable; `None` = Tier C). |
| `PresetConfig` | The actual 21 FSRS-6 parameters, scheduling retention, learning steps, and relearning steps. `fsrs_adapter.default_fsrs6_preset` supplies the engine defaults for synthetic examples. |
| `ExamScenario` | Aware exam and start instants, IANA timezone, study-day rollover, daily and horizon budgets, study and blackout dates, and a required new-card policy. Attempt limits include reviews, learning, and relearning. |
| `Options` | Protection mode and recall targets, seed and rollout counts, missed-day allowance, tier weights and new-card eligibility. A target is required only for a populated protected tier, so an empty tier can use `a_floor=None`. Experimental `reassess_*_relearning` flags with `*_relearning_after` thresholds reassess due relearning cards for the Vital, High-Yield, and Testable tiers; all are off by default. Use fractions between zero and one for exam recall floors. `follow_up_depth` (default `0`) controls how many scoring follow-ups branch over all grades; `0` keeps the deterministic Good tail. The scenario and options define the run's settings. |
| `Progress` | Actual attendance, misses, and used workload for replanning mid-revision. Use `Progress.from_committed` with committed observations and undone IDs. Start with a fresh snapshot from the same point in time as the ledger. |

`plan.adaptive` and `plan.day_one` return policy and forecast alternatives.
`passed_validation` reports whether the configured targets passed in the
validation rollouts. Existing and newly started cards have separate
cohorts within each tier. Report expected recalled cards and expected
attempts as forecasts. `compare_strategies` compares four policies using
matched inputs and paired seeds.

## Advise the next review and replan

Open a session with `planner.session(day, policy, now=aware_instant)`.
`session.next()` returns one attempt or `None`. Apply a rating to the
in-memory session with `session.rate(attempt, rating, at=actual_time)`.
The application remains responsible for committing reviews, applying undo,
and refreshing the memory snapshot. Rebuild the planner with the original
scenario and reconciled progress before forecasting again.

## Multicore scoring

Parallelism is opt-in and process-based. `RevisionPlanner` has no `workers` argument;
attach `ParallelScoring` to its scheduler for the duration of a plan or search:

```python
from revision_planner.parallel_scoring import ParallelScoring

planner = RevisionPlanner(snapshot, scenario, options)
with ParallelScoring(planner.scheduler, workers=8):
    plan = planner.plan()
```

- Uses `ProcessPoolExecutor` with the `spawn` context; each worker builds its own memory
  model, so memory scales with worker count.
- Only batches of at least 256 uncached scores are parallelized; `workers=1` and small
  batches stay in-process.
- Input order is preserved and results match the serial path.
- `ScoreCache` is bounded (200,000 entries) and lock-protected. `group_unseen=True` reuses
  scores for equivalent new cards; `time_independent_grades=True` broadens reuse.
- Windows and frozen builds must satisfy spawn rules (import-safe entry point, picklable
  presets and grade model). Verify before enabling more than one worker in a frozen app.

## Run reverse searches

| Goal | Library entry point |
| --- | --- |
| Compare daily caps | `find_daily_workload(planner, caps)` evaluates the requested cap grid. `search.automatic_daily_workload` estimates and validates candidates. `search.scan_daily_workload` checks caps in order and stops at the first pass. |
| Find the latest start | `find_revision_start(planner, dates, daily_cap)` compares start dates. The `method` argument selects manual, automatic, or full-scan behavior. |
| Estimate catch-up workload | `catch_up_workload(planner, prior_daily_cap, caps)` uses the reconciled snapshot and progress. |
| Compare new-card intake | `max_new_intake(planner, new_caps)` ranks passing candidates by expected starts. Enable new cards in the scenario and applicable tiers. |
| Compare start dates and workload | `start_workload_frontier(planner, dates, caps)` returns a latest-start result per cap. |

Search results report candidate values and feasibility. A configured Tier C
recall target is a benchmark for forward plans and an acceptance threshold for
reverse searches; it does not change how reviews are scheduled. Set
`Options.protect_c=True` to protect Tier C in both directions. Pass
`date_overrides` to pin specific dates while searching a daily cap.
`max_new_intake` uses the planner's `maximize_new_starts` option, so set it when
the search should prioritize new starts. If you supply `max_points`, inspect
the result status before interpreting the best tested point. Candidate callbacks report which values are being evaluated.
The optional `memoize(scenario, options, progress, point, compute)` hook lets
an application reuse candidate results. Scope any shared cache to the same
snapshot, engine version, grade model, and seed inputs. The library has no
requirement for an application-managed cache.

## Source and provenance

`pyproject.toml` builds the Python distribution. The source package includes
the regression suite and its own fixture. Run `uv build --wheel` to build a
wheel from source. The wheel carries `LICENSE-NOTICE.md` and the upstream
notices in `.dist-info/licenses/`, declared through `project.license-files`
in `pyproject.toml`. See `PROVENANCE.md` for source hashes and the scope of
this release. See `LICENSE-NOTICE.md` for current licensing status.
