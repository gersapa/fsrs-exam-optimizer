---
title: "Docs truth pass — runbook and cadence"
summary: "How to reconcile current-state pins and status after sibling merges, and when to run it again."
status: "Active"
date: "2026-11-24"
---

# Docs truth pass — runbook and cadence

## Why

The app, the optimizer, and `fsrs-full` move independently. Current-state prose (pins, schema,
test counts, “what is wired”) drifts even when the code is correct. Historical slice records
and accepted ADRs must stay as written; only current-state documents are reconciled.

## When to run

Run a **docs-only truth pass**:

1. After every app pin move (`FSRS_EXAM_OPTIMIZER_REF`) or app `master` change that alters
   schema/status.
2. After every sibling merge that changes the optimizer API, schema, or planner behavior.
3. Before every library release and after every GATE-1B/performance run.
4. At least **monthly**, even when nothing is known to have moved.
5. Immediately when `tests/architecture/test_current_state_pins.py` fails.

The test fails when a current-state doc misses the current app master/optimizer ref, contains a
known stale pin outside a line marked historical/superseded, or when the last truth pass is
older than 60 days.

## Source of truth

[`../current-state.json`](../current-state.json) holds the current values and the next
scheduled pass (`next_scheduled`; currently 2026-12-24):

- library version;
- app `master`, source pin, optimizer ref, schema version, Alembic revision;
- `fsrs-full` engine pin and repository master;
- the stale-pin list used by the guard test.

Update this file first, then the prose.

## Checklist

1. Confirm the actual heads:
   - optimizer `git log --oneline -1`;
   - app `git log --oneline -1`;
   - `fsrs-full` `git log --oneline -1`;
   - app schema constants.
2. Update `docs/current-state.json` (`last_truth_pass` = today).
3. Update current-state prose:
   - `CLAUDE.md` integration targets and status;
   - `README.md` integration targets;
   - `docs/tasks/slice-roadmap.md` baseline/latest evidence;
   - `docs/tasks/APP-CONSUMPTION-HANDOFF.md` status and remaining items;
   - `docs/testing.md` G5 and gate numbers;
   - `docs/architecture/00_INVARIANTS.md`, `03_DATA_MAPPING.md`, `11_DEPENDENCY_MAP.md`;
   - `docs/decisions/README.md` current-pins note.
4. Do **not** rewrite historical slice records or accepted ADRs. Add a dated correction or a
   new record if a historical statement is materially wrong.
5. Run the guard:
   ```powershell
   uv run pytest tests/architecture/test_current_state_pins.py tests/architecture/test_documentation.py
   ```
6. Search for stale values with bounded output:
   ```powershell
   rg -n "old-sha|schema 50|refused" CLAUDE.md README.md docs --glob '!docs/tasks/slices/**' --glob '!docs/decisions/**' | head -40
   ```
7. Commit the docs-only change. If the pass reveals a code mismatch, record it as a separate
   slice; do not hide it in a docs commit.

## Boundary

This pass changes documentation and the pin guard test only. It never changes optimizer code,
app code, scheduling, or data. Sibling edits are limited to their own current-state docs and
must respect their read-only/ownership rules.
