# Local Codex goal · T01–T04

[简体中文](goal_ZH.md) · [WSL setup](wsl.md) · [Plan and acceptance](plan.md) · [Handoff](../records.md)

## Paste into Codex CLI

Start interactive Codex at the repository root and paste the single line below in one language. The remaining sections contain the instructions referenced by the goal and stay in the repository.

```text
/goal In the current StillOnPar repository follow AGENTS.md and docs/implementation/goal.md to implement and verify T01 through T04 in order. Deliver an installable offline history audit CLI. Inspect the working tree and handoff first. For each task write failing tests, implement, verify and update both languages and the evidence. Continue after each pass without asking for confirmation. Fix failures and retest. After T04 verify the installed artifact outside the repository, run history import, revision mapping and reporting in temporary Git repositories in two programming languages, rerun all offline tests, and report reproduction commands, results and unverified scope. Use only synthetic data. Do not read personal history, execute audited code, call extra models, commit automatically, push, publish or start T05.
```

## Deliverable

A developer without a prior baseline can supply selected history exports, a temporary Git repository and independent observations to a local command. They can see issues at delivery and today, then decide whether to fix, recover evidence or retain a regression case. Terminal and JSON reports must convey the same facts and gaps. Allow users to confirm requirements and correct version mappings. Describe supported input formats and limits. Do not claim validation of a live service or hidden model identity.

## Execution

1. Read [AGENTS.md](../../AGENTS.md), [records](../records.md), [workflow](../workflow.md), [requirements](../spec.md), [evidence](../evidence.md), [section 5 of the plan](plan.md#t01) and [T01 brief](first-task.md). Check `git status --short --branch` and existing changes first. On resumption, compare current changes with recorded evidence and rerun affected checks.
2. Use the project virtual environment and temporary directories. Run `python3 tools/check_docs.py` and `python3 acceptance/check_example.py`. Distinguish fixture checks from product verification. Synthetic commits are allowed inside disposable test repositories.
3. Work on one milestone at a time. The table below points to the full positive, negative and error cases in the plan. Fix failures at their source. Never loosen acceptance criteria, replace expected answers or bypass a failing check. When genuinely blocked, finish all remaining independent checks and record the failing command, cause, attempted remedies and conditions for resumption.
4. Append a short handoff to both versions of the records at each stage. Record the task, identifiable tested code and tests, initial and repeat runs, results, gaps and next command. For an uncommitted tree, include a file list with content digests. HEAD alone is insufficient. Keep the affected documentation, README and changelog in both languages current when requirements, behavior or commands change.

| Verify in order | Key counterexample | Expected artifact |
|---|---|---|
| [T01 offline audit](plan.md#t01) | Replace integer 1 with true, or remove D alone | Run the installed CLI with isolated inputs. Cover all four cases and variants, retaining reasons by requirement |
| [T02 history import](plan.md#t02) | Newest first, missing older page, or summaries only | Reconstruct order, source and gaps from [synthetic pages](../../acceptance/README.md). Never treat a summary as complete |
| [T03 delivery reconstruction](plan.md#t03) | The same commit includes later workspace changes that have since been lost | Inspect B, T, D, N and intervals read-only. Offer a manual snapshot preview. Keep unknown D and mapping corrections traceable |
| [T04 review queue](plan.md#t04) | An edit follows a passing test at T, D fails and N passes. Also test an all-correct batch | Equivalent actions in Python and a second programming language. Distinguish current failures, fixed cases, unknowns, undelivered work and passes |

## Final verification

- Build a distribution from the final code. Install it in a clean temporary environment and run `stillonpar --help`, `stillonpar audit --help` and the audit itself outside the repository. Ensure the tests use the installed artifact without relying on the source path, answers, home directory or editable installation. Exclude fixtures and answer keys from the distribution.
- Use an independent test driver to create temporary repositories and observations. The auditor stays read-only. Use the same import, confirmation, mapping and reporting path with two actual languages. Renaming file extensions is insufficient. Also remove delivery evidence and check that history becomes unknown while the current check survives.
- Rerun T01–T04 offline checks, fixture validation, documentation checks and `git diff --check`. Inspect new files too. Supply a sanitized real output, commands reproducible in a clean environment, per-task evidence of passing or blocked checks, and remaining user decisions. Never count skipped checks as successful.
- Defer `probe`, Skills, external review, multi-agent orchestration, background jobs and publication. Do not change other projects, read personal histories, transfer data, replay log commands or run audited repository code. Leave changes on the local development branch for review. Commits inside temporary test repositories are allowed.
