---
title: "SLICE-10A — Progress ledger persistence round-trip"
summary: "Versioned ProgressLedger JSON read/write for app-owned plan and progress persistence."
status: "Complete"
date: "2026-11-23"
---

# SLICE-10A — Progress ledger persistence round-trip

- **Date:** 2026-11-23
- **Objective:** Let the application persist and reload a `ProgressLedger` without hand-written
  parsing, while preserving the SLICE-10 reconciliation semantics.
- **Requirement IDs / ADRs:** REQ-API-005, ADR-0008, ADR-0030.
- **Scope:** `contracts/orchestration.py`, unit tests, contract docs.
- **Out of scope:** app persistence, plan-store schema, and any change to reconciliation rules.

## Implementation

- `ProgressLedger.to_dict()` now includes `schema_version` (`0.1.0`).
- `ProgressLedger.from_dict()`:
  - validates the payload is a JSON object and the schema version matches exactly;
  - parses ISO date keys and ISO-8601 timestamps;
  - rejects wrong types, empty review IDs, and malformed maps with `InvalidScenario`;
  - ignores unknown additive top-level keys;
  - restores the same canonical review-ID order and fingerprint.
- Existing ledger validation and `rolling_replan` behavior are unchanged.

## Tests

- Unit: JSON round-trip, fingerprint stability, unknown-key tolerance, and ten invalid payload
  shapes.
- Full non-performance suite: **476 passed** (unit 170, contract 34, parity 223, architecture 3,
  integration 28, property 6, statistical 12).
- `ruff` and `mypy` clean.

## Known limitations

- The ledger has no Pydantic dependency and therefore no generated JSON Schema yet.
- Persistence ownership remains the application's; the library only supplies the neutral
  round-trip.
- IDs are canonicalized as strings; the DTO does not enforce UUID syntax because the app's
  review-log IDs are opaque strings at the boundary.

## Status

**Complete.**
