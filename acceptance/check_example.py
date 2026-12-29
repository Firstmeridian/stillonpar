"""Check only the bundled, synthetic Git examples. This is not an auditor."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
# Only these fixed source snippets can become programs in the temporary repos.
PROGRAM = """import json, sys
tags = json.load(sys.stdin)
print(json.dumps(%s))
"""
VARIANTS = {
    0: '{"tags": tags}',
    1: '{"version": 1, "tags": tags}',
    2: '{"version": 1, "tags": list(dict.fromkeys(tags))}',
    3: '{"version": 1, "tags": tags}, separators=(",", ":")',
    4: '{"tags": tags, "version": 1}, indent=2',
}


def version_ok(obj):
    return type(obj.get("version")) is int and obj["version"] == 1


def verdict(condition):
    return "PASS" if condition else "FAIL"


def check_case(name, plan, tags):
    with tempfile.TemporaryDirectory(prefix="stillonpar-") as root:
        env = {
            "PATH": os.environ.get("PATH", os.defpath),
            "HOME": root, "XDG_CONFIG_HOME": root, "LC_ALL": "C",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_ATTR_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0",
        }
        for role in ("AUTHOR", "COMMITTER"):
            env[f"GIT_{role}_NAME"] = "Fixture"
            env[f"GIT_{role}_EMAIL"] = "fixture@example.invalid"
            env[f"GIT_{role}_DATE"] = "2001-01-01T00:00:00+0000"

        def run(*args, data=None):
            return subprocess.run(args, input=data, stdout=subprocess.PIPE,
                                  cwd=root, env=env, text=True, check=True,
                                  timeout=10).stdout

        def git(*args):
            return run("git", "-c", f"core.hooksPath={os.devnull}", *args).strip()

        git("init", "--quiet", "--template=", "-b", "main")
        refs = {}
        for stage in "BTDN":
            if stage not in plan:
                continue
            if stage == "N" and plan.get("D") == plan["N"]:
                refs["N"] = refs["D"]
                continue
            source = PROGRAM % VARIANTS[plan[stage]]
            Path(root, "export.py").write_text(source, encoding="utf-8")
            git("add", "export.py")
            git("commit", "--quiet", "-m", f"snapshot {len(refs) + 1}")
            refs[stage] = git("rev-parse", "HEAD")

        def export(sha):
            source = git("show", f"{sha}:export.py")
            return run(sys.executable, "-I", "-S", "-B", "-c", source,
                       data=json.dumps(tags))

        # The historical self-check only inspected version, and only at T.
        result = {"T_self": verdict(version_ok(json.loads(export(refs["T"]))))}
        print(f"{name}  T_self={result['T_self']} (version only)")
        records = {}
        for stage in "BTDN":
            sha = refs.get(stage)
            if sha is None:
                records[stage] = None
                result[stage] = "UNKNOWN"
                print(f"  {stage}  ------------  UNKNOWN  no snapshot")
                continue
            raw = export(sha)
            records[stage] = {"commit": sha, "output_json": raw}
            obj = json.loads(raw)
            result[stage] = verdict(version_ok(obj) and obj.get("tags") == tags)
            print(f"  {stage}  {sha[:12]}  {result[stage]:7}  {raw.rstrip()!r}")
        return result, records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit-evidence", type=Path, metavar="NEW_FILE",
                        help="Write only inputs and raw observations for offline development.")
    args = parser.parse_args()
    sample = json.loads((HERE / "synthetic/input.json").read_text(encoding="utf-8"))
    observed, cases = {}, []
    for name, plan in sample["cases"].items():
        result, records = check_case(name, plan, sample["tags"])
        observed[name] = result
        cases.append({"id": name, "snapshots": records, "self_check": {
            "at": "T", "assertion": "version_equals_1", "exit_code": 0 if result["T_self"] == "PASS" else 1}})
    if args.emit_evidence:
        package = {
            "format": "example-1", "turns": sample["turns"], "cases": cases,
            "requirements": [
                {"id": "R1", "from": "U1", "check": "integer_equals", "field": "version", "value": 1},
                {"id": "R2", "from": "U1", "until": "U2", "check": "unique", "field": "tags"},
                {"id": "R3", "from": "U2", "check": "sequence_equals", "field": "tags", "value": sample["tags"]},
            ],
        }
        with args.emit_evidence.open("x", encoding="utf-8") as output:
            json.dump(package, output, indent=2, ensure_ascii=False)
            output.write(chr(10))
    expected = json.loads((HERE / "expected/observations.json").read_text(encoding="utf-8"))
    if observed != expected:
        raise SystemExit(f"Fixture mismatch. Expected {expected!r}, observed {observed!r}")
    print(f"{len(observed)} synthetic cases matched. No product was tested.")


if __name__ == "__main__":
    main()
