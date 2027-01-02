# Development workflow

[简体中文](workflow_ZH.md) · [Document map](index.md) · [Development log](records.md)

## Independently verify a candidate

Use the checkout for the milestone in [the handoff](handoff.md). Follow [AGENTS.md](../AGENTS.md) and the [acceptance plan](implementation/plan.md). The [WSL guide](implementation/wsl.md) covers a clean environment. Run `python3 tools/verify.py` after each change.

The verifier checks the documents and fixtures, builds a fresh wheel and tests it outside the source tree with standard-library `unittest`. It uses system Git for temporary repositories and Node.js for JavaScript examples. Use the [usage guide](usage.md) and [sample report](../acceptance/example.txt) for manual inspection.

| Task | What to verify |
|---|---|
| T01 · Offline audit | Check all four cases and variants, including malformed input, against the installed CLI. Compare JSON and terminal output. |
| T02 · Codex import | Test synthetic exports with complete, truncated, unknown, archived and duplicate records. Check the order of tests and edits across days and sessions. |
| T03 · Git reconstruction | Check exact commits, ranges and opt-in snapshots in temporary repositories. Keep missing deliveries unknown, retain corrections and verify that the source working tree and index are unchanged. |
| T04 · Historical review | Run the Python and JavaScript demos. Compare actions for active and withdrawn requirements, edits after tests, later fixes, missing evidence and undelivered work. |
| S01 · CI | Check Python 3.11–3.15 jobs for the current PR head. Inspect both distribution checks, including installed CLI and paired documentation. |
| S02 · Preparation | [Select sources](prepare.md), correct an intentional mismatch and verify missing and late evidence stays visible. Record real and simulated settings separately. |
| T05 · Repeat and sample | [Probe](probe.md) all roles. Replay originals, retries and regrades. [Check follow-up](sampling.md) before and after the outcome horizon. |
| T06 · Independent reviews | [Preview packets](panel.md), separate the roles and append a reversal. Test [Skill and adapter](integrations.md) separately. |
| R01 · Research | Recheck [cited sources](research/validation.md) and [the four-arm pilot](research/adjudication.md). Keep unexecuted parts of the study explicit. |
| T07 · Holdout and release | Repeat [upgrades](implementation/upgrade.md) with full local history. Recheck [study results](research/results.md) using retained inputs, noting any previously seen data. |

Keep first failures and retries, record blockers and continue independent work. PR #1 closed the T01–T04 milestone. PR #2 merged CI, evidence preparation, probes, independent reviews, validation and the methods paper into `main`. PR #3 established the RC2 baseline for [PR #4](https://github.com/Firstmeridian/stillonpar/pull/4). Keep CI offline after installing tools. Use separate, explicitly authorized trials for services and approved public materials. Freeze rules before selecting holdouts. Branch from the latest `main` and deliver changes through a pull request. Merging, tagging and publishing each require authorization.

## Repeat the RC3 checks on Linux

Start with a full checkout at the intended commit and the [verification environment](handoff.md). Use a regular account. The [workflow](../.github/workflows/offline.yml) has five Python jobs plus one job for upgrades, installed trials and browser checks. Confirm all six on the exact PR revision. Check the archived inputs and tool versions separately when comparing two runs.

### Reproduce a wheel

With the build environment active, run this from a clean checkout in Bash. Set the creation mask **before extraction and keep it through both builds**. The epoch is the selected commit time, in seconds. Record the actual file hashes for that run.

~~~bash
set -euo pipefail
umask 077
revision="$(git rev-parse HEAD)"
SOURCE_DATE_EPOCH="$(git show -s --format=%ct "$revision")"
export SOURCE_DATE_EPOCH PIP_NO_INDEX=1
out="$(mktemp -d)"
mkdir "$out/source" "$out/direct" "$out/rebuilt"
git archive "$revision" | tar -C "$out/source" -xf -
git rev-parse "$revision" "$revision^{tree}" "$revision:src" "$revision:tests"
python3 -VV
python3 -I -m pip freeze --all
printf 'epoch=%s umask=%s\n' "$SOURCE_DATE_EPOCH" "$(umask)"
(
  cd "$out/source"
  python3 -I -m build --no-isolation --wheel --sdist --outdir "$out/direct"
)
python3 -I -m pip wheel --no-index --no-deps --no-cache-dir --no-build-isolation \
  --wheel-dir "$out/rebuilt" "$out/direct/"*.tar.gz
cmp "$out/direct/"*.whl "$out/rebuilt/"*.whl
sha256sum "$out/direct/"* "$out/rebuilt/"*.whl
~~~

At `b65b2e8` the epoch was `1798822674`. With Python 3.12.14, pip 26.3.1, build 1.6.1, setuptools 84.2.1 and wheel 0.48.0 on Linux, `077` for both operations reproduced `efde89588bc6df96f74ac3ddd850979f8994248ca9528388a761920ec8f863ce`. Switching both to `022` changed 43 ZIP member modes from 0600 to 0644, while all 45 contents matched. Changing extraction only affected three modes and changing the build only affected 40. See [the log](records.md) for the four-way control.

Compare the entry names, uncompressed bytes and external attributes before interpreting a mismatch. This check compares wheels. The compressed source archive may carry a different timestamp on a second run. Preserve restrictive permissions on evidence and working directories. A version string alone cannot select the same build.

### Read-only source

Keep the active Python environment outside the temporary archive. Run the following in Bash from the checkout. Restore owner write permission **only on that disposable archive** before cleaning up. Test a read-only [evidence store](panel.md) separately.

~~~bash
set -euo pipefail
archive="$(mktemp -d)"
proof="$(mktemp -d)"
git archive HEAD | tar -C "$archive" -xf -
(
  cd "$archive"
  chmod -R a-w .
  test -z "$(find . -perm /222 -print -quit)"
  find . -type f -print0 | sort -z | xargs -0 sha256sum > "$proof/files"
  find . -printf '%m %p\n' | sort > "$proof/modes"
  PIP_NO_INDEX=1 python -I -B tools/verify.py
  sha256sum --check --quiet "$proof/files"
  find . -printf '%m %p\n' | sort | cmp - "$proof/modes"
)
~~~

### Browser and diagrams

The browser harness uses an installed CLI, local Chrome, Node.js 24 and two development tools. Permit npm access only for setup. The reports themselves need none of those tools. The following example saves screenshots and synthetic reports in a new directory.

~~~bash
set -euo pipefail
browser="$(mktemp -d)"
(
  cd "$browser"
  npm install --ignore-scripts --no-audit --no-fund --save-exact playwright-core@1.62.1
  npm pack --ignore-scripts --silent mermaid@11.17.2
  tar -xzf mermaid-11.17.2.tgz package/dist/mermaid.min.js
  echo "581ed7d74bd9048d0e3a91363927d72ef22942d7722546b27f7cc29e35390eb8  package/dist/mermaid.min.js" | sha256sum --check
)
export NODE_PATH="$browser/node_modules"
node tools/browser_trial.cjs --chromium "$(command -v google-chrome)" \
  --cli "$(command -v stillonpar)" --out "$browser/results" \
  --mermaid "$browser/package/dist/mermaid.min.js"
~~~

Check for `file_url`, seven reports, four viewport widths, twelve diagrams, no unexpected requests and no page errors. Where a managed browser blocks local files, `--memory` checks the same bytes with in-memory navigation. Record the blocked attempt and the narrower result separately. The test never needs private evidence.

## For a local fix or a future task

| Step | Action | Evidence to keep |
|---|---|---|
| Start | Read the task, log and working tree. Recheck the last verified behavior. Write down the user-visible change and one way it could fail. | Baseline, scope and counterexample |
| Write a failing test | Reproduce the failure, then add a passing control and a case with missing evidence. Identify the requirement behind each expectation. | Initial failure, expectations and coverage |
| Implement | Complete one path from input to user-visible output. Check interface differences against the documented versions. | Small, focused change and explicit behavior for unsupported inputs |
| Verify | Test individual rules, then inspect the actual CLI report. Rerun affected checks after edits. | Tested content identifier, commands, results and gaps |
| Review | Choose independent review according to risk. Show the effective requirements and code before revealing earlier opinions. Retain unresolved issues. | Findings, counterexamples and subsequent decisions |
| Hand off | Update both languages and name the exact test to resume with. | A record another session can use without prior context |

## Git and collaboration

- Start with `git status --short --branch`. Preserve existing work. For separate assignments, a short-lived branch per task is useful. Keep each change independently verifiable. Remote actions require the owner's authorization.
- T02 and T03 share the minimum input contract established in T01. Adapters translate evidence and leave the verdict rules in the core. T04 exercises the full workflow using synthetic examples in the supported source format.
- In a pull request, explain the motivation, before-and-after results, tested version, evidence locations, gaps, compatibility impact and rollback procedure. For documentation changes, verify links, language parity and commands against the actual checkout.
- CI checks offline tests, the installed entry point and synthetic repositories. It also verifies the bilingual Skill in the wheel rebuilt from the source distribution. Check live CLIs and external services locally when authorized. Keep raw sessions and private paths out of public logs.
- Preserve user data when reverting development changes. For storage changes, test reads of old examples, recovery from failures and index rebuilding. An audit must never trigger an automatic rollback of the target project.

## Status and documentation

Use **planned → in progress → implemented → verified → released**. When blocked, retain the previous status and specify the reason and next check. Verification requires evidence from the tested version. A release requires a real release reference.

Keep each development document in English (`*.md`) and Simplified Chinese (`*_ZH.md`). Update both in the same change, cross-link them and keep scope, status, commands, acceptance criteria and evidence aligned. Run `python3 tools/check_docs.py`, then compare the meaning in both versions. Keep a single copy of machine-readable evidence. The root [AGENTS.md](../AGENTS.md) is the sole active instruction file. The [Chinese translation](../AGENTS_ZH.md) is for reference.

Update the [development log](records.md) and affected specifications first. For changes users can see, update both READMEs and the [changelog](../CHANGELOG.md). Each log entry should include the date, status, one sentence in each language about the effect on users, a test ID or evidence link and remaining gaps. Keep only sanitized facts about private work. Personal delivery evidence stays out of the public repository.

The project Page summarizes confirmed changes, sources and next steps in both languages. The Page and Git do not sync automatically. Keep [copy for the Page](page.md) aligned with the [handoff](handoff.md) and confirm the actual Page separately.

## Before the first public release

1. Confirm the intended release revision in `Firstmeridian/stillonpar`. The repository uses Apache-2.0. Check the license and notices in the release artifact and confirm distribution scope and release authorization with the owner. Check the GitHub destination and PyPI name directly. An empty search is inconclusive.
2. Install the release artifact in a clean environment. Verify imports, command help, offline auditing and execution from another directory. Inspect the package for personal records and model credentials.
3. Verify new CLI and Skill behavior. Label unverified external adapters experimental or defer them.
4. Record the version, reproducible build steps, bilingual instructions and known limitations. Add the actual release link after publication.
