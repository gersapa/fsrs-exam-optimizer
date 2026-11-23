---
title: "ADR-0025 — Snapshot extraction read model"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0025 — Snapshot extraction read model

- **Status:** Accepted (owner approval, 2026-11-22)
- **Date:** 2026-11-22

## Context

SLICE-00 verified that `cards` holds authoritative memory state and `preset_id`, while deck,
tags, suspension, burial, and effective retention are available from the `browser_cards`
projection and the `card_suspensions`, `card_burials`, and `decks` tables. `cards` has no
`deck_id` or tags column.

## Decision (proposed)

The application-owned snapshot adapter:

- reads memory state from `cards` and configuration from `presets`/`user_settings`;
- joins `browser_cards` for `deck_id`, `tags`, `suspended`, `burial_until`, and effective
  retention display;
- resolves retention provenance as card override → deck/group override → preset;
- pre-filters deleted/excluded rows and never sends card text.

The library receives only neutral DTOs and never imports the ORM.

## Consequences

- One read model, no duplicate queries in the library.
- `browser_cards` is a projection; the adapter must validate freshness or read authoritative
  rows for state.
- User priority (`card_priorities.priority`, 1–5) is scope metadata, not an objective weight.
