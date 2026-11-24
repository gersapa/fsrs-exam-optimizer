---
title: "CI-01A — Private sibling token preflight"
summary: "The first CI run failed before tests because SIBLING_REPOS_TOKEN was absent; add an explicit preflight and record the remaining setup step."
status: "Partial"
date: "2026-11-23"
---

# CI-01A — Private sibling token preflight

- **Date:** 2026-11-23
- **Objective:** Make the private-sibling failure explicit and record what remains before CI can
  run.
- **Scope:** `.github/workflows/ci.yml`, CI evidence.
- **Out of scope:** creating or storing a personal access token.

## First run

GitHub Actions run `45291578436` (push of `23e2547`) failed at **Check out pinned fsrs-full**:

```text
repository 'https://github.com/gersapa/fsrs-full/' not found
```

The workflow had no `SIBLING_REPOS_TOKEN`; the fallback `github.token` cannot read the private
sibling. Tests, lint, and type checking never ran.

## Change

- Added a preflight step that fails with a clear `::error::` when `SIBLING_REPOS_TOKEN` is
  missing.
- The fsrs-full checkout now requires the token; it no longer falls back to `github.token`.
- Set repository variables `FSRS_FULL_REPOSITORY=gersapa/fsrs-full` and
  `FSRS_FULL_REF=5e3910e8d16143b6b9ff1358a2f7f4c55102a27b`.

## Remaining setup

Add a read-only `SIBLING_REPOS_TOKEN` repository secret with access to `gersapa/fsrs-full`.
A new push or manual dispatch will then exercise the full gate; CI is not verified until that
run passes.

## Status

**Partial** — workflow config complete; repository secret required before the first green run.

**Correction (2026-11-23):** the secret was configured and the first green run landed in
[`CI-01B`](2026-11-23-CI-01B-first-green-run.md).
