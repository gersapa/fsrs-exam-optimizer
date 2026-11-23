---
title: "Glossary — common terminology and metric definitions"
status: "Active"
date: "2026-11-22"
---

# Glossary — common terminology and metric definitions

| Term | Definition / important limitation |
|---|---|
| DTO (Data Transfer Object) | A validated, serializable data container crossing the library boundary (for example `MemorySnapshot`, `ExamScenario`, `ScheduleResult`, `PolicyComparison`). It carries data and invariants, not database or ORM behavior. |
| `R(t)` or retrievability | FSRS-estimated probability of retrieving a card at time `t` under its present memory state. |
| `S`, stability | FSRS latent memory stability; model estimate, not direct biological measurement. |
| `D`, difficulty | FSRS latent difficulty; influences memory-state updates. |
| `RSD` | **Recall at Specific Date**: projected recall probability on a specified target (typically exam) assuming no additional review unless the card state was first simulated forward. |
| Baseline `NO_EXTRA_REVIEWS` (legacy alias) | Old name for `NO_REVIEWS`; must not mean "continue the regular schedule". |
| Policy `NO_REVIEWS` (A) | No review attempts during the preparation period; memory decays naturally. Deterministic projection, `E_A`. |
| Policy `REGULAR_FSRS` (B) | The application's ordinary due/backlog scheduling under the shared constraints; stochastic, `E_B`. The reference for the primary comparison. |
| Policy `FSRS_PLUS_OPTIMIZED` (C) | Mandatory regular-FSRS reviews first; optimizer reviews only from residual capacity; `E_C`. |
| Policy `FULLY_OPTIMIZED` (D) | The optimizer controls the whole budget, independent of due priority; `E_D`. |
| `Δ_optimizer` | Primary metric `E_D − E_B`: incremental expected recall from replacing ordinary FSRS selection. |
| Policy comparisons | The five signed differences: `E_B−E_A`, `E_C−E_B`, `E_D−E_B`, `E_D−E_A`, `E_D−E_C`, with uncertainty and named denominators. |
| Policy result | One policy's expected exam recall, uncertainty, attempts/time allowed versus used, optional daily plan, provenance, and warnings. |
| Capacity allowed / used | The hard maximum from the scenario versus the attempts or time actually simulated; a cap is not a quota. |
| Expected recalled cards | `sum_i R_i(T)` for a fixed terminal card-state scenario; outer average across simulated futures for uncertain reviews. |
| Marginal gain (one review) | Model-estimated change in exam RSD relative to the `NO_REVIEWS` trajectory, averaged over possible immediate review grades. This may omit downstream opportunities. |
| Full-horizon marginal value | Change in expected final objective after considering all future feasible actions and their opportunity costs. |
| Attempt | One actual submitted rating for a card; includes NEW, LEARNING, REVIEW, RELEARNING. Viewing/editing alone is not an attempt. |
| Daily cap | Hard upper bound on realized attempts (and/or duration) within the configured study day. Not a quota. |
| Available day | Study day on which the user permits attempts; blackouts may carry unfinished learning forward. |
| Grade model | Predicted distribution of Again/Hard/Good/Easy conditioned on review state/memory/context; fitted or fallback. |
| Relearning cost | Random downstream attempt count/time required after a failure; may be modeled by explicit step-state transitions, not necessarily fixed. |
| Monte Carlo simulator | Samples uncertain review paths under a specified policy and computes modeled terminal outcomes. |
| Policy optimizer | Searches/compares action-selection policies using a simulator or other evaluation method. |
| Rolling horizon | Recompute remaining plan from updated real states and consumed budgets as user proceeds. |
| Behavior-model calibration | Comparing predicted grades/outcomes with later observed review grades, on held-out history. |
| Policy comparison | Testing multiple selection strategies under comparable assumptions and evaluation seeds; does not itself establish real-world causality. |
| Model uncertainty | Lack of certainty in memory/grade/cost model and extrapolation, separate from finite Monte Carlo error. |
| Workload frontier | Estimated best achievable exam recall across attempt/time budgets; supports minimum-workload and diminishing-returns questions. |
| New-card allocation | Choosing whether and when to introduce eligible unlearned cards, with initial learning costs and separate result denominator. |
| Snapshot fingerprint | Stable identifier/checksum of the relevant cards, presets, scenario and data revision; used to detect stale recommendations. |
