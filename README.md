# fsrs-exam-optimizer

Revision planning library for exam-oriented FSRS study, built on top of
[`fsrs-full`](https://github.com/gersapa/fsrs-full).

> **Status: rebuild in progress.** This package was reset to a blank scaffold on
> 2026-11-30. The previous 0.3.0 implementation is preserved at the
> `archive/pre-reset-0.3.0` tag and the `archive/v0.3.0` branch.

## Intended shape

The library will back two surfaces in the FSRS Cards app:

1. **Revision Simulator** — explore forward/backward revision scenarios.
2. **Revision Scheduler** — turn a scenario into a dated, read-only study plan.

The design contracts for both surfaces are not final yet. Nothing in this
package is stable until the first capability slice lands.

## Development

```powershell
uv sync
uv run ruff check .
uv run mypy src
uv run pytest
```

`fsrs-full` is resolved from the sibling checkout at `../Kuremo/fsrs-full`
(see `[tool.uv.sources]`).
