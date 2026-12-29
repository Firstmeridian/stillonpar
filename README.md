# StillOnPar

### Did Your Agent Regress?

StillOnPar is a tool for continuous evaluation and retrospective auditing of AI coding agents.

[简体中文](README_ZH.md) · [Documentation](docs/index.md) · [WSL setup](docs/implementation/wsl.md) · [Development plan](docs/implementation/plan.md)

**Development status · 2026-12-30**

T01 generates offline reports from annotated evidence. Codex is the first target. Unreleased.

```sh
python3 -m pip install .
stillonpar audit --input acceptance/synthetic/evidence.json
stillonpar history --index acceptance/synthetic/codex/index.json
stillonpar snapshot --repo . --file README.md
```

## Which work should you revisit?

Suppose a test passed, the agent edited the code again, and a later commit fixed a bug. Today's passing test cannot tell you what was delivered. StillOnPar aims to answer three questions.

- **Past deliveries.** Which requirements were active at delivery? Which defects still reproduce, which are already fixed for this input, and where is evidence missing?
- **Changes over time.** How does the agent perform on the same task under comparable conditions? Keep first attempts and retries separate.
- **Reviewer reliability.** Can independent checks reproduce a finding? What did reviewers miss in work that drew no alerts?

One reproducible defect can justify a fix. A broader trend needs a comparable baseline. Behavior alone cannot identify a hidden model or a routing change.

## Run the offline example

From the repository root on Linux or WSL, with Python 3.9+ and Git 2.28+, run

```sh
python3 acceptance/check_example.py
```

The four synthetic deliveries all passed a narrow version check before delivery. An independent check also compares the order, case and multiplicity of tags.

| Case | Delivered | Current | Next action |
|---|---|---|---|
| F01 | Fail | Fail | Fix the reproducible defect |
| F02 | Fail | Pass | Keep the regression test and the historical failure |
| F03 | Unknown | Pass | Recover evidence of the delivery |
| F04 | Pass | Pass | Accept equivalent JSON formatting |

The [fixture check](acceptance/README.md) tests only the synthetic material. It reads no personal history and calls no model.

## Development

Use Python 3.11+ for development. Follow the [WSL guide](docs/implementation/wsl.md) and [T01–T04 goal](docs/implementation/goal.md). Read the [contributor instructions](AGENTS.md) and [workflow](docs/workflow.md). Update English and Simplified Chinese documentation together. Keep real sessions out of the repository.

## License

Apache-2.0. The [repository license](https://github.com/Firstmeridian/stillonpar/blob/main/LICENSE) applies.
