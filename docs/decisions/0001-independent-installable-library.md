---
title: "ADR-0001 — Independent installable library with public versioned contracts"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0001 — Independent installable library with public versioned contracts

- **Status:** Accepted (design direction; not implemented)
- **Date:** 2026-11-22

## Context

The optimizer must be usable and testable without the application UI, ORM, or HTTP layer,
and must be replaceable as the application evolves.

## Decision

Build a standalone Python package with a stable, versioned public facade and JSON-serializable
DTOs. The application owns extraction and persistence; adapters convert app data into the
library's neutral contracts.

## Consequences

- The library imports neither `fsrs_cards` nor an ORM.
- Breaking contract changes require a major schema version.
- Contract tests must run unchanged against every engine implementation.
