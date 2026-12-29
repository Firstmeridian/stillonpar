"""Reconstruct the six one-turn displays and score the retained operator reports."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

DATA = Path(__file__).resolve().parents[1] / "acceptance/holdout"
ASSIGNMENTS = {"x1": "git", "x2": "pathspec", "x3": "stillonpar",
               "z1": "stillonpar", "z2": "git", "z3": "pathspec"}


def bit(value):
    if value is None:
        return "?"
    if type(value) is not bool:
        raise ValueError("expected boolean observation")
    return str(int(value))


def project(batch, arm, trial):
    ordered = trial["rows"]
    advice = arm == "stillonpar"
    if not advice:
        def order(row):
            return sha256(f"20261229|{batch}|{row['id']}".encode()).digest()
        ordered = sorted(ordered, key=order)
    lines = ["Input rows with immutable evidence IDs. 1 means ignored. 0 means visible.",
             "ID\tpath\texpect\tD_found\tN_found\tN_version" + ("\trecommendation" if advice else "")]
    for row in ordered:
        fields = [row["id"], row["path"], bit(row["expected"]), bit(row["delivery"]),
                  bit(row["observed"]), row["version"]]
        if advice:
            fields.append(row["action"])
        if not all(field and field.isprintable() for field in fields):
            raise ValueError("display contains an invalid field")
        lines.append("\t".join(fields))
    return ("\n".join(lines) + "\n").encode()


def restore(batch, trial, response):
    data = project(batch, response["arm"], trial)
    if sha256(data).hexdigest() != response["query_sha256"]:
        raise ValueError("display is different from the operator input")
    by_id = {row["id"]: row for row in trial["rows"]}
    rows = []
    if len(by_id) != len(trial["rows"]):
        raise ValueError("ambiguous input")
    for identifier, action in response["order"]:
        if identifier not in by_id or action not in ("FIX", "NOT_REPRODUCED", "PASS", "RECOVER"):
            raise ValueError("unexpected response")
        rows.append(dict(by_id.pop(identifier), action=action))
    if by_id:
        raise ValueError("incomplete report")
    relay = response["relay_ms"]
    if type(relay) is not int or relay < 0:
        raise ValueError("invalid relay time")
    return dict(rows=rows, elapsed_ms=relay + trial["elapsed_ms"])


def replay(query=None):
    spec = importlib.util.spec_from_file_location("metrics", Path(__file__).with_name("holdout_metrics.py"))
    metrics = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(metrics)
    original = (DATA / "machine.json").read_bytes()
    study = json.loads(original, object_pairs_hook=metrics.unique)
    records = json.loads((DATA / "operators.json").read_bytes(), object_pairs_hook=metrics.unique)
    if (records["format"] != "holdout-operators-1"
            or records["machine_sha256"] != sha256(original).hexdigest()):
        raise ValueError("wrong source trial")
    batches = {b["batch"]: b for b in study["batches"]}
    pending = ASSIGNMENTS.copy()
    output = {}
    display = None
    for response in records["responses"]:
        key, arm = response["name"], response["arm"]
        if pending.pop(key, None) != arm:
            raise ValueError("wrong assignment")
        batch = key[0].upper()
        original = batches[batch]["trials"][arm]
        if key == query:
            display = project(batch, arm, original)
        result = restore(batch, original, response)
        output.setdefault(batch, dict(batch=batch, reference=batches[batch]["reference"],
                                      trials={}))["trials"][arm] = result
    if pending:
        raise ValueError("missing operator")
    result = metrics.score(dict(format=study["format"], batches=list(output.values())))
    return display if query else (json.dumps(result, indent=2) + "\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", choices=ASSIGNMENTS, help="recreate one display instead of scoring")
    sys.stdout.buffer.write(replay(parser.parse_args().query))
