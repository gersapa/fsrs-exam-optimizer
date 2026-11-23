# FSRS Exam Optimization Library

**Status:** SLICE-01–05 implementation (22 November 2026), version `0.1.0`. The read-only
vertical slice exists: neutral contracts with a canonical snapshot JSON round-trip, the
`fsrs-core` adapter with hardened parity, a zero-write read-only integration path, the
no-extra-review evaluator with a labeled, provenance-bearing baseline result, and a
deterministic greedy baseline whose attempt budgets include simulated learning/relearning
follow-ups. Monte Carlo search and orchestration are not implemented yet.

A standalone planning library that uses existing FSRS-6 memory state and review observations to recommend reviews under exam-preparation constraints. It supports one replaceable scheduling-engine contract and several user-facing questions: maximum expected exam recall, minimum worthwhile workload, scenario comparison, new-card allocation, and rolling replanning.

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
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration
```

Python 3.11 is pinned in `.python-version`; `fsrs-full` is resolved from the local sibling
checkout (`../Kuremo/fsrs-full`, `>=0.4.0,<0.5`).

## Example

25,000 cards, 12 days until an exam, only 10 allowed days, 500 review attempts/day (including relearning), with an optional 5-hour daily time constraint. The core result is a daily plan and modeled improvement in the expected number of cards recalled at the exam.

No production data or personal logs are included. JSON examples are illustrative, not empirical forecasts.
