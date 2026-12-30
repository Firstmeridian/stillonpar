# StillOnPar

### Did Your Agent Regress?

StillOnPar is a tool for continuous evaluation and retrospective auditing of AI coding agents.

[简体中文](README_ZH.md) · [Audit](docs/usage.md) · [Probe](docs/probe.md) · [Review](docs/panel.md) · [Methods](docs/research/paper.md) · [Documentation](docs/index.md)

**0.1.0rc2 · Linux candidate · [PR #2](https://github.com/Firstmeridian/stillonpar/pull/2) merged into `main`**

A test passed. The agent edited the exporter again. A later commit fixed the bug. Which deliveries still need work?

- **Audit** links effective requirements, selected Codex turns, Git revisions and independent observations. It distinguishes the self-test T, delivery D and reviewed version N. Missing evidence stays visible.
- **Probe** repeats fixed tasks for a worker, initial reviewer or adjudicator. Compare matched first attempts and rescore saved answers. Look for a specific result to recheck. A small sample cannot identify a hidden model or rank a service.

## Install and try one audit

Use Linux, Python 3.11+ and Bash. A new clone also needs Git. The [WSL guide](docs/implementation/wsl.md) includes a one-command local check. Native WSL remains unverified.

Clone the default branch `main`. In an existing checkout skip the first two lines. If you extracted a Git archive into a writable directory, skip the first three. Record the commit ID to distinguish builds with the same version. Installation may fetch build tools. These examples need no account.

~~~bash
git clone https://github.com/Firstmeridian/stillonpar.git
cd stillonpar
git rev-parse HEAD
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
stillonpar --version
stillonpar audit --input acceptance/synthetic/evidence.json
~~~

The wheel installs the CLI and Skill without third-party runtime dependencies. The Python source distribution contains build inputs. Use a full checkout or Git archive for the examples and local documentation.

Expect one of each action below. Append `--format json` for clause-level evidence. Exit 0 means the command completed, including reports with failures.

| Case | D | N | Action |
|---|---|---|---|
| F01 | Fail | Fail | FIX · restore duplicate tags in order |
| F03 | Unknown | Pass | RECOVER · locate the missing delivery |
| F02 | Fail | Pass | NOT_REPRODUCED · retain the historical failure and add a regression check |
| F04 | Pass | Pass | PASS · accept the formatting change in this scope |

## Try a retrospective, a baseline and a dispute

Run in the same shell with system Git. The demo executes only its own synthetic exporter. The review demo uses fictional reviewers and writes its results under the new temporary directory.

~~~bash
work=$(mktemp -d)
python acceptance/demo.py "$work/demo" --language python
stillonpar audit --repo "$work/demo/repo" --index "$work/demo/codex/index.json" \
  --input "$work/demo/review.json" --since 2026-12-29 --until 2026-12-30 --timezone Asia/Taipei
for record in acceptance/probe/*.json; do
  stillonpar probe import --store "$work/trials" --input "$record"
done
stillonpar probe baseline --store "$work/trials" --period pilot01
stillonpar probe compare --store "$work/trials" --baseline pilot01 --current pilot02
python acceptance/panel_demo.py "$work/review" > "$work/review.json"
~~~

Compare the [terminal example](acceptance/example.txt). The audit leads with `catalog` and lists the unfinished `draft` separately. P03 reports an accurate block despite failing to deliver a count. The comparison lacks pilot02 and cannot establish a trend. The review keeps both a mistaken serious dismissal and its later correction.

To trace one case through the actual approval and review commands, run `python -I acceptance/linked/replay.py`. The [recorded exercise](acceptance/linked/README.md) uses four separate cloud conversations. Replay contacts no model. The external seat was a local substitute.

## Use your own evidence

1. [Select allowed files and approve a draft](docs/prepare.md). Choose a saved page index or supported rollout copy. Confirm withdrawals and version mappings. Never send a session or key with a bug report.
2. [Audit independent checks](docs/usage.md). Snapshots are opt-in. Missing D cannot be replaced by HEAD. An audit neither runs the target nor executes commands from transcripts.
3. [Run fixed tasks](docs/probe.md), [sample recent deliveries](docs/sampling.md) or [collect separate reviews](docs/panel.md). Keep private artifacts outside the checkout. The [Codex Skill](docs/integrations.md) uses the installed CLI. Live Codex and Copilot model calls are experimental, require explicit approval and may incur cost.

## Evidence and development

In the [first holdout](docs/research/results.md) all three methods found all three known current defects. StillOnPar took longer than the direct queries. [Staged adjudication](docs/research/adjudication.md) tied single review on two synthetic deliveries. These results support scoped checks and expose limits on stronger claims.

Read [AGENTS.md](AGENTS.md) and [the workflow](docs/workflow.md). Run `python3 tools/verify.py` with a Python-compatible pip 23+, setuptools 77+, wheel, Git, time zone data and Node.js. Follow the [setup guide](docs/implementation/wsl.md). The verifier accepts a read-only source tree and needs a writable temporary directory.

See [the candidate handoff](docs/handoff.md), [upgrades](docs/implementation/upgrade.md), [verification history](docs/records.md) and the [changelog](CHANGELOG.md). No PyPI upload, tag or official release has been made.

[Apache-2.0](LICENSE) · [Public fixture attribution](acceptance/holdout/README.md)
