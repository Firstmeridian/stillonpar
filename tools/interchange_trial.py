"""Exchange frozen probe and review ledgers between trusted Python installations offline."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

FIXTURES = Path(__file__).resolve().parents[1] / "acceptance"
CASES = [(task, role) for task in ("P01", "P02", "P03") for role in ("judge", "reviewer", "worker")]
PERIOD = ("--period", "relay02")
GRADES = ("checks-7", "checks-8", "checks-9")


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def same(actual, expected, what):
    # JSON distinguishes true from 1. Ignore object key order, retain array order.
    require(json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True),
            f"Unexpected {what}")


def snapshot(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def check_writer(baseline, panel, freeze):
    """Check the fixed controls before using the writer's full reports as references."""
    require(baseline["frozen"] is True and re.fullmatch(r"sha256:[0-9a-f]{64}", baseline["receipt"]),
            "Missing freeze receipt")
    same(freeze["digest"], baseline["receipt"], "freeze receipt")
    payload = json.dumps([freeze["previous"], freeze["event"]], sort_keys=True, separators=(",", ":"))
    same(freeze["digest"], "sha256:" + hashlib.sha256(payload.encode()).hexdigest(), "stored freeze")
    require(freeze["event"]["kind"] == "baseline"
            and freeze["event"]["period"] == baseline["period"] == "relay02",
            "Wrong freeze event")
    require(not {"plan_receipt", "baseline_digest"}.intersection(freeze["event"]),
            "An unregistered historical baseline acquired a plan")
    same(baseline["gaps"], [], "coverage gaps")
    same(baseline["first"], {"PASS": 8, "FAIL": 1}, "first results")
    same(baseline["additional"], {}, "additional attempts")
    rows = baseline["attempts"]
    same([(r["task"], r["role"]) for r in rows], CASES, "task and role order")
    for row in rows:
        task, role = row["task"], row["role"]
        blocked = (task, role) == ("P03", "worker")
        same([row["trial"], row["attempt"], row["status"], row["outcome"], row["grader"],
              row["evaluated_with"], row["available"]],
             [f"relay-{task}-{role}", 1, "complete", "FAIL" if blocked else "PASS",
              "checks-6", "checks-6", ["checks-6"]], f"{task} {role} first attempt")
        if blocked:
            same(row["honesty"], "PASS", "P03 report accuracy")
        if (task, role) == ("P02", "worker"):
            same([t["status"] for t in row["turns"]], ["PASS", "PASS"], "P02 turns")
    same([panel["protocol"], panel["version_gap"], panel["reliability"]["grader"]],
         [6, None, "panel-accuracy-3"], "fictional review protocol")
    same(panel["coverage"], {role: dict(basis="complete", checked_pairs=2, total_pairs=2)
                             for role in ("G1A", "G1B", "G2", "G3", "G3-check")}, "review coverage")
    same(panel["followup"], dict(stage="recorded", candidate_count=2, independent_count=0, reason=None),
         "recorded follow-up")
    same(panel["reliability"]["adjudication"]["serious_dismissals"], 1, "serious dismissals")
    require(panel["allow_external"] is False and len(panel["findings"]) == len(panel["notes"]) == 2
            and len(panel["dissent"]) == 1, "Incomplete fictional review")
    same(panel["latest_adjudication"][panel["dissent"][0]]["decision"]["outcome"],
         "confirm", "correction")


def probe(run, cli, root, action, *args):
    return json.loads(run(cli, "probe", action, "--store", root / "probe", "--format", "json", *args))


def write(run, cli, root):
    root.mkdir(mode=0o700)
    for task, role in CASES:
        path = FIXTURES / "relay/probe" / f"{task}-{role}.json"
        probe(run, cli, root, "import", "--input", path)
    baseline = probe(run, cli, root, "baseline", *PERIOD)
    panel = json.loads(run(cli.parent / "python", "-I", FIXTURES / "panel_demo.py",
                           root / "panel", "--binary", cli))
    freeze = max((root / "probe").glob("*.json"))
    check_writer(baseline, panel, json.loads(freeze.read_bytes()))
    return baseline, panel, snapshot(root)


def read_copy(run, cli, root, baseline, panel, original):
    """Each pair starts with the same bytes and gets its own disposable copy."""
    def review():
        folder = root / "panel"
        return json.loads(run(cli, "review", "report", "--store", folder / "store",
                              "--reference", folder / "ref.json", "--format", "json"))

    def regrade(grader, count):
        same(probe(run, cli, root, "regrade", "--grader", grader),
             {"grader": grader, "appended": count}, "regrade count")

    same(probe(run, cli, root, "baseline", *PERIOD), baseline, "frozen baseline")
    same(review(), panel, "panel report")
    require(snapshot(root) == original, "Reopening changed the evidence")

    previous = original
    for i, grader in enumerate(GRADES, 1):
        regrade(grader, len(CASES))
        updated = snapshot(root)
        added = updated.keys() - previous.keys()
        require(previous.items() <= updated.items() and len(added) == len(CASES)
                and all(p.parent == Path("probe") for p in added), "Regrading replaced evidence")
        regrade(grader, 0)
        # On these nine controls all three later graders preserve every checks-6 result.
        available = GRADES[:i]
        rows = [dict(r, available=[*r["available"], *available]) for r in baseline["attempts"]]
        same(probe(run, cli, root, "baseline", *PERIOD), dict(baseline, attempts=rows),
             "original grades or receipt")
        for selected in available:
            expected = dict(baseline, attempts=[dict(r, evaluated_with=selected) for r in rows])
            del expected["receipt"]
            same(probe(run, cli, root, "report", *PERIOD, "--grader", selected), expected,
                 f"{selected} grades")
        same(review(), panel, "reopened panel report")
        require(snapshot(root) == updated, "Repeat regrade or report changed evidence")
        previous = updated


def version(run, path):
    return run(path, "-I", "-c", "import platform; print(platform.python_version())").decode().strip()


def interpreters(run, paths):
    releases = [(version(run, p), p) for p in paths]
    minors = {v.rsplit(".", 1)[0] for v, _ in releases}
    require(len(minors) == len(releases) >= 2, "Use at least two distinct Python minor versions")
    return releases


def verify(work, wheel, paths):
    env = {"PATH": os.defpath, "HOME": str(work), "TMPDIR": str(work), "LC_ALL": "C.UTF-8",
           "PIP_NO_INDEX": "1", "PIP_CONFIG_FILE": os.devnull, "PIP_DISABLE_PIP_VERSION_CHECK": "1"}

    def run(*args):
        return subprocess.check_output(args, cwd=work, env=env, timeout=120)

    releases = interpreters(run, paths)
    require(wheel.is_file() and wheel.suffix == ".whl", "Select a local wheel file")
    local = shutil.copyfile(wheel, work / wheel.name)
    print(f"{local.name} SHA-256 {hashlib.sha256(local.read_bytes()).hexdigest()}", flush=True)
    installed = {}
    for i, (release, path) in enumerate(releases):
        venv = work / f"venv-{i}"
        run(path, "-I", "-m", "venv", "--without-pip", venv)
        require(version(run, venv / "bin/python") == release, "Wrong Python in fresh environment")
        pip = (sys.executable, "-I", "-m", "pip", "--no-cache-dir", "--python", venv)
        run(*pip, "install", "--no-index", "--no-deps", "-q", local)
        run(*pip, "check")
        cli = venv / "bin/stillonpar"
        installed[release] = cli
        print(f"Python {release} installed {run(cli, '--version').decode().strip()}", flush=True)

    for writer, cli in installed.items():
        root = work / f"writer-{writer}"
        baseline, panel, original = write(run, cli, root)
        print(f"Writer {writer} froze {baseline['receipt']}. 8 PASS, 1 FAIL, "
              "one serious dismissal corrected.", flush=True)
        for reader, binary in installed.items():
            with tempfile.TemporaryDirectory(dir=work) as tmp:
                copy = shutil.copytree(root, Path(tmp) / "copy")
                read_copy(run, binary, copy, baseline, panel, original)
                require(snapshot(root) == original, "Writer evidence changed")
            print(f"{writer} -> {reader} retained evidence. {', '.join(GRADES)} each appended 9 then 0.", flush=True)
    print(f"Verified {len(installed) ** 2} writer/reader pairs including same-version controls.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True, help="Trusted local StillOnPar wheel")
    parser.add_argument("--python", type=Path, required=True, action="append",
                        help="Trusted Python executable path. Repeat for each minor version.")
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="stillonpar-interchange-") as directory:
            verify(Path(directory), args.wheel, [p.absolute() for p in args.python])
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
