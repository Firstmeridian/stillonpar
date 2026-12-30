# StillOnPar · Did Your Agent Regress?

[简体中文](page_ZH.md) · [Project Page](https://chatgpt.com/space/page_76b8517fa3c48191b135264d9f16df7d)

## Linux candidate 0.1.0rc2 · 2026-12-30 UTC

A version test passes. The exporter then drops repeated tags. The current checkout works again. Which delivery failed, what needs fixing today, and which evidence is still missing?

[StillOnPar](https://github.com/Firstmeridian/stillonpar/tree/main) is a tool for continuous evaluation and retrospective auditing of AI coding agents. [PR #1](https://github.com/Firstmeridian/stillonpar/pull/1) merged the corrected audit. [PR #2](https://github.com/Firstmeridian/stillonpar/pull/2) merged the installable candidate, Skill, research draft and reproducible checks into [`main`](https://github.com/Firstmeridian/stillonpar/commit/c45f7376c60c4623bb2fe381b0f19bb21753e17a). Use it for supervised offline trials. No formal release or PyPI upload has been made.

- [Audit](https://github.com/Firstmeridian/stillonpar/blob/main/docs/prepare.md) follows approved instructions across selected sessions. Keep the test commit, delivery and current result separate.
- [Probe](https://github.com/Firstmeridian/stillonpar/blob/main/docs/probe.md) repeats a fixed worker, reviewer or adjudicator task. Regrade the same saved answers before attributing a difference. Missing or mixed observations can rule out a comparison.
- [Review](https://github.com/Firstmeridian/stillonpar/blob/main/acceptance/linked/README.md) uses internal process evidence, a blind reading, an external seat and independent adjudication. Disputes and reversals stay visible.

### Try a local example

Use a fresh Linux shell with Python 3.11+ and Git. These examples need no account or personal history.

```bash
git clone https://github.com/Firstmeridian/stillonpar.git
cd stillonpar
git rev-parse HEAD
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
stillonpar --version
stillonpar audit --input acceptance/synthetic/evidence.json
python -I acceptance/linked/replay.py
```

### What the evidence supports

[Public checks](https://github.com/Firstmeridian/stillonpar/blob/main/docs/research/results.md) found the same three known current issues with three methods. Direct checks were faster. The [methods paper](https://github.com/Firstmeridian/stillonpar/blob/main/docs/research/paper.md) reports a tie between staged and single review in a small synthetic pilot. No proof of a model change, human time savings or added accuracy. Live Codex and Copilot completions, true external independence, real WSL use and authorized historical field trials remain open.

[Verification and limits](https://github.com/Firstmeridian/stillonpar/blob/main/docs/handoff.md) · [GitHub Actions](https://github.com/Firstmeridian/stillonpar/actions) · [Codex Skill](https://github.com/Firstmeridian/stillonpar/blob/main/docs/integrations.md)

For feedback, use the [local trial guide](https://github.com/Firstmeridian/stillonpar/blob/main/docs/implementation/wsl.md). Review the aggregate before sharing. Keep original sessions, private code, credentials, paths and snapshots local.
