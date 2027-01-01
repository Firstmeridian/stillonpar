# Document map

[简体中文](index_ZH.md) · [StillOnPar](../README.md)

Start with the [first run](getting-started.md), [examples and command index](examples.md), [configuration](configuration.md) and [architecture](architecture.md). The [WSL guide](implementation/wsl.md) and [audit replay](implementation/goal.md) support independent checks. See the [candidate plan](implementation/plan.md) for scope.

For the current candidate, see [scope, evidence and recovery](handoff.md). The owner maintains the external Page. The [optional bilingual supplement](page.md) describes RC3 for review.

## What to read and update

| Question | Primary reference | When to update it |
|---|---|---|
| How do I run an audit and read the results? | [Usage](usage.md) · [Sample report](../acceptance/example.txt) | Inputs, command options, output or limitations change. |
| How do I start from a saved history? | [Evidence preparation](prepare.md) | Source support, approval, Git selection or observation import changes. |
| How can I measure a regression? | [Fixed probes](probe.md) · [Sampling and follow-up](sampling.md) | Task, baseline, comparison, grading or sampling rules change. |
| How do I invite or assess reviewers? | [Review protocol](panel.md) · [Skill and adapters](integrations.md) | Materials, permissions, roles, disputes or compatibility change. |
| What is the project called? | [Naming decision](decisions/0001-name.md) | Record a change in a successor decision and link both decisions. |
| What should the product do? | [Product requirements](spec.md) | Scope, constraints or acceptance criteria change. |
| How do we interpret evidence? | [Evidence and architecture](evidence.md) · [Versioning](decisions/0002-candidate.md) · [Delivery cutoff](decisions/0003-cutoff.md) · [Comparison plan](decisions/0004-comparison.md) | Formats, states, rules, permissions or adapter behavior change. |
| What comes next and how much work is involved? | [Implementation plan](implementation/plan.md) | Dependencies, tradeoffs, estimates or milestones change. |
| How do I prepare the local checkout? | [WSL Ubuntu setup](implementation/wsl.md) | Prerequisites, setup commands or local checks change. |
| How do I independently verify the candidate? | [Codex CLI goal](implementation/goal.md) | The goal, task order, required checks or stopping conditions change. |
| What does T01 require? | [First task](implementation/first-task.md) | The first task changes or passes acceptance. Preserve the original objective. |
| How do I develop and hand off work? | [Workflow](workflow.md) · [Contributor instructions](../AGENTS.md) | Working practices or mandatory constraints change. |
| What has actually been verified? | [Development log](records.md) | Record every handoff, defect, dispute and verification result. |
| How do we measure the value of the approach? | [Research and validation](research/validation.md) · [Examples](../acceptance/README.md) | Hypotheses, controls, tasks or measurement methods change. |
| What can users do today? | [README](../README.md) · [Changelog](../CHANGELOG.md) | Available behavior changes or a release ships. |

## Keep the two languages aligned

Maintain one primary record per topic in two languages. Pair each English `*.md` file with a Simplified Chinese `*_ZH.md` file. Link each pair in both directions and use same-language links to related documents. Update both versions together, including examples, status, commands and evidence. The root [AGENTS.md](../AGENTS.md) is the only active instruction file. Its [Chinese translation](../AGENTS_ZH.md) is for reference.

The project Page supports bilingual browsing, examples and discussion. Keep the details that can be verified against a specific code version in this repository.

The package lives in [src/stillonpar](../src/stillonpar/) with [packaging metadata](../pyproject.toml), [tests](../tests/) and a [wheel verifier](../tools/verify.py). The [Codex Skill](integrations.md) ships in the wheel. Check [upgrade behavior](implementation/upgrade.md) before replacing an installation.

## Research draft

The [methods paper](research/paper.md) defines the experimental units, error costs and candidate adjudication controls. Its empirical cutoff is explicit.

Read the [adjudication pilots](research/adjudication.md), the [predeclared holdout protocol](research/holdout.md) and the [results](research/results.md) together. The retained measurements and subsequent replays answer different questions.
