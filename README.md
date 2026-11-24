# FSRS Exam Optimization Library

**Status:** Offline release candidate `0.2.0`. POLICY-01–04, the four-policy comparisons,
bounded Monte Carlo Policy D, orchestration, rolling replanning, JSON Schemas, the fuzz
preview, compute profiles, the work-unit budget, real per-user calibration with an explicit
opt-in, the external-corpus path, and the calibration export loader are implemented. All
optimizer ADRs are accepted. **658 non-performance tests and 6 performance tests pass.**
New-card allocation and review-time budgets remain typed unsupported by decision. The app has
the advisory integration, explicit optimizer session, opt-in personalized model, and persisted
grade-model provenance; live plan-aware queue mode (SLICE-11) is app-owned and not started in
this repository. CI runs the fast gate; performance and GATE-1B remain manual release checks.
No license file yet.

The package contains neutral contracts with canonical snapshot JSON, the `fsrs-core` adapter
with hardened parity, a zero-write integration path, the no-review evaluator, an
expected-value greedy engine, a policy-driven stochastic event simulator, a generic fallback
grade model, and the calibration/duration/learning-curve inputs described below.

A standalone planning library that uses existing FSRS-6 memory state and review observations to recommend reviews under exam-preparation constraints. It compares four review policies under identical conditions — `NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, and `FULLY_OPTIMIZED` — and supports maximum expected exam recall, minimum worthwhile workload, scenario comparison, new-card allocation, and rolling replanning. The primary decision metric is the incremental recall from replacing ordinary FSRS selection (`E_D − E_B`), not the benefit of studying versus doing nothing.

## CI

`.github/workflows/ci.yml` runs on pull requests, pushes to `main`/`master`, and manual
dispatch. It checks out the pinned `fsrs-full` sibling, installs with `uv sync --frozen`, then
runs `ruff`, `mypy`, and the non-performance test layers.

Repository configuration:

- `vars.FSRS_FULL_REPOSITORY` — defaults to `gersapa/fsrs-full`.
- `vars.FSRS_FULL_REF` — defaults to `5e3910e8d16143b6b9ff1358a2f7f4c55102a27b` (0.4.1).
- `secrets.SIBLING_REPOS_TOKEN` — required if the sibling repository is private; a read-only
  token is enough.

Performance (`pytest tests/performance -m slow`) and GATE-1B (`-m gate1b`) are explicit release
checks, not part of the standard pull-request gate.

## Integration targets

- **Application and data source:** `D:\_Projects\fsrs_cards` — `master` @ `2b22b0a` (source
  pin `7673faf`, ADR-0035; optimizer ref `8ac6ed0`, ADR-0040), with the completed advisory
  optimizer integration, advisory mode, explicit optimizer session, reset-safe review
  sequences (F-01), opt-in personalized model, and persisted grade-model provenance
  (`exam_revision` retired, schema 51). The app depends on this library and
  `fsrs-full>=0.4.1,<0.5`.
- **Authoritative FSRS-6 engine:** `D:\_Projects\Kuremo\fsrs-full` (`master` @ `5e3910e`, 0.4.1).
- `exam_revision` is superseded by this library and is not a dependency.

Both siblings are read-only. The library never writes to their data or reimplements FSRS.

## Start here

1. [`CLAUDE.md`](CLAUDE.md) — agent/developer entry point and non-negotiable rules.
2. [`docs/README.md`](docs/README.md) — complete documentation index.
3. [`docs/product/PROJECT_BRIEF.md`](docs/product/PROJECT_BRIEF.md) — mission and requirements.
4. [`docs/architecture/01_ARCHITECTURE.md`](docs/architecture/01_ARCHITECTURE.md) — boundaries and flows.
5. [`docs/architecture/10_IMPLEMENTATION_PLAN.md`](docs/architecture/10_IMPLEMENTATION_PLAN.md) — phases 0–8.
6. [`docs/tasks/slice-roadmap.md`](docs/tasks/slice-roadmap.md) — current work.

## Repository layout

```text
CLAUDE.md                    agent operating contract
.github/workflows/ci.yml     fast CI gate
pyproject.toml, uv.lock      package manifest and locked environment
src/fsrs_exam_optimizer/     contracts, ports, domain, adapters, evaluation, optimizers
tests/                       unit, contract, parity, architecture, integration, property, performance
docs/SDLC-GOVERNANCE.md      process authority
docs/PROJECT-INITIALIZATION-REPORT.md  dated baseline audit
docs/product/                product brief and requirements
docs/architecture/           numbered technical design + diagrams
docs/decisions/              ADR register and individual decisions
docs/tasks/                  roadmap, ownership, handoff, slice records
docs/contracts/              contract assets and illustrative payloads
docs/reference/              historical audit and process playbook
```

## Quick start

```powershell
uv sync
uv run ruff check .
uv run mypy src
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
uv run pytest tests/performance -m slow
```

Python 3.11 is pinned in `.python-version`; `fsrs-full` is resolved from the local sibling
checkout (`../Kuremo/fsrs-full`, `>=0.4.1,<0.5`).

## Build

```powershell
uv build
```

Produces `dist/fsrs_exam_optimizer-0.2.0.tar.gz` and
`dist/fsrs_exam_optimizer-0.2.0-py3-none-any.whl`. The wheel ships every module and `py.typed`,
includes no tests, and declares `fsrs-full>=0.4.1,<0.5` plus `tzdata`. See
[`CHANGELOG.md`](CHANGELOG.md) for the release record.

## Example

25,000 cards, 12 days until an exam, only 10 allowed days, 500 review attempts/day (including relearning), with an optional 5-hour daily time constraint. The core result is a daily plan and modeled improvement in the expected number of cards recalled at the exam.

No production data or personal logs are included. JSON examples are illustrative, not empirical forecasts.
