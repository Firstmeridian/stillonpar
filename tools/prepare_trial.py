"""Compare two scripted preparation paths on the same synthetic inputs and installed build."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools"))
from wsl_trial import runtime

RULES = [
    {"id": "R1", "from": "U1", "field": "version", "check": "integer_equals", "value": 1},
    {"id": "R2", "from": "U1", "field": "tags", "check": "manual", "until": "U2"},
    {"id": "R3", "from": "U2", "field": "tags", "check": "sequence_equals", "value": ["a", "a", "B"]},
]
INLINE = ("--expect", "U1", "version", "1", "--manual", "U1..U2", "tags",
          "--expect", "U2", "tags", '["a","a","B"]')
EXPECTED = {"archive": "NOT_REPRODUCED", "newsletter": "PASS", "inventory": "RECOVER"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def fixture(sample):
    """Use only demo.py's fixed programs. Split the two invented turns across two sessions."""
    subprocess.run([sys.executable, "-I", ROOT / "acceptance/demo.py", sample],
                   capture_output=True, check=True, timeout=45, cwd=sample.parent)
    pages = sample / "codex"
    index = read(pages / "index.json")
    for i, page in enumerate(index["pages"], 1):
        page["params"].pop("cursor", None)
        page["params"]["threadId"] = f"session-{i}"
        body = read(pages / page["file"])
        body["nextCursor"] = None
        body.pop("backwardsCursor", None)
        page["file"] = f"single-{i}.json"
        write(pages / page["file"], body)
        write(pages / f"index-{i}.json", dict(index, pages=[page]))
    return {row["id"]: row for row in read(sample / "review.json")["entries"]}


def run_arm(work, sample, evidence, guided):
    work.mkdir()
    versions = evidence["versions"]
    observations = evidence["observations"]
    for stage, row in observations.items():
        (work / f"{stage}.json").write_bytes(row["output_json"].encode("utf-8"))
    repo = ("--repo", sample / "repo")
    inputs = (*repo, "--index", sample / "codex/index-1.json", "--index", sample / "codex/index-2.json")
    calls = []
    edited = corrections = correction_ns = 0

    def call(*args):
        t = perf_counter_ns()
        p = subprocess.run([sys.executable, "-I", "-B", "-m", "stillonpar", *args, "--format", "json"],
                           env={"HOME": str(work), "PATH": os.defpath, "LC_ALL": "C.UTF-8"},
                           cwd=work, timeout=30, capture_output=True, check=True)
        calls.append(perf_counter_ns() - t)
        return json.loads(p.stdout)

    start = perf_counter_ns()
    listing = call("prepare", "list", *inputs, "--timezone", "Asia/Taipei",
                   "--since", "2026-12-29", "--until", "2026-12-30", "--context")
    old, source = listing["turns"]
    if old["session"] == source["session"] or old["matched"] or not source["matched"]:
        raise ValueError("incorrect context")
    draft = ["prepare", "draft", *inputs, "--turn", old["token"], "--turn", source["token"],
             "--id", "handoff", "--test", "U2:2", "--assertion", "version_equals_1", "--out", "draft.json"]
    if guided:
        draft.extend(INLINE)
    else:
        write(work / "rules.json", RULES)
        edited += 1
        draft.extend(("--rules", "rules.json"))
    for stage in "DN":
        if versions[stage]["kind"] == "commit":
            draft.extend(("--map", stage + "=" + versions[stage]["id"]))
        elif guided:
            draft.extend(("--missing", stage, versions[stage]["reason"]))
    call(*draft)
    name = "draft.json"
    if evidence["corrections"] or (not guided and versions["D"]["kind"] == "unknown"):
        t = perf_counter_ns()
        name = "revised.json"
        if guided:
            change, = evidence["corrections"]
            call("prepare", "correct", *repo, "--input", "draft.json", "--out", name,
                 "--map", "D=" + change["ref"]["id"], "--reason", change["reason"], "--at", change["at"])
        else:
            data = read(work / "draft.json")
            row, = data["entries"]
            row["versions"]["D"] = versions["D"]
            row["corrections"] = evidence["corrections"]
            write(work / name, data)
            edited += 1
        if evidence["corrections"]:
            corrections = 1
            correction_ns = perf_counter_ns() - t

    approval = ("prepare", "approve", *inputs, "--input", name, "--include-text")
    preview = call(*approval)
    proposed, = preview["entries"]
    # Only this generated sample is confirmed by a script. No personal inputs are accepted.
    if (preview["saved"] or proposed["requirements"] != [dict(r, approved=False) for r in RULES]
            or proposed["source"] != "U2" or not proposed["delivery_confirmed"]
            or any(proposed["versions"][s] != observations.get(s, {}).get("version") for s in "DN")):
        raise ValueError("synthetic approval mismatch")
    call(*approval, "--confirm", preview["confirmation"], "--out", "approved.json")
    approved_at = perf_counter_ns()
    approved = (*repo, "--input", "approved.json")
    call("prepare", "template", *approved, "--out", "checks.json")
    observe = ["prepare", "observe", *approved, "--out", "ready.json"]
    if guided:
        meta = observations["N"]
        observe.extend(("--observations", "checks.json", "--checker", meta["checker"],
                        "--environment", meta["environment"]))
        for stage, row in observations.items():
            observe.extend(("--result", "handoff", stage, row["version"], f"{stage}.json"))
    else:
        checks = read(work / "checks.json")
        for request in checks["records"]:
            stage = request["stage"]
            metadata = observations[stage]
            if request["version"] != metadata["version"]:
                raise ValueError("synthetic observation mismatch")
            request.update(checker=metadata["checker"], environment=metadata["environment"],
                           output_json=(work / f"{stage}.json").read_bytes().decode("utf-8"))
        write(work / "filled.json", checks)
        edited += 1
        observe.extend(("--observations", "filled.json"))
    call(*observe)
    report = call("audit", *inputs, "--input", "ready.json")
    finished = perf_counter_ns()
    metrics = dict(cli_calls=len(calls), cli_ms=round(sum(calls) / 1e6), json_documents_edited=edited,
                   preparation_ms=round((approved_at - start) / 1e6), review_ms=round((finished - approved_at) / 1e6),
                   correction_ms=round(correction_ns / 1e6), corrections=corrections, confirmations=1)
    return metrics, read(work / "ready.json"), report


def compare(root):
    sample = root / "demo"
    entries = fixture(sample)
    cases, missing = [], 0
    for pos, (key, expected) in enumerate(EXPECTED.items()):
        arms, outputs = {}, []
        for guided in ((True, False) if pos % 2 else (False, True)):
            arm = "guided" if guided else "template"
            costs, ready, report = run_arm(root / f"{key}-{arm}", sample, entries[key], guided)
            arms[arm] = costs
            outputs.append(json.dumps([ready, report], sort_keys=True))
        case, = report["cases"]
        if outputs[0] != outputs[1] or case["action"] != expected:
            raise ValueError("different review or unexpected action")
        missing += sum(case["versions"][s] is None for s in "DN")
        cases.append(dict(action=case["action"], verdicts=case["verdicts"], sessions=2,
                          identical_reviews=True, **arms))
    return dict(format="stillonpar-preparation-trial-1", mode="synthetic", runtime="installed",
                operator="script", cases=cases, slots=len(cases) * 2, missing_DN=missing,
                manual_review_ms=None, manual_steps=None, human_minutes=None, seconds_saved=None)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--run", action="store_true", help="Run the installed comparison in a temporary directory")
    args = parser.parse_args()
    if not args.run:
        print(json.dumps(dict(mode="preview", inputs="synthetic", cases=len(EXPECTED),
                              next="Use the clean wheel venv's python -I tools/prepare_trial.py --run")))
        return 0
    try:
        version = runtime(True)
        with tempfile.TemporaryDirectory(prefix="stillonpar-rehearsal-") as tmp:
            result = compare(Path(tmp))
        print(json.dumps(dict(result, product_version=version), indent=2))
        return 0
    except (OSError, ValueError, ImportError, KeyError, subprocess.SubprocessError):
        print("Synthetic comparison failed. Check the installed build and Git.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
