# 09 — FSRS Cards integration, operational behavior, and privacy

## Default rollout strategy
Start with offline **read-only policy evaluation** over an app-provided snapshot. Next add a callable library adapter. Live review integration and UI follow only after engine/model tests. Maintain an explicit feature flag or separate mode; ordinary app scheduling remains unaffected when disabled.

## Source audit integration findings (verify in current branch)
- `POST /v1/reviews` accepts explicit `card_id` and `rating` and routes to authoritative `ReviewService.submit` for persistence.
- Real review submissions update card and log atomically.
- App permits ahead/filtered/pre-due reviews; legacy daily claims are per preset and do not charge LEARNING/RELEARNING.
- `exam_revision` has a planning layer with simulated reviews and append-only plan versions, but not a global-attempt Monte Carlo optimizer.
- Session modes reportedly accept `normal`, `weighted`, `ahead`, `filtered`, not optimizer-specific value; session source context is incomplete for stream submissions.
- An optimizer session may interact with the one-active-session rule and existing plan-staleness hooks.
- Current HTTP schema does not support arbitrary review timestamps; live submissions should use actual `now`, while offline simulation may pass time in-process.

## Integration adapters
**App-owned outbound adapter:** SQL/domain → `MemorySnapshot` + model artifacts; reads scope, cards, logs, presets, calendar and current actual usage. No persistence in library. Recommended location: `fsrs_cards/apps/api/src/fsrs_cards_api/infrastructure/exam_optimizer/`. The dependency topology and version rules are in [`11_DEPENDENCY_MAP.md`](11_DEPENDENCY_MAP.md).

**App-owned inbound adapter:** `ScheduleResult` / `PolicyComparison` → day plan visualization, optional app-owned persisted plan and progress ledger; re-check card eligibility and fingerprint immediately before offering the next action. No automatic rating submission.

Policy comparison is an offline, read-only service: the app selects a policy set and displays
`E_A..E_D` plus the five differences. The app's ordinary review behavior and persistence are
unchanged regardless of which policy is being evaluated.

**Authoritative review path:** user rates one card → normal app review submission → DB records the transition → app records real attempt usage → optimization snapshot reloaded/replanned. **Do not bypass `ReviewService` or write S/D to the DB from optimization code.**

## Global budget vs existing daily limits
A new optimization-mode capacity is not automatically enforced by `presets.reviews_per_day`: the audit says only NEW/REVIEW claims hit those counters. Decide via ADR whether optimization mode:
1. remains advisory and the UI locally enforces a global ledger, subject to all app checks;
2. introduces a new explicit session mode and budget authority;
3. uses a constrained ahead/filtered adapter with known staleness behavior.

Avoid silently increasing per-preset limits or bypassing them. If real review submission may be blocked by legacy limits, surface a typed feasibility error and require an approved integration strategy. A preview plan is not a permission to ignore user app policies.

## Stale-plan and conflict handling
A previously optimized plan is stale if current card state, preset parameters, scope, suspension/burial, new card pool, timezone, calendar, exam date, or actual used budgets changed. App should use source revision/fingerprint and optimistic concurrency checks; never submit a recommendation for a card now ineligible. Rolling replanning updates **future decisions only** and keeps real reviews committed.

## One active card
Real UI presents exactly one active flashcard during repetition. Background batch candidate evaluation is permissible; the user sees one selected next card and options to follow normal review actions. The plan may show thousands of future card IDs, but these are advisory and mutable.

## Operations
- User explicitly starts long optimization; no invisible expensive run or automatic code/data modification.
- Run asynchronously in an **app-managed** worker/process if computation is long; library itself is synchronous/pure or exposes cancellation hook and resource budgets, not an autonomous background service.
- Export optional plan diagnostics without personal card text. Record seed/engine/version/params/snapshot fingerprint.
- App shows progress and allows cancellation; optimization failure must not disable normal review.
- Rate-limit expensive scenarios; cap candidate cards/trajectories/time based on performance benchmarks.
- Recompute daily or per review depending on selected cadence and latency; cheap candidate policy can handle instantaneous next-card selection.

## Security/privacy
- Raw card content not needed by optimizer; pass only opaque identifiers, tags/decks/weights and memory state.
- Logs may contain timing and rating information; minimize retention/export and restrict user boundaries.
- No cross-user aggregation by default. If introduced later, it needs explicit governance/permission and privacy controls.
- Reproducibility artifacts must not expose user data in telemetry or URLs.

## Compatibility and migration
For v0 no migration expected. Later, optional additions could include full historical FSRS weight snapshots, reset events, review source kind, plan history, or validation observations. These are **not blockers** and require a separate approval/ADR. Validate against audit's identified post-reset sequence risk before writing live optimizer-specific activity.
