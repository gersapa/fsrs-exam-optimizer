---
title: "First coding-agent handoff"
summary: "Historical read-only Phase 0 alignment task; superseded by the slice roadmap."
status: "Closed (historical)"
date: "2026-11-22"
---

# First coding-agent handoff: specification alignment, no implementation

> **Historical record.** SLICE-00 completed this handoff and SLICE-01–06 followed. Current
> work, including the four-policy amendment (ADR-0029), is tracked in
> [`slice-roadmap.md`](slice-roadmap.md).

Use this as the initial task for SLICE-00. The integration targets are fixed:

- `D:\_Projects\fsrs_cards` — application and data source, `master` @ `6466cd1` (source pin
  `7673faf`, ADR-0035; optimizer ref `c4eb449`, ADR-0038; the original SLICE-00 handoff used
  `37ba588`, historical).
- `D:\_Projects\Kuremo\fsrs-full` — authoritative FSRS-6 engine, `master` @ `5e3910e` (0.4.1).
- `exam_revision` is out of scope and superseded (ADR-0023).

> You are the implementing agent for the standalone FSRS Exam Optimization Library. First read
> `CLAUDE.md` and every linked design document, especially the audit traceability note and the
> open ADRs. (All ADRs are now accepted; this handoff remains historical.) This first task is **read-only**. Do not implement optimizers, modify sibling
> repositories, add migrations, or change existing review modes.
>
> 1. Inspect `fsrs_cards` and `fsrs-full` at the commits above and verify the audited
>    paths/interfaces. Report changed or stale audit assertions.
> 2. Evaluate whether the proposed DTOs (`MemorySnapshot`, `ExamScenario`, `ScheduleResult`),
>    `MemoryModel` and `ScheduleOptimizer` ports map cleanly to the current code. Identify
>    errors or unnecessary coupling.
> 3. Confirm study-day and exam-instant semantics, all-attempt counting, the two baselines,
>    new-card assumptions, and staleness criteria.
> 4. Produce ADR proposals for any remaining package/engine/fuzz/baseline/live-mode questions
>    not already covered by ADR-0001–0023.
> 5. Produce a precise first implementation slice: a read-only FSRS adapter, snapshot
>    contract, no-review RSD evaluator, and simple greedy baseline, with tests and expected
>    filenames.
> 6. Do not claim statistically sufficient personal grade models without inspecting actual
>    populated data. Do not perform DB writes, real review submissions, or expensive runs.
> 7. Return a verification matrix, issues sorted by severity, proposed documentation
>    corrections, and the exact tests for the first slice. Stop before implementation until
>    the architecture and interfaces are approved.

## Expected first agent response

- Current commits of both siblings and a source comparison.
- `READY / PARTIAL / MISSING / UNVERIFIED` matrix for source adapters and DTO mapping.
- Specific recommendations/ADRs with consequences.
- One small implementation plan, estimated complexity, acceptance cases, and affected files.
- Explicit declaration that **no production files or data were changed**.
