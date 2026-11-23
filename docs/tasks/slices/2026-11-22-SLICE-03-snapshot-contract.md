---
title: "SLICE-03 — Snapshot contract and no-write integration"
summary: "Canonical snapshot JSON round-trip with strict schema validation, plus a read-only SQLite adapter path proving zero writes."
status: "Complete"
date: "2026-11-22"
---

# SLICE-03 — Snapshot contract and no-write integration

- **Date:** 2026-11-22
- **Objective:** Freeze a canonical, versioned snapshot payload; prove a neutral snapshot can be
  imported from a read-only library and planned without any write to the source.
- **Requirement IDs / ADRs:** REQ-SIM-001, NFR-DATA-001; ADR-0005, ADR-0010, ADR-0025,
  ADR-0028.
- **Workstream / owned paths:** library core — `src/fsrs_exam_optimizer/contracts/models.py`,
  `tests/contract/`, `tests/integration/`, `docs/contracts/examples/`.
- **In scope:** snapshot serialization/deserialization, validation, example payload, read-only
  adapter test double, zero-write integration evidence.
- **Out of scope:** the real application adapter (phase 2), JSON Schema generation, migration,
  real user data, and the 25k benchmark.

## Code change

`MemorySnapshot` now has `to_dict()` / `from_dict()`, with `CardMemoryState.from_dict` and
`PresetConfig.from_dict` supporting them. The payload contains only neutral values: UUID
strings, state names, ISO-8601 UTC timestamps, preset parameters, and scope metadata. No card
text, ORM type, or database path is part of the contract.

Rules enforced by the reader:

- `schema_version` is required and must equal `0.1.0` in v0; anything else raises
  `InvalidMemorySnapshot`.
- Required fields are validated; unknown top-level keys are ignored so additive minor fields
  from a newer adapter do not break an older reader.
- Unknown card states, naive timestamps, duplicate card/preset IDs, missing presets, and
  out-of-range values are rejected by the existing DTO invariants.
- `fingerprint()` is identical before and after a JSON round-trip.

No optimizer or FSRS behavior changed.

## Contract artifact

[`docs/contracts/examples/snapshot.json`](../../contracts/examples/snapshot.json) is a
synthetic four-card snapshot (REVIEW, LEARNING, NEW, suspended REVIEW) with one preset. The
contract test parses it, requires exact `to_dict()` round-trip equality, and pins its
fingerprint (`bb41064f…`) so the example cannot drift silently.

## No-write integration evidence

A test-only adapter
([`tests/integration/app_snapshot_adapter.py`](../../../tests/integration/app_snapshot_adapter.py))
mirrors the future
`fsrs_cards/apps/api/src/fsrs_cards_api/infrastructure/exam_optimizer/snapshot.py`:

- it opens SQLite with `file:…?mode=ro`, so SQLite itself refuses writes;
- it maps rows to neutral DTOs and imports only the public `fsrs_exam_optimizer` facade;
- a synthetic library with REVIEW, LEARNING, NEW, and suspended cards is read, then both
  `no_extra_reviews` and `optimize_schedule` are run.

Assertions after planning:

- the database file SHA-256 is byte-identical;
- row counts are unchanged;
- the directory contains no new `-journal`, `-wal`, or `-shm` files;
- an `INSERT` and a `DELETE` on a read-only connection both raise
  `sqlite3.OperationalError`;
- the suspended card is excluded (3 eligible, 1 unlearned) and never scheduled;
- the result's snapshot fingerprint equals the input fingerprint.

The fixture schema is a minimal test schema, **not** the application's schema.

## Commands executed and actual results

```powershell
uv run ruff check .
# All checks passed!

uv run mypy src
# Success: no issues found in 20 source files

uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration
# 304 passed in 2.22s
```

Per layer: unit 61, contract 21, parity 215, architecture 3, integration 4.

## Sibling state

`fsrs-full` and `fsrs_cards` were not imported from this test path beyond the engine dependency;
`fsrs-full` source remained clean.

## Known limitations / unverified assumptions

- The integration adapter is a **test double**, not the application's adapter; phase 2 still
  owns the real one.
- The synthetic schema intentionally omits app tables such as `browser_cards`, suspensions, and
  burials; the real adapter must join them (ADR-0025).
- No JSON Schema file exists and the illustrative scenario/result examples remain unvalidated
  drafts.
- No real-data coverage; the application database is still reported as 0 bytes.
- The 25k benchmark and property/statistical layers remain open; Gate 1 is not passed.

## Status

**Complete.** Gate 1 still requires SLICE-04–05 and the offline 25k benchmark.
