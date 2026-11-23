# FSRS Exam Optimization Library

**Status:** SLICE-01–06 complete; Gate 1 passed for the old two-baseline comparison. **FE DE
ERRATAS 001 / ADR-0029 is accepted:** the required framework is a four-policy comparison
(`NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, `FULLY_OPTIMIZED`) with primary metric
`Δ_optimizer = E_D − E_B`. That framework is documented and planned but **not yet implemented**;
a four-policy benchmark (`GATE-1B`) is pending.

The existing read-only slice contains neutral contracts with canonical snapshot JSON, the
`fsrs-core` adapter with hardened parity, a zero-write integration path, the no-review
evaluator, a deterministic greedy Policy-D prototype with episode-aware budgets, and a
policy-driven stochastic event simulator with a generic fallback grade model.

A standalone planning library that uses existing FSRS-6 memory state and review observations to recommend reviews under exam-preparation constraints. It compares four review policies under identical conditions — `NO_REVIEWS`, `REGULAR_FSRS`, `FSRS_PLUS_OPTIMIZED`, and `FULLY_OPTIMIZED` — and supports maximum expected exam recall, minimum worthwhile workload, scenario comparison, new-card allocation, and rolling replanning. The primary decision metric is the incremental recall from replacing ordinary FSRS selection (`E_D − E_B`), not the benefit of studying versus doing nothing.

## Integration targets

- **Application and data source:** `D:\_Projects\fsrs_cards` (`master` @ `37ba588`).
- **Authoritative FSRS-6 engine:** `D:\_Projects\Kuremo\fsrs-full` (`master` @ `70d897e`, 0.4.0).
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
pyproject.toml, uv.lock      package manifest and locked environment
src/fsrs_exam_optimizer/     contracts, ports, domain, adapters, evaluation, optimizers
tests/                       unit, contract, parity, architecture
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
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property
uv run pytest tests/performance -m slow
```

Python 3.11 is pinned in `.python-version`; `fsrs-full` is resolved from the local sibling
checkout (`../Kuremo/fsrs-full`, `>=0.4.0,<0.5`).

## Example

25,000 cards, 12 days until an exam, only 10 allowed days, 500 review attempts/day (including relearning), with an optional 5-hour daily time constraint. The core result is a daily plan and modeled improvement in the expected number of cards recalled at the exam.

No production data or personal logs are included. JSON examples are illustrative, not empirical forecasts.
