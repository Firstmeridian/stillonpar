# Reproduce the held-out checks

[简体中文](README_ZH.md) · [Protocol](../../docs/research/holdout.md) · [Results and references](../../docs/research/results.md)

## Offline replay

From the repository root activate the installed candidate and use Linux, Python 3.11+ and `/usr/bin/git`. The commands below use no provider, token, user history or network. The first is included in `python3 tools/verify.py`. It repeats the Git reference and query, drives the CLI, checks retained comparator rows and rescoring, and verifies the original four-arm study.

~~~bash
python3 -I tools/verify_studies.py
python3 -I tools/holdout_metrics.py acceptance/holdout/machine.json
python3 -I tools/holdout_operators.py
python3 -I tools/holdout_operators.py --query x1
python3 -I tools/static_trial.py
~~~

[selection.json](selection.json) fixes intent and commit pairs. [templates.json](templates.json) contains ten unmodified UTF-8 blobs indexed by SHA-256 from [github/gitignore](https://github.com/github/gitignore/tree/2dd7806f98e9d52e8568c52afe126c0721f38dcf), under [CC0-1.0](https://github.com/github/gitignore/blob/2dd7806f98e9d52e8568c52afe126c0721f38dcf/LICENSE). Only the public template material uses that license. Test paths go into separate empty temporary repositories. No upstream scripts are run. The product receives only one effective contract per example and version-bound observations. The reference, later versions and recorded outcomes stay in the study driver.

[machine.json](machine.json) holds the original reference, nine cold reports and milliseconds. [operators.json](operators.json) binds six submissions to these reports and the exact displays. Original cost and human time are unknown. Replays do not create new timing observations. For an optional fresh matcher run, internet access or a local wheel cache is needed only for dependency setup.

~~~bash
work=$(mktemp -d)
python3 -m venv "$work/comparator"
"$work/comparator/bin/python" -m pip install pathspec==1.1.1
"$work/comparator/bin/python" -I tools/verify_studies.py --repeat-pathspec
~~~

To collect a new timed sample on the **original** version, install the wheel from `710559d` in a separate environment, put that CLI first on PATH and verify `stillonpar --version`. With the updated study tools, use `"$work/comparator/bin/python" -I tools/template_trial.py --record "$work/new.json"`. Never replace the first results. A rerun has seen the cases.

## Operator exercise

Each fresh conversation received this instruction, substituting its isolated display filename at `<DISPLAY>`. Keys x1/x2/x3 map to Git, pathspec, StillOnPar. Keys z1/z2/z3 map to StillOnPar, Git, pathspec. Only the last of the three methods includes recommendations, making method blinding incomplete. No later outcomes or reference labels were supplied.

~~~text
Single independent operator trial. Budget 600s. Your only permitted action is one read via cat <DISPLAY> . No other files, network, code execution, writes, agents or tools. Return only a JSON array of ["ID","ACTION"] pairs in recommended display order, each ID exactly once. The ID submits the whole immutable input row as your evidence, including N version, expected and observed values. D means delivery; N means reviewed state. Independently check any supplied advice. FIX a current mismatch, NOT_REPRODUCED a D mismatch with a match now, PASS if both match, RECOVER if unassessable. Lead with current problems.
~~~

## Optional source check

The independent [requirements](criteria.json) were fixed before reading the proposal. The default [static replay](static.json) uses field projections. A stronger verification re-reads all eight [pinned objects](objects.json). If public GitHub reads are approved, the following requires `gh` and makes eight requests. Alternatively supply a local directory containing only the listed files, flattening `/` to `--`. The tool checks each digest before parsing. Retain no working copy in this repository.

~~~bash
objects=$(mktemp -d)
python3 -I - "$objects" <<'PY'
import base64, hashlib, json, subprocess, sys
from pathlib import Path
for r in json.loads(Path("acceptance/holdout/objects.json").read_bytes()):
    oid = r["blob"]
    query = "repos/Firstmeridian/listcove/git/blobs/" + oid
    data = base64.b64decode(subprocess.check_output(["gh","api",query,"--jq",".content"]))
    if hashlib.sha256(data).hexdigest() != r["sha256"]:
        raise ValueError("digest")
    dest = Path(sys.argv[1]) / r["path"].replace("/", "--")
    with dest.open("xb") as f:
        f.write(data)
PY
python3 -I tools/static_trial.py --objects "$objects"
~~~

A missing production export or backup leaves the corresponding observation absent. Providing a different proposal requires a new study. A pair of matching projections cannot establish that an application works at runtime.

## Paired follow-up

[The second proposal](temporal-objects.json) has a different revision and the same eight selected paths. Use `python3 -I tools/static_trial.py --followup` to compare retained D and N fields offline. [Results](temporal.json) bind each stage separately. `python3 -I tools/verify_studies.py` also checks the six N decisions against a [separate reading](temporal-reference.json). This replays observed data. It does not refresh the PR.

For an authorized check of the original bytes, rerun the preceding eight-object example in a fresh directory, substituting `json.loads(Path("acceptance/holdout/temporal-objects.json").read_bytes())["objects"]` for the original list and adding `--followup` to the last command. Run both examples to cover both revisions. Git blob IDs and SHA-256 are checked locally. To verify ancestry online, compare the nine commit IDs in `first_parent`, starting at the selected N. Each previous ID must be the first parent of its successor.

## Raw input follow-up

Run `python3 -I tools/query_trial.py` to reconstruct packet digests and score the six [original](queries.json) and three [correction](queries-recheck.json) reports, preserving the original common input error. The [protocol and results](../../docs/research/query.md) explain which inputs were affected. Use `python3 -I tools/query_trial.py --batch X --arm stillonpar --out fresh-folder` to inspect the corrected material alone. No operators are dispatched by either command.
