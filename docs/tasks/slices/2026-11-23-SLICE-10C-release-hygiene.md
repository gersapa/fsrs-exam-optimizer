---
title: "SLICE-10C — Release metadata and documentation-index checks"
summary: "Keep package metadata, __version__, and the docs index from drifting."
status: "Complete"
date: "2026-11-23"
---

# SLICE-10C — Release metadata and documentation-index checks

- **Date:** 2026-11-23
- **Objective:** Add small release invariants that were previously maintained by hand.
- **Requirement IDs / ADRs:** NFR-MAINT-001, ADR-0001.
- **Scope:** architecture tests, documentation index.
- **Out of scope:** publishing, CI setup, or changing package metadata values.

## Implementation

- Added tests that:
  - `fsrs_exam_optimizer.__version__` matches `pyproject.toml` `project.version`;
  - the supported Python floor is `>=3.11`;
  - the `fsrs-full>=0.4.0,<0.5` dependency remains declared;
  - every Markdown file under `docs/` is reachable from `docs/README.md`.
- Added the missing SLICE-10, SLICE-10A, SLICE-10B, and APP-PIN-01 records to the
  documentation index.

## Tests and commands

```powershell
uv run pytest tests/architecture/test_documentation.py tests/architecture/test_packaging.py -q
# 4 passed

uv run ruff check .
# All checks passed!

uv run mypy src
# Success: no issues found in 48 source files
```

Full non-performance suite: **480 passed**.

## Known limitations

- The documentation-index test is textual: it checks that each relative path appears in the
  index, not that every link target resolves.
- No CI runs these checks automatically; they run in the local gate.

## Status

**Complete.**
