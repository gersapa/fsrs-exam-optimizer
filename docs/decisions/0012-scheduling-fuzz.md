---
title: "ADR-0012 — Scheduling fuzz policy"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0012 — Scheduling fuzz policy

- **Status:** Accepted (2026-11-23; Option 4)
- **Proposal added:** 2026-11-23. The decision below is the owner's choice.

## Decision (2026-11-23)

**Option 4 — deterministic fuzz off for all comparisons, with a separate labeled sensitivity
preview.**

- All four-policy comparisons and release evidence keep using unfuzzed intervals (current
  behavior). No comparison path samples fuzz.
- Results disclose the convention with a `fuzz_convention` warning so the deviation from the
  app's fuzzed due dates is visible.
- A "what if the due dates were nudged?" sensitivity preview is approved in principle but is
  **not implemented**. It must be a separate result path with its own seed and an explicit
  label, never the primary comparison. It is scheduled as a future slice.
- Fuzz must never be sampled silently in the primary comparison path.

## Context

The app's presets carry `enable_fuzzing`. The optimizer's FSRS adapter currently forces fuzzing
off for deterministic planning and parity. The app's real scheduler may apply fuzz when it sets
the next due date, so a simulated schedule can diverge from what the user would actually see.

Fuzz affects due-date timing, not the memory transition itself. The objective and all policy
comparisons must use the same convention.

## Options

### Option 1 — Deterministic fuzz off for optimization and parity (current)

All simulated due dates use the unfuzzed interval; results are reproducible and directly
comparable across policies.

- Clean parity with the pure FSRS transition and stable run IDs.
- Diverges from the app's real due dates when the preset enables fuzzing; must be disclosed.

### Option 2 — Sample the app's real fuzz distribution in the environment

Use the app's fuzz bounds/distribution during simulation, with a recorded seed.

- Closer to real submission behavior.
- Adds randomness beyond the grade model; paired comparisons and reproducibility become more
  complex; needs the exact app distribution and bounds.

### Option 3 — Replay the exact application fuzz seed

Persist and replay the app's actual fuzz draw for each card.

- Highest fidelity for a specific run.
- The optimizer usually plans before the app draws, so the seed may not exist; not viable for
  counterfactual policies.

### Option 4 — Off for comparisons, labeled sensitivity mode for preview

Keep fuzz off in all policy comparisons; optionally run a separate, clearly labeled sensitivity
preview with sampled fuzz.

- Preserves the primary comparison; exposes the deviation without contaminating it.
- Requires a second result path and a seed/provenance label.

## Recommendation (proposal, not accepted)

Keep **Option 1** for all four-policy comparisons and release evidence. If the app needs a
preview that mirrors fuzzed due dates, add Option 4 as an explicitly labeled sensitivity mode,
never as the primary result. Do not silently sample fuzz in the comparison path.

## Decision questions for the owner

1. Does the app actually fuzz every due date, or only some presets/cards?
2. Is the app's fuzz distribution and seed available to the adapter?
3. Must the primary comparison remain deterministic?
4. Should a fuzz sensitivity mode be user-visible, and how is it labeled?
5. How is the deviation from real due dates disclosed in results?

## Library implications

No change while Option 1 is in force. `PresetConfig.enable_fuzzing` remains metadata; the
adapter's forced-off convention is documented. Option 2/4 would add a fuzz port, seed
provenance, and separate comparison settings; all policies would share the same convention.

## Consequences of leaving this open

The optimizer remains deterministic and comparable, but its simulated due dates may differ from
the app's fuzzed dates. This must be stated; it does not block the current policy comparison.
