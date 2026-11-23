---
title: "CI-01B — First green Actions run"
summary: "The fast gate completed successfully with the private sibling token in place."
status: "Complete"
date: "2026-11-23"
---

# CI-01B — First green Actions run

- **Date:** 2026-11-23
- **Run:** GitHub Actions `45293111664`, `workflow_dispatch`, `master`
- **Result:** **success** in 1m5s (job `138106636061`)
- **Scope:** CI verification only; no source changes.

## Steps

All steps passed:

1. Check out repository
2. Validate sibling token
3. Check out pinned `fsrs-full` (`5e3910e`, 0.4.1)
4. Link the sibling at the pyproject path
5. Set up uv and Python 3.11
6. Set up Rust 1.97.0
7. `uv lock --check`
8. `uv sync --frozen`
9. `ruff check .`
10. `mypy src`
11. Non-performance test layers (564 tests)

The only annotation is the upstream Node.js 20 deprecation warning for `actions/checkout@v4`
and `astral-sh/setup-uv@v6`; it did not fail the job.

## Status

**Complete.**
