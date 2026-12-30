# Independently reproduce a candidate

[简体中文](goal_ZH.md) · [WSL setup](wsl.md) · [Plan and acceptance](plan.md) · [Handoff](../records.md)

## Optional Codex goal

[The archived goal](https://github.com/Firstmeridian/stillonpar/blob/de0cf44b4a5755c5797fd634c88c48ea18775bc6/docs/implementation/goal.md) describes T01–T04 only. For the current checkout, prepare the [environment](wsl.md) and run the checks directly or paste this line into a Codex session at the repository root.

~~~text
/goal Verify the current StillOnPar candidate under AGENTS.md. Record the revision, changes and versions. Use synthetic and bundled public inputs to run tools/verify.py, both language demos, retained study replays and applicable offline upgrades. Check evidence preparation, missing inputs, initial vs additional attempts, reviewer isolation, corrections and limitations. Investigate counterexamples and preserve failures before fixing within the requested scope. Report the tested revision, commands, results, skipped checks and next step in both development logs. Do not access personal logs, run targets or transcript commands, transfer private data, contact providers or publish artifacts without explicit authorization.
~~~

## What to verify

Read [AGENTS.md](../../AGENTS.md), the [development log](../records.md), [workflow](../workflow.md), [usage](../usage.md) and [evidence rules](../evidence.md). Record `git status --short --branch`, `git rev-parse HEAD` and tool versions. Preserve existing edits. On resumption, check what changed since the last run.

Use the full [acceptance plan](plan.md#t01) and [T01 brief](first-task.md). Verify these behaviors against the installed wheel outside the checkout. The [WSL guide](wsl.md) also shows how to inspect both demos with a separate editable install.

| Scope | Counterexample | Expected result |
|---|---|---|
| [T01 offline audit](plan.md#t01) | Replace integer 1 with true or remove only delivery evidence | Isolated input covers four cases and variants. Check reasons and agreement between terminal and JSON reports. |
| [T02 history import](plan.md#t02) | Newest page first, missing older page or summaries only | Restore event order and source from [synthetic pages](../../acceptance/README.md). Surface incomplete evidence. |
| [T03 version reconstruction](plan.md#t03) | Delivery includes lost uncommitted edits on a known commit | Keep delivery unknown and check the current version independently. Verify ranges, corrections, snapshot preview and unchanged source files and Git index. |
| [T04 historical review](plan.md#t04) | An edit after a passing test breaks delivery. A later fix passes. Also check an all-correct batch. | Both languages show the same actions for current defects, later fixes, missing evidence, undelivered work and passes. A clean batch has no invented fix. |
| [S02 preparation](../prepare.md) | Overlapping turns and a withdrawal mentioning another field | Explicit handoff and independent event order determine scope. Ambiguity needs review. |
| [T05 probes](../probe.md) | A failed first attempt followed by a pass or a missing second answer | Original scores survive regrading. Incomplete attempts cannot trigger alarms. |
| [T06 review](../panel.md) | A partial review and a serious dismissal later overturned | Retain the actual scope, original and amended decision. |
| [T07 trials](../research/results.md) | All-correct controls and unrecoverable evidence | No invented alarms. Report eligibility separately from usefulness. |

## How to hand off

1. Preserve the first failure. If a defect is reproducible, create a local branch such as `local/verify-candidate` before editing. Add a regression test, make the smallest relevant fix and rerun `python3 tools/verify.py`. Never weaken checks or replace expected answers to make them pass. Only temporary test repositories may receive synthetic commits.
2. Run `git diff --check`, inspect new files and compare both language versions. Record fixes in both development logs. Update affected instructions, READMEs and changelogs together. For uncommitted changes, include affected file names and content digests alongside the base revision.
3. Report commands, first and repeat results, skipped or blocked checks, a sanitized comparison with the [example](../../acceptance/example.txt) and the next reproducible step. If blocked, finish independent checks and preserve the cause and attempted remedies. Limit conclusions to the tested environment and synthetic cases.
4. Check the [current workflow](../workflow.md). Publish only with specific authorization. Record whether trials were offline, local integration, simulated handoff or live provider calls. Never count a blocked trial as a pass.
