---
title: "CI-01 — Fast GitHub Actions gate"
summary: "Add a pull-request/push CI gate for lint, types, and non-performance tests using the pinned fsrs-full sibling."
status: "Complete"
date: "2026-11-23"
---

# CI-01 — Fast GitHub Actions gate

- **Date:** 2026-11-23
- **Objective:** Add an optimizer CI gate without making performance or GATE-1B part of every
  pull request.
- **Requirement IDs / ADRs:** NFR-MAINT-001, ADR-0031 (fsrs-full 0.4.1 pin).
- **Scope:** `.github/workflows/ci.yml`, `.gitignore`, ruff exclusion, CI documentation.
- **Out of scope:** publishing, release artifacts, performance/GATE-1B scheduling, and sibling
  repository changes.

## Implementation

- New workflow triggers on pull requests, pushes to `main`/`master`, and manual dispatch.
- It checks out `fsrs-full` at the pinned `5e3910e8d16143b6b9ff1358a2f7f4c55102a27b`, links it
  at the path expected by `pyproject.toml` (`../Kuremo/fsrs-full`), installs Rust 1.97.0 and
  Python 3.11, runs `uv lock --check` and `uv sync --frozen`, then `ruff`, `mypy`, and all
  non-performance test layers.
- `.ci/` is ignored by Git and excluded from ruff so the checked-out sibling inside the runner
  workspace is not linted as project source.
- Repository variables `FSRS_FULL_REPOSITORY` / `FSRS_FULL_REF` have defaults; private siblings
  require a read-only `SIBLING_REPOS_TOKEN` secret.
- Performance and GATE-1B remain explicit release checks.

## Verification

- Workflow YAML parsed successfully with PyYAML; one job (`gate`) and the expected checkout
  step are present.
- `uv run ruff check .`, `uv run mypy src`, and the local 564-test gate were run before this
  change; the only project change is the ruff exclude and CI metadata.
- **UNVERIFIED:** the workflow has not yet executed on GitHub Actions; the first run is the
  end-to-end validation of runner paths, sibling checkout, and the Rust build.

## Known limitations

- The sibling repository must be accessible; a missing private-repo token fails the workflow.
- The workflow is Linux-only and does not replace local Windows parity checks.
- Performance and GATE-1B timing remain manual release evidence.

## Status

**Complete**, pending the first GitHub Actions run.

**Correction (2026-11-23):** the first green run landed in
[`CI-01B`](2026-11-23-CI-01B-first-green-run.md) (run `45293111664`, 1m5s).
