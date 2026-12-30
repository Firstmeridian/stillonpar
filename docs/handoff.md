# StillOnPar 0.1.0rc2 · Candidate handoff

[简体中文](handoff_ZH.md) · [Run it](../README.md) · [Full record](records.md) · [Page update](page.md) · [PR #2](https://github.com/Firstmeridian/stillonpar/pull/2)

**Status · 2026-12-30 UTC**  The candidate is on `main` for supervised Linux offline audits and repeatable exercises. Live model adapters remain experimental. A stable release, provider comparison and automatic reassignment of past work are premature.

## Identify the build

The starting point was `f75057c615e389b98d41b676ebb3e8369d0db0e3`. [PR #1](https://github.com/Firstmeridian/stillonpar/pull/1) merged the corrected audit. [PR #2](https://github.com/Firstmeridian/stillonpar/pull/2) merged the candidate as [`c45f737`](https://github.com/Firstmeridian/stillonpar/commit/c45f7376c60c4623bb2fe381b0f19bb21753e17a). All five Linux jobs passed on both the [PR head](https://github.com/Firstmeridian/stillonpar/actions/runs/52784973867) and [merge commit](https://github.com/Firstmeridian/stillonpar/actions/runs/52791507274). A fresh checkout of that merge passed 444 tests, 34 document pair checks, four isolated audits and both replays.

The read-only fixture and Skill packaging fixes keep version `0.1.0rc2`. The table identifies the corrected package source, tests and build inputs. Record `git rev-parse HEAD` and bind new results to the actual checkout. See the [verification history](records.md).

| Object after the fixes | ID |
|---|---|
| Package source tree | `3c613026342ef92643922c7d368d3e7a8ce7e7d0` |
| Test tree | `da82a7938890ef1313b314a19ce59700543f681b` |
| [Build input digest](implementation/upgrade.md) | `85ab8db467db004cd891d459db84e76c558a261b419ed2728409ca4dc44b0707` |

## Review by task

| Scope | Implemented and observed | Remaining limit |
|---|---|---|
| S00 · T01–T04 | Clean 60-test baseline, 16 pairs and four isolated cases. New failures in number precision, Git state, cutoffs and attribution. The corrected branch passed 72 tests before merge. [Failures and fixes](records.md) | A lost uncommitted delivery remains unknown. Old snapshots cannot prove an unrecorded index state. |
| S01 | [CI](../.github/workflows/) on Linux with Python 3.11–3.15, Node 24, real Git, time zone check, clean installation, offline wheel tests and source archive rebuild | Tool setup can download dependencies. No claim of system-wide network isolation. |
| S02 | [Prepare](prepare.md) selected sessions, withdrawals, manual approval, Git corrections and observations. Local Codex App Server 0.172.0-alpha.2 over synthetic data. Three Linux tasks took 23 calls, with one missing mapping in six and two draft corrections | No approved private history, measured human savings or native WSL trial. Item pagination was unavailable on the tested legacy data. |
| T05 | [Probe](probe.md) covers all nine task/role combinations, first attempts, retries, regrading and matched windows. [Recent-work sampling](sampling.md) separates alarms and controls. Real client with local synthetic responses exercised resume and receipt rejection | Live CLI completion failed or timed out. No inference of a service-wide regression. Longitudinal predictive value remains unknown. |
| T06 | [Four roles](panel.md), [linked review](../acceptance/linked/README.md), manual and API boundary, [Skill](integrations.md) installation and local discovery. Original opinions, coverage, dissent and corrections survive the replay | Real independent G2 and live Copilot completion unverified. Shared host permissions. Packet separation cannot establish model or tool independence. |
| R01 | [Bilingual paper](research/paper.md) and [pilot](research/adjudication.md). Five known claims per model arm were resolved correctly, one remained unknown. Three resolved programmatically. No observed advantage for staging | Two synthetic deliveries. Incomplete metering. The 30-family comparison, causal conclusions and four inaccessible original links remain open. |
| T07 | [Public holdout](research/results.md), [raw inputs](research/query.md), three upgrade paths, nine installs and 25 writer/reader pairs. Corrected X yielded three true hits in the top five for each method. No speed improvement | No human comparison. ListCove had four static passes and two unknowns at both revisions. Runtime, export and backup are unverified. |

## Reproduce and resume

Use a clean, full checkout with the historical commits. In an empty virtual environment, install prerequisites while connected. The verification itself uses bundled inputs. See [WSL setup](implementation/wsl.md) for Git, Node and system prerequisites.

```bash
git status --short --branch
git rev-parse HEAD HEAD:src HEAD:tests
work="$(mktemp -d)"
python3 -m venv "$work/verify"
source "$work/verify/bin/activate"
python -m pip install --upgrade 'pip>=23' 'setuptools>=77' wheel build tzdata
export PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1
python tools/verify.py
python -I tools/upgrade_trial.py
python -m pip install --no-build-isolation --no-deps .
python -m pip check
stillonpar audit --input acceptance/synthetic/evidence.json
python -I acceptance/linked/replay.py
python -I tools/verify_studies.py
python -I tools/wsl_trial.py
```

Use an isolated checkout or keep the virtual environment outside the project. The audit should show one each of FIX, RECOVER, NOT_REPRODUCED and PASS. The separate command `python -I tools/verify_studies.py --check-metering acceptance/adjudication` should exit **1** with eligible false. An incomplete pilot must remain ineligible. The [upgrade guide](implementation/upgrade.md) includes the cross-version exchange. The [independent goal](implementation/goal.md) covers both language demos.

### What to do with a failed check

Keep the revision, tool versions, smallest safe reproduction, expected and observed decisions. Run the relevant tests against the installed candidate. Fix demonstrable issues and rerun the full gate before replacing evidence. An immutable evaluation frame must be scored under its original rules. Use a dated supplement for a corrected input or additional endpoint.

Keep originals in private storage. Before an upgrade, back up stores and retain the old environment. Use disposable copies for compatibility checks. To roll back, reactivate the earlier environment with its original copies. Preserve newer events separately. Do not force an earlier reader to open newer records, overwrite a customized Skill, execute transcript commands or roll back the project under audit.

### Next evidence worth collecting

1. On an authorized WSL host, run the [local exercise](prepare.md) on preselected copies. Review the aggregate before returning it. Leave private messages, source files, paths and credentials on that host.
2. On separate, approved accounts and hosts, verify live Codex and Copilot completion, session continuity, permissions, tool availability and actual cost. Recheck discovery on each client version. Keep simulations labeled.
3. Repeat the fixed-budget comparison with independent human operators, sealed references and new project families. Include no-hit batches and unflagged samples. Without a demonstrated benefit, keep automation limited to reproducible checks and manual escalation.

No PyPI upload, release tag or formal release is part of the candidate.
