# Documentation index

Revision Planner 0.2.1 — exam revision planning and one-card-at-a-time advisory scheduling
over FSRS-6. Distribution `revision-planner`, import package `revision_planner`.

## Read order

1. [`../README.md`](../README.md) — what it is, install, quick start.
2. [`ARCHITECTURE.md`](ARCHITECTURE.md) — inputs, pipeline, planner/scheduler, module map.
3. [`API.md`](API.md) — public exports, signatures, models, errors, protocols.
4. [`INTEGRATION.md`](INTEGRATION.md) — how FSRS Cards should call it; read-only guarantees.

## Archive

- [Documentation Archive](archive/README.md) — historical handoffs, audits, and closed
  records. Read only when tracing an earlier decision.

## Source of truth

The code and `pyproject.toml` are authoritative. This documentation is a summary; the
archived [2026-11-30 audit](archive/2026-11-30-audit.md) lists what was checked at that time.

## Repository map

| Path | Purpose |
|---|---|
| `src/revision_planner/` | The library: planner, scheduler, search, models, FSRS adapter, protocols, helpers. |
| `src/revision_planner/_tests/` | Planner regression suite and package-local fixtures. |
| `src/revision_planner/example.py` | Runnable forward forecast, policy comparison, workload search. |
| `src/revision_planner/selftest.py` | Runs the regression suite from an installed wheel; CI runs it against the built wheel. |
| `PROVENANCE.md` | Source archive, hashes, and packaging relationship. |
| `LICENSE-NOTICE.md` | License status: private project use, no public redistribution license. |
| `licenses/` | Upstream fsrs-full and tzdata notices, shipped in the wheel under `.dist-info/licenses/`. |
| `.github/workflows/ci.yml` | CI gate: lint, mypy, tests, distribution build, wheel license check, installed-wheel selftest. |
