---
title: "SLICE-17 — release packaging and metadata"
summary: "Build the wheel/sdist, verify contents, and add changelog/metadata hygiene."
status: "Complete"
date: "2026-11-23"
---

# SLICE-17 — release packaging and metadata

- **Date:** 2026-11-23
- **Objective:** Verify the package builds cleanly, ships the right files, and has release
  metadata and a changelog.
- **ADRs / requirements:** NFR-MAINT-001, SLICE-10B/C release hygiene.
- **Scope:** `uv build`, wheel/sdist inspection, project metadata, `CHANGELOG.md`, a README
  build section, and architecture guards.
- **Out of scope:** publishing to an index, a license choice, and a version bump.

## Build result

`uv build` produced:

- `dist/fsrs_exam_optimizer-0.1.0.tar.gz`
- `dist/fsrs_exam_optimizer-0.1.0-py3-none-any.whl`

Wheel inspection:

- all package modules present, including `behavior/observations.py` and `profiles.py`;
- `py.typed` present;
- no `tests/` entries;
- `Requires-Python: >=3.11`;
- `Requires-Dist: fsrs-full<0.5,>=0.4.1` and `tzdata>=2025.2`;
- `Project-URL: Repository` and the typed/alpha Python classifiers;
- `Description-Content-Type: text/markdown`.

## Metadata and docs

- `pyproject.toml` gained keywords, classifiers, and the repository URL.
- `CHANGELOG.md` records the 0.1.0 release candidate, capabilities, and known limitations
  (including that no license is declared yet).
- README gained a Build section and links the changelog.
- Two architecture guards assert the changelog contains the current version and that the
  project declares the typed classifier and repository URL.

## Commands and actual results

```powershell
uv build                    # wheel + sdist built
uv run ruff check .         # All checks passed!
uv run mypy src             # Success: no issues found in 51 source files
uv run pytest tests/architecture -q   # 9 passed
uv run pytest tests/unit tests/contract tests/parity tests/integration tests/property tests/statistical
                            # 552 passed
```

## Known limitations

- No license file is declared; this is an owner decision, not added here.
- The version remains 0.1.0; no release has been published.
- The build was not repeated in CI (there is no CI); artifacts are ignored by `.gitignore`.

## Status

**Complete.** The package builds cleanly with the expected wheel contents and metadata.
