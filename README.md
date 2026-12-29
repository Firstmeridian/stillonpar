# StillOnPar

### Did Your Agent Regress?

StillOnPar is a tool for continuous evaluation and retrospective auditing of AI coding agents.

[简体中文](README_ZH.md) · [Prepare](docs/prepare.md) · [Usage](docs/usage.md) · [Review](docs/panel.md) · [Development](docs/index.md) · [WSL](docs/implementation/wsl.md) · [Changes](CHANGELOG.md)

**Offline audit preview · 0.1.0.dev0 · Unreleased**

A test passed. The agent edited the exporter again. A later commit fixed the bug. Which deliveries still need work?

StillOnPar links approved requirements, saved Codex turns, Git revisions and independently collected observations. It compares the delivered version **D** and the reviewed version **N** separately. It never treats an earlier test **T** or today's checkout as proof of a missing delivery.

## Try it in a checkout

Use Linux or WSL with Python 3.11+ and venv. Installation may download build tooling. The CLI has no third-party runtime dependencies. The first example needs only a local JSON file.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
stillonpar audit --input acceptance/synthetic/evidence.json
```

For the full exercise, use a system Git installation. This driver creates a new temporary repository and runs only its own synthetic exporter code. The auditor reads supplied evidence without running the project, replaying commands, scanning private history or calling a model.

```bash
work="$(mktemp -d)"
python acceptance/demo.py "$work/example" --language python
cd "$work/example"
stillonpar history --index codex/index.json --links review.json
stillonpar versions --repo repo --input review.json
stillonpar audit --repo repo --index codex/index.json --input review.json \
  --since 2026-12-29 --until 2026-12-30 --timezone Asia/Taipei
cd -
```

| Example | D | N | Suggested action |
|---|---|---|---|
| catalog | Fail | Fail | Restore duplicate tags and preserve their order |
| inventory | Unknown | Pass | Recover the uncommitted delivery |
| draft | Not delivered | Not applicable | Review unfinished work separately |
| archive | Fail | Pass | Retain a regression check for the historical defect |
| newsletter | Pass | Pass | Accept the equivalent formatting within this example |

See [actual terminal output](acceptance/example.txt). Append `--format json` to inspect individual checks, evidence gaps and mapping corrections. Use `stillonpar snapshot --repo . --file README.md` for a read-only preview of selected uncommitted state.

## What can I conclude?

The first four milestones support offline, explicitly prepared evidence. The [usage guide](docs/usage.md) explains the saved page format, human-approved rules, version mapping, and supported checks. A missing observation cannot prove a defect. A correct example cannot establish overall reliability.

Use [fixed probes](docs/probe.md) to replay the five synthetic task responses and compare matched trials. The Codex CLI adapter is experimental. No service-wide estimate or backend identification is provided.

## Contributing

Read [AGENTS.md](AGENTS.md) and [the workflow](docs/workflow.md). Run `python3 tools/verify.py` with pip 23+, setuptools 77+, wheel, Git, IANA time zone data and Node.js. The verifier builds and installs a clean local wheel, then runs the suite against it. Update both languages with each change. Never commit personal exports.

[Apache-2.0](LICENSE)
