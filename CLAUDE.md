# CLAUDE.md — fsrs-exam-optimizer (blank rebuild)

> The package was reset to a blank scaffold on 2026-11-30. The 0.3.0 state is preserved at the
> `archive/pre-reset-0.3.0` tag and `archive/v0.3.0` branch; read those for prior design work.

## Mission

Build a standalone library that turns FSRS memory state and exam constraints into revision
decisions. It backs two app surfaces:

- **Revision Simulator** — explore forward/backward revision scenarios.
- **Revision Scheduler** — turn a scenario into a dated, read-only study plan.

The Scheduler contract is still being designed with the user. Do not assume the old
`run_revision_simulation` / `plan_revision` API.

## Rules that still apply

1. Standalone package; no app/ORM/UI imports.
2. Never reimplement FSRS; wrap `fsrs-full` through an adapter.
3. Read-only simulation; only real user reviews are persisted (by the app).
4. Results must carry engine/model/seed/parameter provenance.
5. Claims are conservative; no global-optimality claims.
6. User decisions supersede incidental examples. Label open questions `[OPEN DECISION]`.

## Integration

- FSRS engine: `D:\_Projects\Kuremo\fsrs-full`, pinned via `fsrs-full>=0.4.1,<0.5` and the
  `[tool.uv.sources]` sibling path.
- Consumer app: `D:\_Projects\fsrs_cards` (read-only from here). The app currently no longer
  imports this package; it will be rewired when the new API is defined.
- `exam_revision` is out of scope. Never import it.

## Commands

```powershell
uv sync
uv run ruff check .
uv run mypy src
uv run pytest
uv build
```

## Workflow

- Smallest independently testable slice; tests first where practical.
- After edits: run ruff, mypy, pytest; build a wheel.
- Keep `README.md` truthful about what exists.
- Do not claim unexecuted commands as passing.
