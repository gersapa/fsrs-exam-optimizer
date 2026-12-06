# CLAUDE.md — fsrs-exam-optimizer

> This repository now contains the packaged **Revision Planner 0.2.1** release. The repo name
> stays `fsrs-exam-optimizer`; the distribution is `revision-planner` and the import package is
> `revision_planner`. The previous 0.3.0 `fsrs_exam_optimizer` implementation is preserved at
> the `archive/pre-reset-0.3.0` tag.

## Mission

Provide exam revision planning and one-card-at-a-time advisory scheduling over FSRS-6. The
FSRS Cards app will use it for two surfaces:

- **Revision Simulator** — forward/backward scenario exploration.
- **Revision Scheduler** — a dated, read-only study plan.

## Source and provenance

- Imported from `Revision_Planner_0.1.0_Standalone/Revision_Planner_0.1.0` (source archive
  `FSRS2000-standalone.zip`). See `PROVENANCE.md`.
- The simulator distribution is deliberately **not** imported; FSRS Cards has its own UI.
- `LICENSE-NOTICE.md`: private project use, no public redistribution license recorded yet.

## Package layout

- `src/revision_planner/` — `orchestrator.py` (RevisionPlanner), `scheduler.py`
  (AdaptiveScheduler), `search.py`, `models.py`, `inputs.py`, `parallel_scoring.py`,
  `rollout_cache.py`, plus the FSRS adapter, protocols, calendar, expectation, objective,
  scope, state, grade model, synthetic, errors, and calibration label.
- `src/revision_planner/_tests/` — the planner regression suite and package-local fixtures.
- `example.py` and `selftest.py` — runnable API and installed-wheel self-test.

## Rules

1. Standalone package; no app/ORM/UI imports.
2. Never reimplement FSRS-6 math. Only `fsrs_adapter.py` and `grade_model.py` use
   `fsrs_core` beyond the package initializer's exact-version check (tests and `example.py`
   import it for fixtures and engine defaults); keep the `fsrs-full==0.4.1` pin and the
   import-time version check.
3. Read-only: the library computes plans/forecasts; only the app persists real reviews.
4. Results carry engine/model/seed/parameter provenance.
5. Claims are conservative; no global-optimality claims.
6. The planner modules (`inputs`, `orchestrator`, `parallel_scoring`, `rollout_cache`,
   `scheduler`, `search`, `example`, `selftest`, `_tests`) are not written for strict mypy;
   the models, FSRS adapter, protocols, and domain helper modules are checked strictly (see
   `pyproject.toml` overrides).
7. Third-party notices are declared in `[project].license-files` and must land in the wheel
   at `.dist-info/licenses/`; keep the root and `src/revision_planner/` copies of
   `LICENSE-NOTICE.md` and `PROVENANCE.md` in sync. CI builds the wheel and runs the
   installed-wheel selftest.
8. `docs/archive/` is read-only history: consult it only when tracing an earlier decision,
   and never `@`-import it into context.

## Type checking and code intelligence

- **mypy is the authoritative type checker and CI gate.** `uv run mypy src` is the only
  type-checking result that can fail the build.
- **Pyright is a development-only code-intelligence tool** — semantic navigation, symbol
  references, hover/type information, and code exploration. It is installed as a user-level
  `uv tool` (`pyright-langserver`) and enabled through the project-scoped `pyright-lsp`
  plugin in `.claude/settings.json`. It adds no project dependency and no CI step.
- `pyrightconfig.json` points Pyright at the uv-managed `.venv`, so imports resolve after
  `uv sync`.
- Pyright diagnostics are advisory, not a gate. Do not modify working code only to silence a
  Pyright-specific diagnostic that mypy accepts. A nonzero Pyright baseline is expected,
  especially in modules mypy already excludes via `tool.mypy.overrides`.
- Prefer LSP operations (definition, references, hover, document/workspace symbols) over
  broad repository searches when they answer the question with less context.

## Integration

- Consumer app: `D:\_Projects\fsrs_cards` (read-only from here). It currently imports neither
  package; when rewired it must import `revision_planner` only from
  `infrastructure/exam_optimizer/`.
- The app's dependency name must change from `fsrs-exam-optimizer` to `revision-planner`, and
  its PyInstaller spec + import-boundary guard must reference `revision_planner`.
- `exam_revision` is out of scope. Never import it.

## Commands

```powershell
uv sync
uv run ruff check .
uv run mypy src
uv run pytest
uv run python -m revision_planner.selftest
uv run python -m revision_planner.example
uv build --clear
```

## Workflow

- Smallest independently testable slice; tests first where practical.
- After edits: ruff, mypy, pytest, selftest, wheel build.
- Docs rotation at each version bump: move closed dated records (audits, handoffs,
  responses) to `docs/archive/`; first fold any still-true fact into the live doc; update
  `docs/archive/README.md` and `docs/README.md`; add the release to `CHANGELOG.md`.
- CI (`.github/workflows/ci.yml`) gates ruff, mypy, pytest, the distribution build, wheel
  license contents/metadata, and the installed-wheel selftest.
- Keep `README.md` truthful about what exists.
- Do not claim unexecuted commands as passing.
