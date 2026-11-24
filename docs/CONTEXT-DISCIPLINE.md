---
title: "Context discipline — keep tool output small"
summary: "Practical rules for Bash, Read, tests, and subagents so a session does not burn its context on logs."
status: "Active"
date: "2026-11-24"
---

# Context discipline — keep tool output small

Agent sessions lose most of their context to command output, not to thinking. A single
unfiltered test run or `cat` of a generated file can cost more than the work itself. The
target is **small, relevant excerpts**, not complete logs.

## Why the warning can still appear

`/context` is **cumulative**: it counts output already produced in the session, so documenting
the rule cannot shrink an active session. Global and project instructions are read at session
start; an edit made mid-session may only apply in the next session. Apply the rules manually
from the next tool call, and start a fresh session if the context is already heavy.

## Default budget

- Keep one Bash result under roughly **40 lines**; hard-cap exceptional output at 200 lines.
- Prefer a count, a summary, or the last 20–40 lines over the full output.
- If a command can produce thousands of lines, assume it will and filter it first.
- Use `/context` when a session feels heavy; high Bash token use is the usual cause.

## Bash rules

| Avoid | Use instead |
|---|---|
| `cat big.json` | `Read` with `offset`/`limit`, or `jq` to select fields |
| `git diff` on many files | `git diff --stat`, then `git diff -- <one path>` |
| `git log` | `git log --oneline -5` |
| full pytest output | `pytest ... 2>&1 \| tail -30` |
| full ruff/mypy output | `... 2>&1 \| tail -20` |
| `find` over the repo | `Glob`, or `rg --files \| head` |
| `grep -R` | `Grep` tool with `glob`/`head_limit` |
| `ls -R` | `ls` the one directory you need |
| full test collection | `pytest --collect-only -q \| tail -1` |

Examples:

```powershell
# test summary only
uv run pytest tests/unit tests/contract -q 2>&1 | tail -30

# one failing test, short traceback
uv run pytest tests/unit/test_x.py -q --tb=short 2>&1 | tail -40

# diff one file
git diff -- src/fsrs_exam_optimizer/api.py | head -120

# count tests without listing them
uv run pytest tests -o addopts="" --collect-only -q 2>&1 | tail -1
```

**Do not hide failures.** Piping to `tail` can mask an exit code. Use `set -o pipefail`
in Bash, or check `$LASTEXITCODE`/`${PIPESTATUS[0]}` and report the failure explicitly.
Never present a truncated run as a full pass.

## Read rules

- Read with `offset`/`limit` when you know the region; do not read a 1,000-line file whole.
- Search first with `Grep`/`rg -n`, then read only the matching area.
- Never re-read a file already in context; use what you have.
- When quoting a result, quote the relevant 5–20 lines, not the file.

## Test and verification rules

- Run the smallest targeted suite first; run the full gate once, at the end.
- Capture the summary line (`N passed`, `N failed`) and the first failure context.
- Do not dump every warning; filter to the failure signatures you would act on.
- When a command runs longer than the foreground timeout, let it run in the background
  and read only the final summary when it completes.

## Subagent rules

- Put an output budget in every subagent brief: “report the summary, files changed, exact
  commands/results; do not paste source or full logs.”
- Ask for aggregate metrics and the specific failing assertion, not transcripts.
- Have parallel agents write slice records; those records are the durable evidence.

## Exceptions

Read more only when:

- diagnosing a failure whose surrounding lines are essential;
- verifying a security- or data-sensitive change;
- the user explicitly asks for the full output.

Even then, read the narrow range or the relevant section, and state what you filtered.

## Checklist before every Bash call

- [ ] Can `Read`, `Grep`, or `Glob` do this instead?
- [ ] Is the output bounded (`head`, `tail`, `rg`, `wc`, `jq`)?
- [ ] Will a failure still be visible in the filtered output?
- [ ] Am I re-running something already in context?
