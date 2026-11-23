---
title: "SLICE-10B — Typed-package marker"
summary: "Ship py.typed in the wheel so the application can type-check public imports without ignore_missing_imports."
status: "Complete"
date: "2026-11-23"
---

# SLICE-10B — Typed-package marker

- **Date:** 2026-11-23
- **Objective:** Advertise the library's inline type information to downstream mypy users.
- **Requirement IDs / ADRs:** NFR-MAINT-001 (type hygiene), ADR-0001, ADR-0023.
- **Scope:** `src/fsrs_exam_optimizer/py.typed`, architecture test, packaging docs.
- **Out of scope:** changing public types or application mypy overrides.

## Implementation

- Added an empty `py.typed` marker inside the installable package.
- Added an architecture test asserting the marker is present next to
  `fsrs_exam_optimizer/__init__.py`.
- Built a wheel and verified `fsrs_exam_optimizer/py.typed` is included; hatchling's package
  discovery already carries the marker, so no build configuration change was required.

The application can now remove `ignore_missing_imports` for `fsrs_exam_optimizer` once it
installs a wheel or editable checkout that includes the marker.

## Commands executed and actual results

```powershell
uv run pytest tests/architecture/test_packaging.py -q
# 1 passed

uv run ruff check .
# All checks passed!

uv run mypy src
# Success: no issues found in 48 source files

uv build --wheel --out-dir .build-check
# wheel built and inspected: fsrs_exam_optimizer-0.1.0-py3-none-any.whl
# contains fsrs_exam_optimizer/py.typed
```

Full non-performance suite: **477 passed**.

## Known limitations

- The marker advertises types; it does not prove downstream mypy succeeds in the app. That
  needs an app-side run after the app accepts the dependency.
- The wheel is built locally; no CI publishes or verifies release artifacts.

## Status

**Complete.**
