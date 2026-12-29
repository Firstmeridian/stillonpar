# Development log

[简体中文](records_ZH.md) · [Document map](index.md) · [Workflow](workflow.md)

## Handoff · 2026-12-30

**Start with T01.** The development plan, bilingual documentation and synthetic acceptance data are ready. No product task has been implemented or verified. There is no product release.

The public repository `Firstmeridian/stillonpar` started on `main` with only the Apache-2.0 `LICENSE` in commit `dbcd804`. This identifies the initial repository state. Check the current working tree before editing.

| Scope | Status | Next action |
|---|---|---|
| Name and scope | Accepted | Follow [ADR-0001](decisions/0001-name.md). |
| Acceptance data | Checked | Use the [four synthetic Git cases](../acceptance/README.md) as product test inputs. |
| T01 · Offline audit | Pending | Give the installed CLI only [evidence.json](../acceptance/synthetic/evidence.json) and test all [T01 variants](implementation/first-task.md). |
| T02 · Codex import | Pending | After T01 passes, verify event order, gaps and duplicate handling in synthetic exports. |
| T03 · Git reconstruction | Pending | After T02 passes, verify version mappings, missing deliveries and read-only access to sources. |
| T04 · Historical review | Pending | After T03 passes, exercise the full report on repositories in two programming languages and rerun all offline checks. |
| T05–T07 | Planned, outside this goal | Leave active probes, external review and release evaluation for later work under the [plan](implementation/plan.md). |

Follow the [WSL setup guide](implementation/wsl.md). Use [one Codex CLI goal](implementation/goal.md) for T01 → T02 → T03 → T04. Record each task's evidence here and in the Chinese log, then continue after its required checks pass without waiting for approval. If a check remains blocked, keep the last verified state and name the next check. Stop after T04.

## Verified preparation

The recorded preparation run used Linux, Python 3.12.16 and Git 2.56.1.

```sh
python3 acceptance/check_example.py
```

| Fixture | Delivery D | Current N |
|---|---|---|
| F01 | FAIL | FAIL |
| F02 | FAIL | PASS |
| F03 | UNKNOWN | PASS |
| F04 | PASS | PASS |

Changing F03's expected result in a disposable copy should cause a nonzero exit. This check covers only the examples. It provides no product test, personal session import, live agent run or verification of the user's WSL setup. See [evidence and architecture](evidence.md) for the scope of the interface checks.

The [two synthetic history pages](../acceptance/README.md) also passed request and response schema checks using the Codex App Server protocol exported in the preparation environment. No private history import or live request was performed.

## Open decisions and risks

| Topic | Current approach | Revisit |
|---|---|---|
| Distribution and package name | The public repository uses Apache-2.0. Confirm the PyPI name, packaging obligations and release authorization separately. | Before distribution |
| Supported Codex versions | Prefer offline examples. Report any capabilities missing from the local version. | T02 and T05 |
| Retention and deletion of personal snapshots | Keep capture off by default. Specify opt-in scope by project. | Before T03 |
| Automatic Copilot CLI invocation | Start with manual transfer of an isolated set of materials. | After live validation in T06 |
| Automatic adjudication or scheduled reminders | Keep both optional and outside the offline core. | After an independent comparison demonstrates value |

## How to append a record

Keep the English and Chinese logs aligned. Preserve the first failing result and append fixes, reruns and corrections. Exclude personal data and private paths.

- **Handoff** — Include date, task, scope, code and check versions, commands actually run, observations, untested items and the next step.
- **Defect** — Record reproduction conditions, expected and actual behavior, impact, response and regression evidence. List unconfirmed suspicions as risks.
- **Decision** — Give the context, options, choice, consequences and conditions for reconsideration. Update the [evidence conventions](evidence.md) when terminology changes.
