---
title: "ADR-0034 — App time-cap boundary decision"
summary: "Record the owner decision to keep review-time caps unsupported and have the app planner hide them."
status: "Complete"
date: "2026-11-23"
---

# ADR-0034 — App time-cap boundary decision

- **Date:** 2026-11-23
- **Decision:** Keep review-time caps unsupported in v0; the app planner must not expose
  `daily_time_cap_seconds` or `total_time_cap_seconds`. The separate ADR-0018 compute deadline
  is not a study-time budget and must be labeled as evaluation budget.
- **Scope:** Cross-repo contract clarification; no optimizer code change.
- **Impact:** `fsrs_cards` ADR-0182/track B must hide the review-time fields before
  implementation. App ADR-0182 currently proposes them.
- **Evidence:** Optimizer ADR-0015/0018, app ADR-0182, owner decision 2026-11-23.
- **Status:** Complete.
