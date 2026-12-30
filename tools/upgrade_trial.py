"""Upgrade three pinned local StillOnPar archives to the working tree, offline."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import zipfile

ROOT = Path(__file__).resolve().parents[1]
RC1 = "0.1.0rc1"
NEW_GRADES = ("checks-4", "checks-5", "checks-6", "checks-7", "checks-8", "checks-9")
# The two dev0 wheels have the same filename. Pin their inputs independently,
# including the synthetic driver, and never share a wheel or pip cache.
BASES = {
    "f75057c615e389b98d41b676ebb3e8369d0db0e3":
        ("defa3fadf24c7ac82f1965c05704d8aa0366374fe077a68fe0828c92bc7905d8", "0.1.0.dev0", "PASS"),
    "3e752a65166f063f19af6700e851567c63cf0c48":
        ("ec6d5ca8936d2b098fc3087be309eae9656d9d6475a6e43b8277479274653c35", "0.1.0.dev0", "UNKNOWN"),
    "710559d1d062e3983bea31c3d11fc9ebc805b84d":
        ("4ad2b7d8abf84fbe3e5c29a28f197c2871ec7ff4032a0b46db66dde319fc4baa", RC1, "UNKNOWN"),
}
PYTHON = (sys.executable, "-I")
PIP = (*PYTHON, "-m", "pip", "--no-cache-dir")


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def compare(old, new, path="$"):
    """A compatible JSON response can add fields but cannot drop or retype them."""
    require(type(old) is type(new), f"Changed type at {path}")
    if isinstance(old, dict):
        for key, value in old.items():
            require(key in new, f"Missing {path}.{key}")
            compare(value, new[key], f"{path}.{key}")
    elif isinstance(old, list):
        require(len(old) == len(new), f"Changed length at {path}")
        for i, (a, b) in enumerate(zip(old, new)):
            compare(a, b, f"{path}[{i}]")
    else:
        require(old == new, f"Changed value at {path}")


def digest(files):
    result = hashlib.sha256()
    for name, data in sorted(files.items()):
        result.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
    return result.hexdigest()


def archive(run, revision):
    expected, release, _ = BASES[revision]
    extras = ("acceptance/panel_demo.py", "acceptance/panel_case.json") if release == RC1 else ()
    try:
        raw = run("git", "-C", ROOT, "--no-replace-objects", "-c", "protocol.allow=never",
                  "archive", "--format=zip", revision, "pyproject.toml", "LICENSE",
                  "src/stillonpar", "acceptance/demo.py", "acceptance/synthetic", *extras)
    except subprocess.CalledProcessError:
        raise RuntimeError(f"Local archive unavailable for {revision}. "
                           "Use a trusted checkout with all three commits. No fetch attempted.") from None
    with zipfile.ZipFile(io.BytesIO(raw)) as package:
        files = {name: package.read(name) for name in package.namelist() if not name.endswith("/")}
    require(digest(files) == expected, f"Unexpected archive content at {revision}")
    return files


def build(run, folder, files):
    source = folder / "source"
    for name, data in files.items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    run(*PIP, "wheel", "--no-build-isolation", "--no-index", "--no-deps", "-q",
        "--wheel-dir", folder, source)
    wheel, = folder.glob("*.whl")
    return wheel


def reports(run, cli, evidence, demo, expected):
    index, review, repo = demo / "codex/index.json", demo / "review.json", demo / "repo"
    commands = {
        "example": ("audit", "--input", evidence),
        "history": ("history", "--index", index, "--links", review),
        "versions": ("versions", "--repo", repo, "--input", review),
        "review": ("audit", "--index", index, "--repo", repo, "--input", review,
                   "--since", "2026-12-29", "--until", "2026-12-30", "--timezone", "Asia/Taipei"),
    }
    results = {}
    for name, args in commands.items():
        data = json.loads(run(cli, *args, "--format", "json"))
        results[name] = {"json": data, "text": run(cli, *args)}
    for name, size in (("example", 4), ("review", 5)):
        report = results[name]["json"]
        compare({"format": "stillonpar-report-1", "rules": "field-checks-1"}, report)
        require(len(report["cases"]) == size, f"Incomplete {name} report")
    counter = json.loads(run(cli, "audit", "--input", demo / "precision.json", "--format", "json"))
    compare({"D": expected, "N": "PASS"}, counter["cases"][0]["verdicts"], "precision")
    return results


def snapshot(*roots):
    return {p: p.read_bytes() for root in roots for p in root.rglob("*") if p.is_file()}


def check_probe(old, current):
    """Only the available grade list may grow in any previous report."""
    for name, report in old.items():
        expected = [dict(a, available=[*a["available"], *NEW_GRADES]) for a in report["attempts"]]
        compare(dict(report, attempts=expected), current[name], name)
    first, retry = old["baseline"]["attempts"]
    for grade in NEW_GRADES:
        require(grade in current, f"Missing regrade for {grade}")
        compare({"frozen": True, "first": {"UNKNOWN": 1}, "additional": {"PASS": 1},
                 "attempts": [{"trial": a["trial"], "attempt": a["attempt"], "grader": "checks-3",
                               "evaluated_with": grade, "outcome": outcome,
                               "turns": [{"status": outcome}, {"status": "PASS"}]}
                              for a, outcome in ((first, "UNKNOWN"), (retry, "PASS"))]},
                current[grade], grade)


def prepare_probe(run, cli, folder):
    """Collect a synthetic incomplete P02 answer and a complete retry under RC1."""
    store = folder / "probe"
    period = ("--period", "offline")

    def probe(action, *args):
        return json.loads(run(cli, "probe", action, "--store", store, "--format", "json", *args))

    def saved(*extra):
        return {"baseline": probe("baseline", *period),
                **{g: probe("report", *period, "--grader", g)
                   for g in ("checks-1", "checks-2", "checks-3", *extra)}}

    complete = {"expression": "json.dumps(dict(version=1,tags=list(dict.fromkeys(tags))))"}
    final = {"expression": "json.dumps(dict(version=1,tags=tags))"}
    for i, initial in enumerate(({}, complete), 1):
        plan = json.loads(run(cli, "probe", "plan", "--task", "P02", *period, "--format", "json"))
        record = plan["record"]
        record.update(status="complete", started=f"2026-12-01T00:0{i}:00Z", elapsed_ms=100)
        for turn, answer in zip(record["turns"], (initial, final), strict=True):
            turn.update(session=f"synthetic-{i}", delivered=True, answer=answer)
        path = folder / "demo" / f"attempt-{i}.json"
        path.write_text(json.dumps(record))
        compare({"attempt": i, "grader": "checks-3", "outcome": "PASS"},
                probe("import", "--input", path))
    for grader in ("checks-1", "checks-2"):
        compare({"appended": 2, "grader": grader}, probe("regrade", "--grader", grader))
    old = saved()
    for name, report in old.items():
        compare({"frozen": True, "first": {"PASS": 1}, "additional": {"PASS": 1}}, report, name)
    require(old["baseline"].get("receipt"), "No RC1 baseline receipt")
    retained = snapshot(store)

    def replay(upgrade):
        nonlocal retained
        require(snapshot(store) == retained, "Installation changed the probe ledger")
        if upgrade:
            compare(old, saved(), "RC1 grades before regrading")
        else:
            check_probe(old, saved(*NEW_GRADES))
        require(snapshot(store) == retained, "Reopening changed the probe ledger")
        added = 2 if upgrade else 0
        for grade in NEW_GRADES:
            compare({"grader": grade, "appended": added}, probe("regrade", "--grader", grade))
        check_probe(old, saved(*NEW_GRADES))
        updated = snapshot(store)
        require(retained.items() <= updated.items()
                and len(updated) == len(retained) + added * len(NEW_GRADES),
                "Regrading replaced or duplicated probe evidence")
        retained = updated
        print(f"RC1 receipt and grades retained. Each of {', '.join(NEW_GRADES)} appended {added}, "
              "first UNKNOWN, retry PASS.", flush=True)

    return replay


def check_panel(old, current):
    compare({"protocol": 2, "reliability": {"grader": "panel-accuracy-2"}}, old)
    expected = dict(old, reliability=dict(old["reliability"], grader="panel-accuracy-3"))
    compare(expected, current, "RC1 panel")


def install_skill(run, cli, root, skill, existing=None):
    target = root / "stillonpar"
    cmd = (cli, "skill", "install", "--root", root, "--format", "json")

    def verify_files(expected):
        if expected is None:
            require(not root.exists(), "Unexpected Skill installation before confirmation")
        else:
            require(not target.is_symlink() and target.is_dir()
                    and all(not p.is_symlink() and p.is_file() for p in target.iterdir())
                    and {p.name: p.read_bytes() for p in target.iterdir()} == expected,
                    "Installed Skill differs from the expected bilingual bundle")

    verify_files(existing)
    plan = json.loads(run(*cmd))
    compare({"status": "preview", "directory": str(target)}, plan)
    require(plan["files"] == {k: v.decode() for k, v in skill.items()}, "Wrong Skill preview")
    verify_files(existing)
    confirm = (*cmd, "--confirm", plan["id"])
    if existing is not None and existing != skill:
        try:
            run(*confirm, stderr=subprocess.PIPE)
        except subprocess.CalledProcessError as error:
            require(error.returncode == 2 and b"existing skill differs" in error.stderr,
                    "Skill confirmation failed for an unexpected reason")
        else:
            raise RuntimeError("Accepted replacement of a different Skill")
        verify_files(existing)
        return "refused"
    status = "installed" if existing is None else "unchanged"
    compare({"status": status, "id": plan["id"]}, json.loads(run(*confirm)))
    verify_files(skill)
    return status


def trial(run, folder, files, old_version, old_precision, candidate, version, skill):
    venv, demo = folder / "venv", folder / "demo"
    run(*PYTHON, "-m", "venv", "--without-pip", venv)
    python, cli = venv / "bin/python", venv / "bin/stillonpar"
    pip = (*PIP, "--python", venv)

    def install(wheel, release, *flags):
        run(*pip, "install", "--no-index", "--no-deps", "-q", *flags, wheel)
        run(*pip, "check")
        meta = ("from importlib.metadata import distributions; "
                "print(*(d.version for d in distributions(name='stillonpar')))")
        require(run(python, "-I", "-c", meta).decode().strip() == release, "Wrong installed version")

    install(build(run, folder, files), old_version)
    fixtures = folder / "source/acceptance"
    run(python, "-I", fixtures / "demo.py", demo)
    # Regression control: the original handoff rounded the first number to zero.
    (demo / "precision.json").write_text(json.dumps({
        "format": "example-1", "turns": [{"id": "start"}],
        "requirements": [{"id": "value", "from": "start", "check": "sequence_equals",
                          "field": "items", "value": [0.0]}],
        "cases": [{"id": "roundtrip", "snapshots": {
            "D": {"commit": "sent", "output_json": '{"items":[1e-999]}'},
            "N": {"commit": "now", "output_json": '{"items":[0.0]}'}}}]}))
    args = (run, cli, fixtures / "synthetic/evidence.json", demo)

    panel = folder / "panel"
    legacy, edited = folder / "legacy-skills", folder / "edited-skills"
    if old_version == RC1:
        replay_probe = prepare_probe(run, cli, folder)
        old_panel = json.loads(run(python, "-I", fixtures / "panel_demo.py", panel, "--binary", cli))
        compare({"allow_external": False, "protocol": 2,
                 "reliability": {"adjudication": {"serious_dismissals": 1}}}, old_panel)
        require(len(old_panel["notes"]) == len(old_panel["findings"]) == 2,
                "Missing RC1 findings or corrections")
        old_skill = {Path(k).name: v for k, v in files.items() if k.startswith("src/stillonpar/skill/")}
        install_skill(run, cli, legacy, old_skill)
        install_skill(run, cli, edited, old_skill)
        local_skill = {**old_skill, "SKILL.md": old_skill["SKILL.md"] + b"\nSynthetic local edit.\n"}
        (edited / "stillonpar/SKILL.md").write_bytes(local_skill["SKILL.md"])
    retained = fixtures, demo, panel, legacy, edited
    before = snapshot(*retained)
    previous = reports(*args, old_precision)
    require(snapshot(*retained) == before, "Legacy audit changed the inputs")
    print(f"{folder.name} {old_version} precision D {old_precision}, N PASS", flush=True)
    root = folder / "skills"
    for flag in ("--upgrade", "--force-reinstall"):
        upgrade = flag == "--upgrade"
        install(candidate, version, flag)
        require(run(cli, "--version").decode().strip() == f"stillonpar {version}", "Wrong CLI")
        current = reports(*args, "UNKNOWN")
        compare(previous, current)
        previous = current
        if old_version == RC1:
            replay_probe(upgrade)
            current_panel = run(cli, "review", "report", "--store", panel / "store",
                                "--reference", panel / "ref.json", "--format", "json")
            check_panel(old_panel, json.loads(current_panel))
            fresh = folder / "fresh-panel"
            if upgrade:
                run(cli, "review", "init", "--store", fresh, "--input", fixtures / "panel_case.json")
            compare({"protocol": 6}, json.loads(run(cli, "review", "report", "--store", fresh,
                                                    "--format", "json")))
            status = install_skill(run, cli, legacy, skill, old_skill)
            changed = install_skill(run, cli, edited, skill, local_skill)
            require(changed == "refused", "Expected a differing Skill installation")
            print(f"{flag} protocol 2 replayed, new round protocol 6. RC1 Skill {status}, "
                  "edited copy refused.", flush=True)
        install_skill(run, cli, root, skill, None if upgrade else skill)
        require(snapshot(*retained) == before, "Retained inputs changed")
    print(f"{version} upgrade and reinstall passed. Precision D UNKNOWN, N PASS. "
          "Four reports, unchanged inputs, pip check and bilingual Skill passed.", flush=True)


def verify(work):
    env = {"PATH": os.defpath, "HOME": str(work), "LC_ALL": "C.UTF-8", "PIP_NO_INDEX": "1",
           "PIP_CONFIG_FILE": os.devnull, "PIP_DISABLE_PIP_VERSION_CHECK": "1",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_NO_LAZY_FETCH": "1"}

    def run(*args, **options):
        return subprocess.check_output(args, cwd=work, env=env, **options)

    history = {ref: archive(run, ref) for ref in BASES}
    paths = [ROOT / "pyproject.toml", ROOT / "LICENSE", *(ROOT / "src/stillonpar").rglob("*.py")]
    paths.extend(ROOT / "src/stillonpar/skill" / name for name in ("SKILL.md", "SKILL_ZH.md"))
    files = {p.relative_to(ROOT).as_posix(): p.read_bytes() for p in paths}
    skill = {Path(k).name: v for k, v in files.items() if k.endswith(".md")}
    version = tomllib.loads(files["pyproject.toml"].decode())["project"]["version"]
    # Identify each build before pip prints its diagnostics.
    print(f"Building current candidate {version}", file=sys.stderr, flush=True)
    candidate = build(run, work / "candidate", files)
    print(f"Candidate {candidate.name} input SHA-256 {digest(files)}", flush=True)
    for ref, data in history.items():
        print(f"Building pinned {BASES[ref][1]} at {ref}", file=sys.stderr, flush=True)
        trial(run, work / ref, data, *BASES[ref][1:], candidate, version, skill)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="stillonpar-upgrade-") as tmp:
            verify(Path(tmp))
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
