---
title: "ADR-0026 — Terminal recall for NEW, LEARNING, and REVIEW states"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0026 — Terminal recall for NEW, LEARNING, and REVIEW states

- **Status:** Accepted (owner approval, 2026-11-22; needed by SLICE-01)
- **Date:** 2026-11-22

## Context

The objective sums terminal recall at the exam. The application RSD path returns `None` when a
card has no stability (`content/rsd.py`), while the engine `retrievability` returns `0.0` for a
NEW card (`memory.rs:205`). The optimizer must define one rule so results are consistent and
auditable.

## Decision (proposed)

At the terminal instant `T`:

- **REVIEW:** `R = retrievability_at(stability, elapsed_study_days(last_review, T), -w[20])`,
  matching the existing RSD baseline.
- **LEARNING / RELEARNING:** use the engine `retrievability(card, T, elapsed_engine_days,
  config)` from the simulated S/D; these states carry memory state and have a defined value.
- **NEW:** contribute exactly `0.0` to the objective and report the count separately as
  "unlearned cards". Do not treat them as missing data or silently drop them from the
  denominator.
- **Optional new-card pool:** a new card that was introduced and reviewed during the horizon
  is no longer NEW at `T`; it follows the state-based rule. The result reports existing-only
  and existing-plus-introduced denominators separately.

## Consequences

- The no-review baseline and the optimized objective use the same rule.
- Results state the NEW-card treatment and never imply an expected recall for unlearned cards.
- If the owner later prefers excluding NEW cards from the denominator, that is an additive
  result field, not a change to the default objective.
