# StillOnPar

### Did Your Agent Regress?

StillOnPar is a tool for continuous evaluation and retrospective auditing of AI coding agents.

[简体中文](README_ZH.md) · [Quickstart](#run-a-local-audit) · [Three review groups](#three-review-groups-four-roles) · [Fixed trials](#do-more-alerts-mean-your-agent-got-worse) · [Methods paper](docs/research/paper.md) · [Docs](docs/index.md)

**Linux · Python 3.11+**　[0.1.0rc3](https://github.com/Firstmeridian/stillonpar/pull/4) is under review. `main` still carries [0.1.0rc2](https://github.com/Firstmeridian/stillonpar/commit/2207f08693554f1297b8aa446c8047422c365ae9). Neither version has been released.

An agent says the test passed. A user says their export lost a tag. You try it today and it works. **What did the user actually receive?**

In [synthetic case F02](acceptance/synthetic/evidence.json), the user first asked to remove duplicates, then withdrew that request. The export now had to preserve order, duplicates and case. The agent tested only the version number, then edited the exporter again.

![Four revisions of F02. The self-test checked the version. The delivery lost the second a. The current revision keeps both.](docs/images/audit-f02.svg)

The delivered code turned `["a", "a", "B"]` into `["a", "B"]`. Someone fixed it later. **Add a regression test for duplicate tags.** The original delivery still counts as a failure.

## One evidence core, two modes

| What do you need to know? | Where to start |
|---|---|
| Which of last week's deliveries still need a fix? | **[Audit](docs/usage.md)** checks the delivery **D** and current revision **N** separately against the requirements in force at handoff. You can start without a baseline. |
| Did performance on the same work change this week? | **[Probe](docs/probe.md)** holds a task, a code sample or a set of disputed claims constant to compare the same role over time. |

Both modes use the same [evidence and versioning rules](docs/architecture.md). Run either on its own. For disputed deliveries, bring in [three review groups](#three-review-groups-four-roles). A single failure cannot establish a trend, and a trend cannot identify the model behind a request.

## Run a local audit

Start with **A** in the diagram. The repository includes four ready-to-use cases. You need no account, model or personal session history.

![Route A reads evidence.json directly. Route B uses selected Codex records and Git revisions, approved checks and independent results. Both yield terminal, JSON or HTML reports.](docs/images/audit-flow.svg)

Start in a new directory on Linux with Bash, Git and Python 3.11+ with `venv`. Cloning and installing build tools may require a network connection. The CLI has no third-party runtime dependencies. Stop if a command fails. Earlier builds also report `0.1.0rc3`, so use a fresh environment and record the commit.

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

Check for `0.1.0rc3`. Exit code 0 means the audit ran successfully. Read the action at the start of each result to see what needs attention.

| Case | HTML ID | Delivery D | Current N | Action | Next step |
|---|---|---|---|---|---|
| F01 | 01 | FAIL | FAIL | `FIX` | Restore duplicate tags in order. |
| F03 | 02 | UNKNOWN | PASS | `RECOVER` | Find the missing snapshot or confirm the mapping. |
| F02 | 03 | FAIL | PASS | `NOT_REPRODUCED` | Keep the failure on record and add a regression test. |
| F04 | 04 | PASS | PASS | `PASS` | Accept the formatting change within the checked scope. |

### Find F02 in the offline report

In the same shell, save the JSON and a bilingual HTML summary. Open the printed file in your browser, filter by `NOT_REPRODUCED` and expand the result.

~~~bash
umask 077
work=$(mktemp -d)
stillonpar audit --input acceptance/synthetic/evidence.json --format json > "$work/audit.json"
stillonpar audit --input acceptance/synthetic/evidence.json --format html > "$work/audit.html"
printf '%s\n' "$work/audit.html"
~~~

**Why Case 03?** By default, HTML assigns local aliases in JSON result order. F02 comes third in this run. With the deduplication rule R2 withdrawn, the second active check C2 corresponds to R3. The version field passed both times. Only the tag sequence failed at delivery.

![In this report R1 maps to C1 and passes twice. R3 maps to C2 and fails at D but passes at N.](docs/images/report-f02.svg)

### Bring your own records

Follow **B**. Use [Prepare](docs/prepare.md) to select approved copies of Codex records, verify the requirements and Git revisions, then import independent observations. An input-only `history.jsonl` is insufficient. If D is missing, a passing check today leaves the original result unknown.

Audit reads the selected evidence without running the target project or replaying transcript commands. Keep the inputs, JSON and reports in a private directory outside the repository. [First audit](docs/getting-started.md) · [Examples](docs/examples.md) · [Configuration](docs/configuration.md) · [Codex Skill](docs/integrations.md)

## Three review groups, four roles

If three people report a missing tag, how many bugs do you have? Give four reviewers the same approved requirements and code excerpts from the starting revision **B** and delivery **D**. Each reads the material independently.

![G1A also gets process notes. G1B and G2 review blind. G3 saves an independent reading before checking anonymous claims and counterevidence in the same session.](docs/images/review-groups.svg)

**G1A** can check what the test actually covered. **G1B** and **G2** each inspect the export logic without the agent's explanation. Only the **G2** packet may leave the local workspace, after separate approval.

**G3** records a first reading. Once the initial reviews or absences are recorded, the operator checks the anonymous claims and counterevidence. **G3-check** returns to the same session for a decision on each claim. The [review record](docs/panel.md) keeps the original findings, objections and corrections.

[Replay a linked review](acceptance/linked/README.md) from the same shell. The script runs its own synthetic exporter and checks saved responses without contacting reviewers.

~~~bash
python -I -B acceptance/linked/replay.py
~~~

Three reports describe one defect. The adjudicator confirms one and links two duplicates. G3's own first finding remains open separately. A local session filled the external role in this exercise. Independence across providers remains unverified.

## Do more alerts mean your agent got worse?

Consider the hypothetical example in §4.1 of the [methods paper, draft v1.5](docs/research/paper.md). In each period, 20 of 100 deliveries have a defect and the reviewer catches 16. If the false positive rate on the other 80 rises from 5% to 15%, alerts jump from 20 to 28.

![Hypothetical example. Both periods have 16 true alerts. False alerts rise from 4 to 12 while the defect count stays constant.](docs/images/reviewer-drift.svg)

To separate these effects, give a worker the same task, a reviewer the same code, or an adjudicator the same disputed claims. Also [sample flagged and unflagged deliveries](docs/sampling.md) from the current period. Old examples can miss new failure patterns.

For a [prospective comparison](docs/probe.md), register before collection, lock the baseline before the second period and retain first attempts. The [bundled exercise](docs/examples.md) deliberately leaves `pilot02` empty. Expect `INSUFFICIENT`. Missing attempts do not count as failures.

### What have the trials shown?

- **Shared inputs can mislead everyone.** A [retrieval error](docs/research/query.md) applied Rails rules to an OCaml path. All three methods raised the same false alarm. Verify the commit, path and file contents together.
- **The benefit of G3 remains open.** In [two synthetic pilots](docs/research/adjudication.md), staged adjudication and single review tied on known claims at 5/5 and 9/9. Each left one claim unresolved per pilot. Excluding a transcription error in the second pilot leaves only five false claims, so that subset cannot measure dismissal of real issues.
- **Runtime and human effort are separate questions.** All three methods found three current issues in the [public comparison](docs/research/results.md). Direct queries were faster. Native WSL use and human time savings still need field evidence.

[Full paper](docs/research/paper.md) · [Study design](docs/research/validation.md) · [RC3 findings and fixes](docs/records.md#rc3-evidence-fixes)

## Contributing

[Contributing](AGENTS.md) · [Verification](docs/workflow.md) · [WSL](docs/implementation/wsl.md) · [Upgrades](docs/implementation/upgrade.md) · [Handoff](docs/handoff.md)

[Changelog](CHANGELOG.md) · [Fixture credits](acceptance/holdout/README.md) · [Apache-2.0](LICENSE)
