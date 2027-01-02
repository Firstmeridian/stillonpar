# StillOnPar 0.1.0rc3 · Candidate handoff

[简体中文](handoff_ZH.md) · [Install](../README.md) · [Log](records.md) · [Page draft](page.md) · [Acceptance gates](implementation/plan.md)

**Evidence Reliability & Field Validation** · `dev/rc3-evidence-reliability` starts from `main` at [0.1.0rc2 · 2207f08](https://github.com/Firstmeridian/stillonpar/commit/2207f08693554f1297b8aa446c8047422c365ae9). See the [archived RC2 handoff](https://github.com/Firstmeridian/stillonpar/blob/2207f08693554f1297b8aa446c8047422c365ae9/docs/handoff.md). Review [PR #4](https://github.com/Firstmeridian/stillonpar/pull/4) and check the tested head in its verification report. No merge, PyPI upload, release or tag is authorized for RC3.

**Final review · 2027-01-02** · This branch includes the bilingual guide and all four figures from [PR #5](https://github.com/Firstmeridian/stillonpar/pull/5) at `d47c495`. The [original cases](records.md#independent-rc3-review) and [corrections](records.md#rc3-evidence-fixes) are recorded separately. Runtime and tests through `e39d975` use Git trees `4f656e7cbda6a0a669ab9f1776e9c18c4f2f9f69` (`src`) and `4d44b87efca432b7592544b363d15ba062008ca4` (`tests`). Check the final documentation-inclusive SHA, wheel hash and six Actions jobs on PR #4. [Reinstall](implementation/upgrade.md) if you already tested a build with the same version.

## What to verify

| Work | Reproduction | What the result covers |
|---|---|---|
| 01, 10 | [Installed wheel, sdist, read-only source](workflow.md) and [upgrades](implementation/upgrade.md) | Linux CLI, both Skill files, original grades, four older builds and legacy review ledgers. Retain a copy before appending new events. |
| 02 | [Cutoff decision](decisions/0003-cutoff.md) and [audit](usage.md) | An approved clause at 1.5 s, reply at 5 s and handoff at 6 s survive withdrawal at 8 s. Unknown order cannot prove waiver. D and N need their own checks. |
| 03 | [Comparison decision](decisions/0004-comparison.md), [probe](probe.md) and [sampling](sampling.md) | Late baseline selection remains descriptive. Register the design and freeze separately. Inspect first attempts, grading and confirmation before linking signals to handoffs. |
| 04, 06 | [Panel](panel.md) and [linked replay](../acceptance/linked/README.md) | Read an owner-only 0400 ledger in a 0500 directory. Preserve dissent and provisional outcomes. Separate sessions do not prove independent permissions, providers or tools. |
| 05, 06 | [Prepare](prepare.md), [WSL](implementation/wsl.md) and [clients](integrations.md) | Selected files only. Test versions and discovery with synthetic history. Separate real client behavior from simulated model responses. |
| 07, 08 | [Reader path](getting-started.md), [diagrams](architecture.md), [examples](examples.md) and [report options](configuration.md) | Bilingual offline HTML summarizes the same CLI decisions. Keep the original JSON and inputs for verification. |
| 09 | [Paper](research/paper.md), [public results](research/results.md), [adjudication](research/adjudication.md) and [references](research/validation.md) | Replays retain the negative and tied results. A fictional follow-up control cannot establish field prediction. |

## Reproduce and resume

Use the [README branch selection](../README.md) in a fresh, full checkout with the historical commits. Before editing, record the exact commit and tree IDs. Use a writable disposable checkout for this sequence. Only provisioning needs a package index. System Git, Node.js and time zone data are required. Browser checks and the read-only source run are separate [workflow steps](workflow.md).

~~~bash
git status --short --branch
git rev-parse HEAD HEAD:src HEAD:tests
work="$(mktemp -d)"
python3 -m venv "$work/verify"
source "$work/verify/bin/activate"
python -m pip install --upgrade 'pip>=23' 'setuptools>=77' wheel build tzdata
export PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1
python -I -B tools/verify.py
python -I -B tools/upgrade_trial.py
python -m pip install --no-build-isolation --no-deps .
python -m pip check
stillonpar audit --input acceptance/synthetic/evidence.json
python -I -B acceptance/linked/replay.py
python -I -B tools/verify_studies.py
python -I -B tools/rework_trial.py
python -I -B tools/wsl_trial.py --installed > "$work/field.json"
python -I -B tools/wsl_trial.py --check "$work/field.json"
~~~

Expect one each of FIX, RECOVER, NOT_REPRODUCED and PASS. For each of `acceptance/adjudication` and `acceptance/rc3-adjudication` run `python -I tools/verify_studies.py --check-metering DIRECTORY` separately. The expected status is **1**, with eligibility false. No comparison has a fully metered budget. Check the [verification log](records.md) for tested revisions. A later code or data change requires another run.

### Preserve the evidence

Keep the first failing input and the smallest safe reproduction. Record versions, expected and observed decisions. Use disposable copies to test changes. Retain historical protocols, scoring versions and the original environment for rollback. A newer ledger can contain events older readers cannot open. Do not overwrite a customized Skill, execute transcript commands or roll back the project being audited.

### Outstanding evidence

- Run the [local WSL goal](implementation/goal.md) and compare approved histories with equally scoped independent human checks. Review only the aggregate for an authorized return.
- Verify actual model behavior, billing and tool isolation only on approved hosts and accounts. Keep internal material private. Genuine independent G2 and same-session live follow-up require additional evidence.
- Keep [ListCove](research/results.md) dynamic behavior open pending authorization. Collect independent project families, no-hit batches, unflagged examples and complete follow-up. Existing evidence supports supervised offline trials. A stable release needs a separate decision.
