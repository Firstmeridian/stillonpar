"""Replay the public template trial. Only an external matcher requires pathspec."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

DATA = Path(__file__).resolve().parents[1] / "acceptance/holdout"
ARMS = ("git", "pathspec", "stillonpar")
BATCHES = "XYZ"
GIT = "/usr/bin/git"


def template(blobs, key):
    if sha256(blobs[key].encode()).hexdigest() != key:
        raise ValueError("template digest mismatch")
    return blobs[key]


def match(method, content, path):
    """Only files in a fresh temporary checkout, never an audited project or hook."""
    target = PurePosixPath(path)
    if (not target.parts or target.is_absolute() or path.startswith(":") or str(target) != path or not path.isprintable()
            or "\\" in path or any(p.lower() in ("..", ".git", ".gitignore") for p in target.parts)):
        raise ValueError("unsafe input path")
    if method == "pathspec":
        from pathspec import GitIgnoreSpec
        return GitIgnoreSpec.from_lines(content.splitlines()).match_file(path)
    if method not in ("git", "reference"):
        raise ValueError("unrecognized observer")
    with TemporaryDirectory(prefix="sop-templates-") as folder:
        root = Path(folder)
        env = dict(PATH=os.defpath, HOME=folder, GIT_CONFIG_NOSYSTEM="1",
                   GIT_CONFIG_GLOBAL=os.devnull, LC_ALL="C")

        def git(*argv):
            return subprocess.run([GIT, *argv], env=env, cwd=root, timeout=10,
                                  stdin=subprocess.DEVNULL, capture_output=True)

        git("init", "--quiet", "--template=").check_returncode()
        (root / ".gitignore").write_bytes(content.encode())
        if method == "reference":
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).touch(exist_ok=False)
            result = git("ls-files", "-z", "--others", "--ignored", "--exclude-standard")
            result.check_returncode()
            return path.encode() in result.stdout.split(b"\0")
        result = git("check-ignore", "-q", "--no-index", "--", path)
        if result.returncode not in (0, 1):
            raise ValueError("incomplete Git query")
        return result.returncode == 0


def selected(batch):
    selection = json.loads((DATA / "selection.json").read_text())
    blobs = json.loads((DATA / "templates.json").read_text())
    cases = []
    for index, pair in enumerate(selection["pairs"], 1):
        post = pair["points"][1]
        before = pair["points"][0]
        delivery = post if batch == "Z" else before
        current = before if batch == "X" and index % 2 else post
        for path, expected in pair["targets"]:
            identifier = sha256(f"{pair['pr']}|{path}".encode()).hexdigest()[:8]
            cases.append((identifier, path, expected, delivery, current))
    cases.sort(key=lambda c: sha256(f"20261229|{batch}|{c[0]}".encode()).digest())
    return cases, blobs


def compare(rows):
    """Call the installed version with no reference data or target checkout."""
    with TemporaryDirectory(prefix="sop-eval-") as folder:
        root = Path(folder)
        command = ["stillonpar", "audit", "--format", "json"]
        for i, row in enumerate(rows):
            clauses = [{"id": "visibility", "from": row["id"], "field": "ignored",
                        "check": "json_equals", "value": row["expected"]}]
            snapshots = {}
            for stage, name, commit in (("D", "delivery", "D"), ("N", "observed", "version")):
                snapshots[stage] = {"commit": row[commit]}
                if row[name] is not None:
                    snapshots[stage]["output_json"] = json.dumps({"ignored": row[name]})
            contract = dict(format="example-1", turns=[{"id": row["id"]}], requirements=clauses,
                            cases=[dict(id=row["id"], snapshots=snapshots)])
            file = root / f"case-{i}.json"
            file.write_text(json.dumps(contract), encoding="utf-8")
            command.extend(["--input", file.name])
        output = json.loads(subprocess.check_output(command, cwd=root, timeout=120,
                            env=dict(PATH=os.environ["PATH"], HOME=folder, LC_ALL="C.UTF-8")))
        by_id = {row["id"]: row for row in rows}
        return [dict(by_id[case["id"]], action=case["action"], version=case["versions"]["N"])
                for case in output["cases"]]


def run(batch, arm):
    cases, blobs = selected(batch)
    results = []
    for key, path, expected, d, n in cases:
        observed = []
        for point in (d, n):
            content = template(blobs, point["sha256"])
            try:
                observed.append(match("git" if arm == "stillonpar" else arm, content, path))
            except (ValueError, subprocess.SubprocessError, OSError):
                observed.append(None)
        old, new = observed
        results.append(dict(id=key, path=path, expected=expected, D=d["version"], delivery=old,
                            version=n["version"], observed=new))
    if arm == "reference":
        return {row["id"]: row for row in results}
    if arm == "stillonpar":
        return compare(results)
    for row in results:
        known = row["observed"] is not None
        if known and row["expected"] != row["observed"]:
            action = "FIX"
        elif not known or row["delivery"] is None:
            action = "RECOVER"
        elif row["delivery"] != row["expected"]:
            action = "NOT_REPRODUCED"
        else:
            action = "PASS"
        row["action"] = action
    return sorted(results, key=lambda row: row["action"] != "FIX")


def timed(batch, arm):
    start = time.perf_counter_ns()
    output = subprocess.check_output([sys.executable, "-I", __file__, "--batch", batch,
                                      "--arm", arm], timeout=660)
    elapsed = max(1, (time.perf_counter_ns() - start + 999999) // 1000000)
    return json.loads(output), elapsed


def trial():
    result = dict(format="holdout-batches-1", started=datetime.now(timezone.utc).isoformat(),
                  python=sys.version.split()[0], batches=[])
    result["git"] = subprocess.check_output([GIT, "--version"], text=True).strip()
    result["stillonpar"] = subprocess.check_output(["stillonpar", "--version"], text=True).strip()
    from importlib.metadata import version
    result["pathspec"] = version("pathspec")
    if result["pathspec"] != "1.1.1" or result["stillonpar"] != "stillonpar 0.1.0rc1":
        raise ValueError("install the frozen versions before replay")
    for i, label in enumerate(BATCHES):
        reference, duration = timed(label, "reference")
        batch = dict(batch=label, reference=reference, reference_ms=duration, trials={})
        for name in ARMS[i:] + ARMS[:i]:
            rows, elapsed = timed(label, name)
            batch["trials"][name] = {"elapsed_ms": elapsed, "rows": rows}
        result["batches"].append(batch)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", choices=BATCHES)
    parser.add_argument("--arm", choices=(*ARMS, "reference"))
    parser.add_argument("--record", type=Path, help="Write all arms to a new file")
    args = parser.parse_args()
    if args.arm and args.batch and not args.record:
        print(json.dumps(run(args.batch, args.arm), indent=2))
    elif args.record and not (args.arm or args.batch):
        with args.record.open("x", encoding="utf-8") as stream:
            json.dump(trial(), stream, indent=2)
            stream.write("\n")
    else:
        parser.error("supply --batch and --arm, or --record")


if __name__ == "__main__":
    main()
