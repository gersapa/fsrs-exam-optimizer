---
title: "Glossary — common terminology and metric definitions"
status: "Active"
date: "2026-11-22"
---

# Glossary — common terminology and metric definitions

| Term | Definition / important limitation |
|---|---|
| `R(t)` or retrievability | FSRS-estimated probability of retrieving a card at time `t` under its present memory state. |
| `S`, stability | FSRS latent memory stability; model estimate, not direct biological measurement. |
| `D`, difficulty | FSRS latent difficulty; influences memory-state updates. |
| `RSD` | **Recall at Specific Date**: projected recall probability on a specified target (typically exam) assuming no additional review unless the card state was first simulated forward. |
| Baseline `NO_EXTRA_REVIEWS` | Sum of current-state RSD across eligible cards if no extra reviews are taken before exam. |
| Baseline `CONTINUE_STANDARD_POLICY` | Predicted recall after normal due-based app scheduling subject to explicitly defined capacity; stochastic, not equivalent to no reviews. |
| Expected recalled cards | `sum_i R_i(T)` for a fixed terminal card-state scenario; outer average across simulated futures for uncertain reviews. |
| Marginal gain (one review) | Model-estimated change in exam RSD relative to the defined no-extra-review trajectory, averaged over possible immediate review grades. This may omit downstream opportunities. |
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
