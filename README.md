# StillOnPar

### Did Your Agent Regress?

StillOnPar is a tool for continuous evaluation and retrospective auditing of AI coding agents.

[简体中文](README_ZH.md) · [First run](docs/getting-started.md) · [Examples](docs/examples.md) · [Configuration](docs/configuration.md) · [Architecture](docs/architecture.md) · [Docs](docs/index.md)

**0.1.0rc3 · Evidence Reliability & Field Validation**
[PR #4](https://github.com/Firstmeridian/stillonpar/pull/4) tracks the Linux candidate on `dev/rc3-evidence-reliability`. The starting point on `main` is [0.1.0rc2 at 2207f08](https://github.com/Firstmeridian/stillonpar/commit/2207f08693554f1297b8aa446c8047422c365ae9). Unreleased.

An agent says the tests passed. The exporter still drops a duplicate tag. Which version did it test? Did the delivery fail? Does it still fail today?

- **[Audit](docs/usage.md)** connects a requirement to the approved conversation, test, delivery and current observations. It can also compare a small transcribed contract offline.
- **[Probe](docs/probe.md)** repeats one fixed task for a worker, reviewer or adjudicator. Register comparisons in advance. Recheck a specific change without inferring a hidden model identity.
- **[Three review groups](docs/panel.md)** let you examine a disputed delivery. G1A checks the process. G1B and G2 independently inspect the same approved delivery without prior opinions. G3 records a first reading before checking anonymous claims and counterevidence. You can trace an objection through every correction. Each mode also works without a panel.

## Get a local report

Use a new directory, Linux, Bash, Git and Python 3.11+ with venv. Stop on a failed command. Cloning and installing build tools may need a network connection. The CLI has no third-party runtime dependencies. This example needs no account, personal history or model.

~~~bash
git clone https://github.com/Firstmeridian/stillonpar.git
cd stillonpar
git switch dev/rc3-evidence-reliability
git rev-parse HEAD
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
stillonpar --version
stillonpar audit --input acceptance/synthetic/evidence.json
~~~

You should see `0.1.0rc3` and four cases. `FIX` points to a current failure. `RECOVER` calls for missing evidence. `NOT_REPRODUCED` preserves a historical failure after a passing recheck. `PASS` covers the tested scope. Exit 0 means the report ran.

~~~bash
work=$(mktemp -d)
stillonpar audit --input acceptance/synthetic/evidence.json --format html > "$work/audit.html"
printf '%s\n' "$work/audit.html"
~~~

Open the printed file in a browser. Filter by action, expand a case and compare D with N. The file works offline and uses local aliases by default. Treat all reports as private. Use a checkout for the examples. The wheel contains the CLI and bilingual [Codex Skill](docs/integrations.md).

## Pick a task

| Goal | Start here |
|---|---|
| Inspect an existing delivery | [Choose sessions, approve clauses and import observations](docs/prepare.md) |
| Follow a disagreement through G3 | [Replay a case](acceptance/linked/README.md) · [Review protocol](docs/panel.md) |
| Track changes or subsequent corrections | [Fixed trials](docs/probe.md) · [Sample recent work](docs/sampling.md) |
| Verify a build | [WSL and Linux](docs/implementation/wsl.md) · [Upgrade](docs/implementation/upgrade.md) · [Handoff](docs/handoff.md) |

Keep evidence outside the target repository. Audit never runs transcript commands or the target. Live Codex and Copilot adapters are experimental. Only an explicitly approved G2 packet is eligible for external review. True WSL use, human time savings and live provider accuracy remain unverified.

## What have we learned?

All three methods found the three known current issues in the [public holdout](docs/research/results.md). Direct queries were faster. The small [adjudication exercises](docs/research/adjudication.md) found no accuracy advantage over a single review. The [paper](docs/research/paper.md) separates observed results from proposals.

For development, read [AGENTS.md](AGENTS.md) and [the workflow](docs/workflow.md). Run `python3 tools/verify.py` with compatible pip 23+, setuptools 77+, wheel, Git, time zone data and Node.js. See [verification history](docs/records.md), [changes](CHANGELOG.md), [license](LICENSE) and [fixture attribution](acceptance/holdout/README.md).
