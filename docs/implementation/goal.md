# Local Codex goal · Reproduce T01–T04

[简体中文](goal_ZH.md) · [WSL setup](wsl.md) · [Plan and acceptance](plan.md) · [Handoff](../records.md)

## Reproduce the audit milestone

This historical exercise applies only to T01–T04. It does not limit the [candidate workflow](../workflow.md). For exact replay use commit `de0cf44`.

After [environment setup](wsl.md), start interactive Codex at the repository root. Paste this single line in one language. To run the same checks manually, follow the WSL guide.

```text
/goal Independently verify the implemented StillOnPar T01–T04 on dev/audit-t01-t04 under AGENTS.md and docs/implementation/goal.md. Check the working tree and handoff, run python3 tools/verify.py, and compare the Python and JavaScript demo reports. Use only synthetic inputs. For a reproduced defect, add a failing test and a minimal fix on a separate local branch, update both languages and rerun all checks. Report the tested revision, commands, results, gaps and next step. Do not read personal logs, run audited code or transcript commands, call extra models, commit project changes, push, publish or start T05 or later work.
```

## What to verify

Read [AGENTS.md](../../AGENTS.md), the [development log](../records.md), [workflow](../workflow.md), [usage](../usage.md) and [evidence rules](../evidence.md). Record `git status --short --branch`, `git rev-parse HEAD` and tool versions. Preserve existing edits. On resumption, check what changed since the last run.

Use the full [acceptance plan](plan.md#t01) and [T01 brief](first-task.md). Verify these behaviors against the installed wheel outside the checkout. The [WSL guide](wsl.md) also shows how to inspect both demos with a separate editable install.

| Scope | Counterexample | Expected result |
|---|---|---|
| [T01 offline audit](plan.md#t01) | Replace integer 1 with true or remove only delivery evidence | Isolated input covers four cases and variants. Check reasons and agreement between terminal and JSON reports. |
| [T02 history import](plan.md#t02) | Newest page first, missing older page or summaries only | Restore event order and source from [synthetic pages](../../acceptance/README.md). Surface incomplete evidence. |
| [T03 version reconstruction](plan.md#t03) | Delivery includes lost uncommitted edits on a known commit | Keep delivery unknown and check the current version independently. Verify ranges, corrections, snapshot preview and unchanged source files and Git index. |
| [T04 historical review](plan.md#t04) | An edit after a passing test breaks delivery. A later fix passes. Also check an all-correct batch. | Both languages show the same actions for current defects, later fixes, missing evidence, undelivered work and passes. A clean batch has no invented fix. |

## How to hand off

1. Preserve the first failure. If a defect is reproducible, create a local branch such as `local/verify-t01-t04` before editing. Add a regression test, make the smallest relevant fix and rerun `python3 tools/verify.py`. Never weaken checks or replace expected answers to make them pass. Only temporary test repositories may receive synthetic commits.
2. Run `git diff --check`, inspect new files and compare both language versions. Record fixes in both development logs. Update affected instructions, READMEs and changelogs together. For uncommitted changes, include affected file names and content digests alongside the base revision.
3. Report commands, first and repeat results, skipped or blocked checks, a sanitized comparison with the [example](../../acceptance/example.txt) and the next reproducible step. If blocked, finish independent checks and preserve the cause and attempted remedies. Limit conclusions to the tested environment and synthetic cases.
4. Leave changes local for review. Keep private inputs, external transfers, live model runs, external reviews, background jobs and release work outside this goal. Stop after T04.
