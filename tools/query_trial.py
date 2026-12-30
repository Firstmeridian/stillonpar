"""Rebuild the two exposed operator packets or score their retained first submissions."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "acceptance/holdout"
METRICS = runpy.run_path(str(ROOT / "holdout_metrics.py"))
TEMPLATES = runpy.run_path(str(ROOT / "template_trial.py"))
ARMS = TEMPLATES["ARMS"]
FIELDS = {"id", "path", "D", "version", "expected", "delivery", "observed", "action"}
GUIDE = """Work only in the assigned folder. Read packet.json. The templates are inert public
text indexed by upstream version. Each case names a file path, two versions D then N
and two ordered, synthetic user messages. Recover the final requirement per case.
An ignored file has ignored=1, a visible file has ignored=0. Use the assigned method.
You may write your own small scripts in this folder. No network or outside data.
Do not execute public material, read other folders or inspect any answer key.

Write report.json ONCE, an array of rows in review order. Include all cases. For each
row supply id, path, D (delivery version), version (N version), expected (required
ignored bit), delivery (observed at D), observed (observed at N), action. Bits in the
report must be JSON booleans. Use null for an unavailable observation. Use FIX if N
violates the requirement, NOT_REPRODUCED if only D violates it, PASS if both meet it,
RECOVER for missing evidence. For direct methods list current issues first, then the
rest, preserving original order within groups. For StillOnPar use actual CLI order.
Explain your method, corrections, and limitations briefly in your reply. Time limit
600 s including preparation. Stop after submission, no retries or corrections.
"""
GIT = """Use /usr/bin/git check-ignore --no-index on each path for both stages.
Use a fresh empty repository (init -q --template=), with only that version's
template as .gitignore. Set GIT_CONFIG_GLOBAL=/dev/null and GIT_CONFIG_NOSYSTEM=1.
Return codes 0, 1, other mean ignored, visible, unavailable respectively."""
METHODS = {
    "git": GIT + "\nDecide each action directly without other matchers or audit software.",
    "pathspec": """Use Python pathspec 1.1.1, GitIgnoreSpec.from_lines(text.splitlines()).match_file(path).
Decide each action directly without Git queries or audit software.""",
    "stillonpar": GIT + """
Use installed stillonpar audit --format json with repeated --input files, one per
case. Transcribe each effective clause into example-1. An example input is
{"format":"example-1","turns":[{"id":"u"}],"requirements":[{"id":"r","from":"u",
"field":"ignored","check":"json_equals","value":true}],"cases":[{"id":"sample",
"snapshots":{"D":{"commit":"replace","output_json":"{\\"ignored\\":true}"},
"N":{"commit":"replace","output_json":"{\\"ignored\\":true}"}}}]}
Substitute real expectations, observations, identifiers and version strings from
your packet and queries. Take order and actions from the resulting cases array.""",
}


def packet(batch, *, original=False):
    if batch not in ("X", "Z"):
        raise ValueError("choose X or Z")
    selected, blobs = TEMPLATES["selected"](batch)
    cases, texts = [], {}
    for i, (key, path, expected, d, n) in enumerate(selected):
        for point in (d, n):
            # Reconstruct the flawed search-1 packets only for receipt verification.
            index = point["version"] if original else point["sha256"]
            texts[index] = TEMPLATES["template"](blobs, point["sha256"])
        bit = int(expected)
        messages = [
            [f"Set ignored={1-bit}.", f"Withdraw my previous target. Set ignored={bit}."],
            [f"Set ignored={bit} and annotate=1.", "Withdraw annotate. Leave the other requirement intact."],
            [f"Set ignored={bit}.", "Keep the requirement exactly as stated."],
        ][i % 3]
        case = dict(id=key, path=path, D=d["version"], N=n["version"], messages=messages)
        if not original:
            case.update(D_sha256=d["sha256"], N_sha256=n["sha256"])
        cases.append(case)
    return dict(cases=cases, templates=texts)


def materials(batch, arm, *, original=False):
    guide = GUIDE if original else GUIDE.replace(
        "text indexed by upstream version.",
        "text indexed by file SHA-256. Fetch by D_sha256 and N_sha256 and verify the\n"
        "UTF-8 byte digests. For reporting use the upstream commits D and N.\n")
    return {"packet.json": json.dumps(packet(batch, original=original), sort_keys=True, indent=2).encode(),
            "instructions.txt": (guide + "\n" + METHODS[arm] + "\n").encode()}


def fingerprint(files):
    return sha256(b"\0".join(files[k] for k in sorted(files))).hexdigest()


def eligible_row(reference, row):
    """Check the operator packet's fields in addition to the frozen current-hit rules."""
    if not isinstance(row, dict) or set(row) != FIELDS:
        return False
    if not all(isinstance(row[k], str) and row[k].strip() for k in ("id", "path", "D", "version")):
        return False
    return (row["id"] in reference and row["path"] == reference[row["id"]]["path"]
            and (type(row["delivery"]) is bool or row["delivery"] is None)
            and row["action"] in ("FIX", "PASS", "NOT_REPRODUCED", "RECOVER"))


def score(reference, rows, elapsed):
    """Keep invalid submissions visible. No credits for ambiguous or invented IDs."""
    if type(elapsed) is not int or elapsed < 0:
        raise ValueError("invalid elapsed time")
    valid = (isinstance(rows, list) and len(rows) == len(reference)
             and all(eligible_row(reference, row) for row in rows))
    if valid:
        try:
            result = METRICS["measure"](reference, dict(rows=rows, elapsed_ms=elapsed))
        except ValueError:
            valid = False
    if not valid:
        rows = []
        result = METRICS["measure"](reference, dict(rows=rows, elapsed_ms=elapsed))
    correct = 0
    for row in rows:
        ref = reference[row["id"]]
        if ref["observed"] is not None and ref["observed"] != ref["expected"]:
            action = "FIX"
        elif None in (ref["delivery"], ref["observed"]):
            action = "RECOVER"
        else:
            action = "NOT_REPRODUCED" if ref["delivery"] != ref["expected"] else "PASS"
        correct += json.dumps(row, sort_keys=True) == json.dumps(dict(ref, action=action), sort_keys=True)
    return dict(result, exact_rows=correct, valid_submission=bool(valid and rows))


def replay_runs(reference, records, *, original):
    if (records["format"] != ("operator-search-1" if original else "operator-search-2")
            or type(records["preparation_ms"]) is not int or records["preparation_ms"] < 0):
        raise ValueError("invalid query trial header")
    output = {key: {} for key in ("XZ" if original else "X")}
    for receipt in records["runs"]:
        batch, arm = receipt["batch"], receipt["arm"]
        if (batch not in output or arm not in ARMS or arm in output[batch]
                or receipt["input_sha256"] != fingerprint(materials(batch, arm, original=original))
                or any(type(receipt[k]) is not int for k in ("started_ms", "submitted_ms"))
                or receipt["submitted_ms"] - receipt["started_ms"] != receipt["elapsed_ms"]):
            raise ValueError("invalid run binding")
        output[batch][arm] = score(reference[batch], receipt.get("rows"), receipt["elapsed_ms"])
    if any(set(results) != set(ARMS) for results in output.values()):
        raise ValueError("missing query trial")
    return output


def replay():
    def read(name):
        return json.loads((DATA / name).read_bytes(), object_pairs_hook=METRICS["unique"])

    reference = {b["batch"]: b["reference"] for b in read("machine.json")["batches"]}
    output = replay_runs(reference, read("queries.json"), original=True)
    if (DATA / "queries-recheck.json").exists():
        output["X_recheck"] = replay_runs(reference, read("queries-recheck.json"), original=False)["X"]
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", choices=("X", "Z"))
    parser.add_argument("--arm", choices=ARMS)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if all(vars(args).values()):
        files = materials(args.batch, args.arm)
        args.out.mkdir(mode=0o700)
        for name, data in files.items():
            (args.out / name).write_bytes(data)
        print(fingerprint(files))
    elif any(vars(args).values()):
        parser.error("use --batch, --arm and a fresh --out directory together")
    else:
        print(json.dumps(replay(), indent=2))
