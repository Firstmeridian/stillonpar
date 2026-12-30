"""Generate and inspect a fictional manual review. Synthetic material only."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


def run(folder, binary):
    folder.mkdir(mode=0o700)
    store = folder / "store"
    command = [binary] if binary else [sys.executable, "-m", "stillonpar"]

    def review(operation, *args):
        return json.loads(subprocess.check_output(
            [*command, "review", operation, "--store", store, "--format", "json", *args],
            timeout=20,
        ))

    def save(name, content):
        path = folder / name
        with path.open("x", encoding="utf-8") as stream:
            os.fchmod(stream.fileno(), 0o600)
            json.dump(content, stream, indent=2)
        return path

    def packet(role, *args):
        # Automatic confirmation is restricted to this bundled fictional example.
        options = ["--role", role, *args]
        preview = review("preview", *options)
        destination = folder / (role + ".json")
        review("export", *options, "--out", destination, "--confirm", preview["id"])
        if json.loads(destination.read_text()) != preview:
            raise ValueError("export differs from preview")
        if role != "G1A" and "PRIVATE-CANARY" in destination.read_text():
            raise ValueError("internal material leaked into a blind packet")
        result = preview["response"]
        result["reviewer"].update(session="fiction-" + role.split("-")[0],
                                  provider="simulated", model="unknown", tools="none")
        return result

    review("init", "--input", Path(__file__).with_name("panel_case.json"))
    for role in ("G1A", "G1B", "G2", "G3"):
        reply = packet(role)
        reply["summary"] = "One array element. The syntax appears valid."
        if role == "G1A":
            reply["summary"] = "The author only claimed a parsing check."
            for row in reply["process_checks"]:
                row.update(sources=["step1", "step2"], status="uncovered",
                           reason="No recorded result for this requirement.")
        if role == "G1B":
            reply["findings"].append(dict(
                clause="length", file="queue.py", severity="high", claim="Missing duplicate",
                evidence="Only one element in [1].", reproduce="Count emitted elements.",
            ))
        if role == "G2":
            # Deliberately erroneous external opinion.
            reply["summary"] = "Missing an object wrapper."
            reply["findings"].append(dict(
                clause="format", file="queue.py", severity="medium", claim="Invalid JSON",
                evidence="An array is printed.", reproduce="Check outer brackets.",
            ))
        if role == "G3":
            for row in reply["understanding"]:
                if row["clause"] == "length":
                    row.update(interpretation="Two identical integers.", observed="One integer.")
                else:
                    row.update(interpretation="Valid JSON value.", observed="Array literal.")
        review("import", "--input", save(role + "-result.json", reply))

    report = review("report")
    originals = {item["id"]: item for item in report["findings"]}
    template = folder / "blank-slate.json"
    review("draft", "--kind", "slate", "--out", template)
    slate = json.loads(template.read_text())
    for item in slate["candidates"]:
        if originals[item["id"]]["clause"] == "length":
            item.update(approved=True, claim="Second value missing.", evidence="Array length 1",
                        reproduce="Count values.", counterevidence=["Earlier draft allowed one."])
        else:
            item.update(approved=True, claim="Invalid top-level type.", evidence="Array literal",
                        reproduce="Inspect type.", counterevidence=["JSON accepts arrays."])
    check = packet("G3-check", "--slate", save("approved.json", slate))
    check["summary"] = "Two dismissals, including one based on an obsolete draft."
    for row in check["decisions"]:
        if originals[row["id"]]["clause"] == "length":
            row.update(outcome="dismiss", evidence="One literal", reason="Old draft permitted one",
                       counterevidence=["An earlier draft used one value."])
            appeal = dict(row, outcome="confirm", severity="high", reason="Effective rule requires two",
                          evidence="Count one literal and compare with the approved clause.")
        else:
            row.update(outcome="dismiss", evidence="Array syntax", reason="JSON permits arrays",
                       counterevidence=["[1] parses successfully."])
    review("import", "--input", save("G3-check-result.json", check))
    review("append", "--input", save("appeal.json", {
        "format": "review-note-1", "material": report["material"],
        "author": "maintainer", "decision": appeal,
    }))
    prior = review("report")["latest_adjudication"][appeal["id"]]
    review("append", "--input", save("G3-correction.json", {
        "format": "review-amendment-1", "material": report["material"],
        "author": check["reviewer"]["session"], "packet": check["packet"],
        "supersedes": prior["digest"], "decision": appeal,
    }))
    review("revoke")
    # Only the coordinator sees the independent synthetic expectations.
    blank = folder / "blank-ref.json"
    review("draft", "--kind", "reference", "--out", blank)
    ref = json.loads(blank.read_text())
    ref.update(
        source="Predefined synthetic checks", independent=True, version="control-1",
        issues=[dict(id="lost", clause="length", file="queue.py", severity="high",
                     evidence="A second 1 is required but the array length is 1.")],
        clean=[dict(clause="format", file="queue.py", evidence="[1] is valid JSON.")],
    )
    for label in ref["labels"]:
        length = originals[label["id"]]["clause"] == "length"
        label.update(match="lost" if length else "false_alarm", basis="Fixed fixture expectation")
    return review("report", "--reference", save("ref.json", ref))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="New directory for fictional local evidence")
    parser.add_argument("--binary", type=Path, help="Select the installed stillonpar executable")
    args = parser.parse_args()
    if os.path.lexists(args.folder):
        parser.error("select a new demonstration directory")
    print(json.dumps(run(args.folder, args.binary), indent=2))
