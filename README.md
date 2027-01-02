# StillOnPar

### Did Your Agent Regress?

StillOnPar is a tool for continuous evaluation and retrospective auditing of AI coding agents.

[简体中文](README_ZH.md) · [Quickstart](#run-a-local-audit) · [Examples](docs/examples.md) · [Architecture](docs/architecture.md) · [Configuration](docs/configuration.md) · [Docs](docs/index.md)

**Linux candidate · 0.1.0rc3** is under review in [PR #4](https://github.com/Firstmeridian/stillonpar/pull/4). The instructions below use the candidate branch. Its base on `main` is [0.1.0rc2](https://github.com/Firstmeridian/stillonpar/commit/2207f08693554f1297b8aa446c8047422c365ae9). Neither version has been released.

An agent reports a passing test. A user says their export lost a tag. You try the export today and it works. **What did the user actually receive?**

![Synthetic case F02. The test checked only the version. The delivered export lost the second a. The current export keeps both.](docs/images/audit-f02.svg)

In [case F02](acceptance/synthetic/evidence.json), the agent tested the version number, then edited the exporter. The delivered code turned `["a", "a", "B"]` into `["a", "B"]`. A later revision fixed it. StillOnPar keeps the failure on record and recommends a regression test.

## One evidence core, two ways to use it

- **[Audit a delivery](docs/usage.md)** when you need to decide what to fix. Use [Prepare](docs/prepare.md) to select Codex turns, approve the requirements in force at handoff and identify the Git snapshots. Check the delivery **D** and the current revision **N** separately. A missing delivery stays unknown even if today's check passes.
- **[Probe a change](docs/probe.md)** when you suspect a decline. Give a worker the same task, a reviewer the same saved code, or an adjudicator the same disputed claims. Register the comparison before collecting results and lock the baseline before the next period. Keep the first attempt even if a retry succeeds.

Both modes use local evidence and versioned checks. You can run either on its own. A change in performance cannot tell you which model handled a request.

## Three review groups, four roles

For a disputed delivery, choose what the reviewers can see. Each starts with the same approved requirements and excerpts from the starting version **B** and delivery **D**.

![G1A also gets process notes. G1B and G2 review blind. G3 saves an independent reading before checking anonymous claims and counterevidence in the same session.](docs/images/review-groups.svg)

In the exporter example, **G1A** can see what the test covered. **G1B** and **G2** can spot the missing tag in the code without seeing the agent’s explanation. Only the **G2** packet may be shared externally, after separate approval.

**G3** records a first reading before seeing any reports. Once the initial reviews or absences are recorded, the operator checks the anonymous claims and counterevidence. **G3-check** returns to the same session for a decision on each claim. The [review record](docs/panel.md) keeps original findings, objections and corrections. Three reports of the same bug can become one confirmed issue and two duplicate links.

## Run a local audit

Start in an empty directory on Linux with Bash, Git and Python 3.11+ with `venv`. Stop if any command fails. Cloning and installing build tools may need network access. The CLI has no third-party runtime dependencies. This example needs no account, model or personal history.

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

Check for `0.1.0rc3` and four cases. Exit code 0 means the audit ran successfully. Read the action at the start of each result to decide what needs attention.

| Case | Delivered D | Current N | Action | Next step |
|---|---|---|---|---|
| F01 | FAIL | FAIL | `FIX` | Restore duplicate tags in order. |
| F03 | UNKNOWN | PASS | `RECOVER` | Find the missing delivery or confirm its mapping. |
| F02 | FAIL | PASS | `NOT_REPRODUCED` | Add a test for the original failure. |
| F04 | PASS | PASS | `PASS` | Accept the formatting change within the checked scope. |

### Open the report offline

In the same shell, save a bilingual summary. Open the printed path in a browser, filter by `NOT_REPRODUCED` and expand the result. The HTML uses aliases by default. Keep reports private and retain the original inputs and JSON for verification.

~~~bash
work=$(mktemp -d)
stillonpar audit --input acceptance/synthetic/evidence.json --format html > "$work/audit.html"
printf '%s\n' "$work/audit.html"
~~~

### Try the review and the probes

- **[Replay the four reviews](acceptance/linked/README.md)** with `python -I -B acceptance/linked/replay.py` in the same shell. The replay checks saved responses. A local session filled the external seat.
- **[Compare two periods](docs/examples.md)** with the bundled trials. The second period, `pilot02`, is empty. Expect `INSUFFICIENT`. A missing attempt tells you nothing about the agent’s ability.
- **[Use your own evidence](docs/getting-started.md)** with the CLI or the [Codex Skill](docs/integrations.md). Store approved copies outside the project. Audit reads the selected inputs without running the project or replaying transcript commands.

## What the trials show

All three methods found the same three current issues in the [public comparison](docs/research/results.md). Direct queries were faster. The [two small adjudication studies](docs/research/adjudication.md) found no accuracy advantage over a single review. Human time savings, native WSL use and independent live providers still need field evidence.

If a later request seems to contradict an earlier answer, [check the timeline](docs/decisions/0003-cutoff.md) before acting. A conflicting clock can leave a requirement pending. A [field summary](docs/prepare.md) can have consistent counts even when the underlying observations are wrong. See the [review and fixes](docs/records.md#independent-rc3-review) and [methods paper](docs/research/paper.md).

[Contributing](AGENTS.md) · [Verification](docs/workflow.md) · [WSL](docs/implementation/wsl.md) · [Upgrades](docs/implementation/upgrade.md) · [Handoff](docs/handoff.md) · [Changelog](CHANGELOG.md) · [Fixture credits](acceptance/holdout/README.md) · [Apache-2.0](LICENSE)
