# Development workflow

[简体中文](workflow_ZH.md) · [Document map](index.md) · [Development log](records.md)

## One local goal for T01–T04

Start in [WSL Ubuntu](implementation/wsl.md) and give Codex CLI the [single `/goal`](implementation/goal.md). Read the root [AGENTS.md](../AGENTS.md), the [implementation plan](implementation/plan.md) and the [T01 brief](implementation/first-task.md). Work in order **T01 → T02 → T03 → T04**. The plan and goal contain the full acceptance criteria. Use these checkpoints to decide when to continue.

| Task | What to verify before continuing |
|---|---|
| T01 · Offline audit | Run the installed CLI outside the checkout with an isolated copy of `evidence.json`. Verify the four cases and all variants, including malformed inputs. Compare JSON and terminal output. |
| T02 · Codex import | Test synthetic exports with complete, truncated, unknown, archived and duplicate records. Check the order of tests and edits across days and sessions. |
| T03 · Git reconstruction | Check exact commits, ranges and opt-in snapshots in temporary repositories. Keep missing deliveries unknown, retain corrections and verify the source working tree is unchanged. |
| T04 · Historical review | Run imports through to the report on synthetic repositories in Python and one other language. Check confirmed and withdrawn requirements, edits after tests, later fixes, missing deliveries and evidence gaps. Rerun the full offline suite. |

For each task, fix failures within scope, rerun affected checks, record the outcome in both languages and continue automatically when the checks pass. No approval is needed between tasks. If a required check remains blocked, record the last verified state, the reason and the next reproducible step. Do not mark it as passed or skip ahead. After T04, report the results and stop. T05–T07 are outside this goal.

Use synthetic data for local verification. Do not read personal histories, launch external reviewers or model runs from the product, push changes, create tags or publish packages as part of this goal.

## Repeat for each task

| Step | Action | Evidence to keep |
|---|---|---|
| Start | Read the task, log and working tree. Recheck the last verified behavior. Write down the user-visible change and one way it could fail. | Baseline, scope and counterexample |
| Write a failing test | Reproduce the failure, then add a correct implementation and a case with missing evidence. Identify the requirement behind each expectation. | Initial failure, expectations and coverage |
| Implement | Complete one path from input to user-visible output. Check interface differences against the documented versions. | Small, focused change and explicit behavior for unsupported inputs |
| Verify | Test individual rules, then inspect the actual CLI report. Rerun affected checks after edits. | Tested content identifier, commands, results and gaps |
| Review | Choose independent review according to risk. Show the effective requirements and code before revealing earlier opinions. Retain unresolved issues. | Findings, counterexamples and subsequent decisions |
| Hand off | Update both languages and name the exact test to resume with. | A record another session can use without prior context |

## Git and collaboration

- Start with `git status --short --branch`. Preserve existing work. For separate assignments, a short-lived branch per task is useful. Keep each change independently verifiable. Remote actions require the owner's authorization.
- T02 and T03 share the minimum input contract established in T01. Adapters translate evidence and leave the verdict rules in the core. In T04, run the entire workflow with sanitized examples in the source format.
- In a pull request, explain the motivation, before-and-after results, tested version, evidence locations, gaps, compatibility impact and rollback procedure. For documentation changes, verify links, language parity and commands against the actual checkout.
- Start CI with offline tests, the installed entry point and synthetic repositories. Check live CLIs and external services locally when authorized. Keep raw sessions and private paths out of public logs.
- Preserve user data when reverting development changes. For storage changes, test reads of old examples, recovery from failures and index rebuilding. An audit must never trigger an automatic rollback of the target project.

## Status and documentation

Use **planned → in progress → implemented → verified → released**. When blocked, retain the previous status and specify the reason and next check. Verification requires evidence from the tested version. A release requires a real release reference.

Keep each development document in English (`*.md`) and Simplified Chinese (`*_ZH.md`). Update both in the same change, cross-link them and keep scope, status, commands, acceptance criteria and evidence aligned. Run `python3 tools/check_docs.py`, then compare the meaning in both versions. Keep a single copy of machine-readable evidence. The root [AGENTS.md](../AGENTS.md) is the sole active instruction file. The [Chinese translation](../AGENTS_ZH.md) is for reference.

Update the [development log](records.md) and affected specifications first. For changes users can see, update both READMEs and the [changelog](../CHANGELOG.md). Each log entry should include the date, status, one sentence in each language about the effect on users, a test ID or evidence link and remaining gaps. Keep only sanitized facts about private work. Personal delivery evidence stays out of the public repository.

The project Page summarizes confirmed changes, sources and next steps in both languages. The Page and Git do not sync automatically.

## Before the first public release

1. The public repository is `Firstmeridian/stillonpar` on `main`. The repository uses Apache-2.0. Check the license and notices in the release artifact and confirm distribution scope and release authorization with the owner. Check the GitHub destination and PyPI name directly. An empty search is inconclusive.
2. Install the release artifact in a clean environment. Verify imports, command help, offline auditing and execution from another directory. Inspect the package for personal records and model credentials.
3. Verify new CLI and Skill behavior. Label unverified external adapters experimental or defer them.
4. Record the version, reproducible build steps, bilingual instructions and known limitations. Add the actual release link after publication.
