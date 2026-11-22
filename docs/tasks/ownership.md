---
title: "Workstream ownership register"
summary: "Active workstreams, owned paths, shared files, and integrator."
status: "Active"
date: "2026-11-22"
---

# Workstream ownership register

Adapted from ADR 0138 of `fsrs_cards` (see
[`../reference/parallel-delivery-program-report.md`](../reference/parallel-delivery-program-report.md)).
One workstream works one bounded slice. Overlapping owned write paths are invalid.

## Rules

- Every active workstream declares: slice ID, owned path prefixes, shared files it needs, the
  named integrator, and its scoped verification command.
- A workstream that needs a shared file requests the integrator; it does not edit the file.
- The integrator batches shared-file edits and integrates at the declared cadence.
- Scoped verification is the per-session gate; the full baseline runs at integration, nightly,
  and release.
- A workstream is removed from the table when its slice is recorded as complete.

## Active workstreams

| Workstream | Slice | Owned paths | Shared files needed | Integrator | Scoped verification |
|---|---|---|---|---|---|
| — | — | — | — | — | — |

No workstream is active. Add a row before starting work.

## Integrator-owned paths (shared)

| Path | Reason |
|---|---|
| `pyproject.toml`, `uv.lock` | Dependency and version authority |
| `docs/README.md`, `docs/decisions/README.md`, `docs/tasks/slice-roadmap.md` | Generated or shared indexes |
| `src/<package>/__init__.py`, `src/<package>/api.py` | Public facade |
| `tests/conftest.py` | Shared fixtures |
| `CLAUDE.md`, `docs/SDLC-GOVERNANCE.md` | Process authority |

## Escalation

If two workstreams need the same non-shared file, stop and ask the integrator to assign
ownership. Never resolve the conflict by silently editing the other workstream's path.
