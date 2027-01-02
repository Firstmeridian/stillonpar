"""Upgrade four pinned local StillOnPar archives to the working tree, offline."""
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
RC2 = "0.1.0rc2"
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
    "2207f08693554f1297b8aa446c8047422c365ae9":
        ("731c614048b8fa4a44a60cc9ba5ecc0f020970bc0784b7a65a5735baf58ef6e5", RC2, "UNKNOWN"),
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


def same(expected, actual, path):
    """No schema changes between clean install, upgrade and reinstall."""
    compare(expected, actual, path)
    compare(actual, expected, path)


def digest(files):
    result = hashlib.sha256()
    for name, data in sorted(files.items()):
        result.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
    return result.hexdigest()


def archive(run, revision):
    expected, release, _ = BASES[revision]
    extras = ("acceptance/panel_demo.py", "acceptance/panel_case.json") if release in (RC1, RC2) else ()
    try:
        raw = run("git", "-C", ROOT, "--no-replace-objects", "-c", "protocol.allow=never",
                  "archive", "--format=zip", revision, "pyproject.toml", "LICENSE",
                  "src/stillonpar", "acceptance/demo.py", "acceptance/synthetic", *extras)
    except subprocess.CalledProcessError:
        raise RuntimeError(f"Local archive unavailable for {revision}. "
                           "Use a trusted checkout with all four commits. No fetch attempted.") from None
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


def check_package(root, files):
    """Catch stale code and missing package data even when the version string is correct."""
    prefix = "src/stillonpar/"
    expected = {k.removeprefix(prefix): v for k, v in files.items() if k.startswith(prefix)}
    installed = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*")
                 if p.is_file() and not (p.parent.name == "__pycache__" and p.suffix == ".pyc")}
    require(installed == expected, "Installed package differs from its source inputs")


def install(run, venv, wheel, release, files, *flags):
    if not flags:
        run(*PYTHON, "-m", "venv", "--without-pip", venv)
    python, cli = venv / "bin/python", venv / "bin/stillonpar"
    pip = (*PIP, "--python", venv)
    run(*pip, "install", "--no-index", "--no-deps", "-q", *flags, wheel)
    run(*pip, "check")
    meta = ("from importlib.metadata import distributions; "
            "print(*(d.version for d in distributions(name='stillonpar')))")
    require(run(python, "-I", "-c", meta).decode().strip() == release, "Wrong installed version")
    root, = (venv / "lib").glob("python*/site-packages/stillonpar")
    check_package(root, files)
    if release not in {version for _, version, _ in BASES.values()}:
        require(run(cli, "--version").decode().strip() == f"stillonpar {release}", "Wrong CLI")
    return python, cli


def check_cutoff(cases):
    require(sorted(c["action"] for c in cases) == ["FIX", "NOT_DELIVERED", "NOT_REPRODUCED",
                                                   "PASS", "RECOVER"], "Unexpected review actions")
    for case in cases:
        if case["action"] == "NOT_DELIVERED":
            require("withdrawal_cutoff" not in case and "withdrawal_evidence" not in case,
                    "Invented withdrawal cutoff for an undelivered response")
            continue
        compare({"withdrawal_cutoff": "declaration-1", "withdrawal_evidence": [
            {"id": "R2", "from": "U1", "until": "U2", "at_delivery": "before",
             "relative_to_response": "before", "status": "withdrawn"}]}, case, "withdrawal")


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
        same(dict(report, attempts=expected), current[name], name)
    first, retry = old["baseline"]["attempts"]
    original = current["checks-3"]
    compare({"frozen": True, "first": {"PASS": 1}, "additional": {"PASS": 1},
             "attempts": [{"trial": a["trial"], "attempt": a["attempt"], "grader": "checks-3",
                           "evaluated_with": "checks-3", "outcome": "PASS",
                           "turns": [{"status": initial}, {"status": "PASS"}]}
                          for a, initial in ((first, "UNKNOWN"), (retry, "PASS"))]},
            original, "original turns")
    first, retry = original["attempts"]
    for grade in NEW_GRADES:
        require(grade in current, f"Missing regrade for {grade}")
        attempts = [dict(first, evaluated_with=grade, outcome="UNKNOWN",
                         gap="missing or unassessable initial response"),
                    dict(retry, evaluated_with=grade)]
        same(dict(original, first={"UNKNOWN": 1}, attempts=attempts), current[grade], grade)


def reject_freeze_as_plan(run, cli, store, receipt):
    """A baseline receipt must never authorize a prospective comparison or a seal."""
    try:
        run(cli, "probe", "compare", "--store", store, "--plan", receipt, "--seal",
            "--format", "json", stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as error:
        require(error.returncode == 2 and b"no matching registered plan receipt" in error.stderr,
                "Freeze receipt rejected for an unexpected reason")
    else:
        raise RuntimeError("Accepted historical freeze as a prospective plan")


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
        reject_freeze_as_plan(run, cli, store, old["baseline"]["receipt"])
        if upgrade:
            same(old, saved(), "RC1 grades before regrading")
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
    grader = {2: "panel-accuracy-2", 6: "panel-accuracy-3"}.get(old["protocol"])
    require(grader is not None, "Unexpected archive protocol")
    compare({"reliability": {"grader": grader}}, old)
    expected = dict(old, reliability=dict(old["reliability"], grader="panel-accuracy-3"))
    compare(expected, current, "historical panel")
    compare({"version_gap": None, "followup": {"stage": "recorded", "reason": None,
             "candidate_count": 2, "independent_count": 0},
             "coverage": {role: {"basis": "complete", "total_pairs": 2, "checked_pairs": 2}
                          for role in ("G1A", "G1B", "G2", "G3", "G3-check")}}, current, "panel")


def check_comparison(old, current, receipts):
    """The old scorer could flag a decline even with all freezes after current collection."""
    compare({"comparison": "matched-8", "gaps": [], "signals": [
        {"task": "P01", "role": "worker", "dimension": "change", "baseline_frozen": True,
         "status": "RECHECK_DECLINE", "eligible": True, "matched": 8, "excluded": 0,
         "discordant": 8, "changes": {"PASS_TO_FAIL": 8}, "sign_p": 0.0078125}]}, old, "RC2")
    require(len(old["pairs"]) == len(receipts) == 8, "Incomplete RC2 comparison")
    for pair, period in zip(old["pairs"], receipts):
        compare({"baseline": period, "change": "PASS_TO_FAIL", "before": {"outcome": "PASS"},
                 "after": {"outcome": "FAIL"}}, pair, "RC2 pair")
    gaps = ["baseline frozen after current observation or collection",
            "no registered plan selected, exploratory analysis only"]
    expected = dict(old, comparison="matched-9", design="retrospective", freeze_order="after_current",
                    registration=None, plan_receipt=None, baseline_receipts=receipts,
                    gaps=gaps, chronology_gaps=gaps,
                    signals=[dict(old["signals"][0], eligible=False, planned=False, status="INSUFFICIENT",
                                  sign_p=None, alpha=None, net_change_pp=-100.0)])
    # The explanation changed with the comparator. The pairs are historical observations.
    limits = current.get("limits")
    require(isinstance(limits, str) and limits.strip() and limits != old["limits"],
            "Missing new comparison limits")
    same(dict(expected, limits=limits), current, "RC2 exploratory comparison")


def prepare_comparison(run, cli, folder):
    """Create a synthetic eight-pair counterexample using only the archived RC2 CLI."""
    store = folder / "probe"

    def probe(action, *args):
        return json.loads(run(cli, "probe", action, "--store", store, "--format", "json", *args))

    template = json.loads(run(cli, "probe", "plan", "--task", "P01", "--period", "b0",
                              "--engine", "engine-1", "--tools", "none", "--model", "synthetic",
                              "--environment", "offline", "--format", "json"))["record"]
    options = []
    for side, prefix, day, operator, outcome in (("baseline", "b", 1, ">=", "PASS"),
                                                ("current", "c", 2, ">", "FAIL")):
        for i in range(8):
            period = prefix + str(i)
            options.extend(("--" + side, period))
            trial = "synthetic-" + period
            answer = {"expression": f"enabled and value {operator} threshold"}
            turn = dict(template["turns"][0], delivered=True, session=trial, answer=answer)
            record = dict(template, period=period, trial=trial, status="complete", turns=[turn],
                          started=f"2026-12-0{day}T00:0{i}:00Z", elapsed_ms=100)
            path = folder / "demo" / f"{trial}.json"
            path.write_text(json.dumps(record))
            compare({"attempt": 1, "grader": "checks-9", "outcome": outcome, "trial": trial},
                    probe("import", "--input", path), period)

    frozen, receipts = {}, {}
    for i in range(8):
        period = f"b{i}"
        report = frozen[period] = probe("baseline", "--period", period)
        path = max(store.glob("*.json"))
        envelope = json.loads(path.read_bytes())
        event = envelope["event"]
        same({"kind": "baseline", "period": period, "at": event["at"]}, event, "RC2 freeze")
        compare({"receipt": envelope["digest"], "first": {"PASS": 1}, "frozen": True}, report)
        receipts[period] = dict(receipt=report["receipt"], at=event["at"], sequence=int(path.stem))
    old = probe("compare", *options)
    retained = snapshot(store)
    previous = None

    def replay():
        nonlocal previous
        require(snapshot(store) == retained, "Installation changed RC2 receipts")
        reject_freeze_as_plan(run, cli, store, frozen["b0"]["receipt"])
        for period, report in frozen.items():
            same(report, probe("baseline", "--period", period), period)
        current = probe("compare", *options)
        check_comparison(old, current, receipts)
        if previous is not None:
            same(previous, current, "reinstalled comparison")
        previous = current
        require(snapshot(store) == retained, "Reopening changed RC2 receipts")
        print("RC2 retained 8 late freezes and 8 PASS_TO_FAIL pairs. matched-8 RECHECK_DECLINE, "
              "matched-9 retrospective INSUFFICIENT, no sign test.", flush=True)

    return replay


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


def trial(run, folder, files, old_version, old_precision, candidate, version, sources, skill, clean):
    venv, demo = folder / "venv", folder / "demo"
    python, cli = install(run, venv, build(run, folder, files), old_version, files)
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
    args = (fixtures / "synthetic/evidence.json", demo)

    panel = folder / "panel"
    legacy, edited = folder / "legacy-skills", folder / "edited-skills"
    ledgers = old_version in (RC1, RC2)
    if ledgers:
        protocol = 2 if old_version == RC1 else 6
        if old_version == RC1:
            replay_probe = prepare_probe(run, cli, folder)
        else:
            replay_comparison = prepare_comparison(run, cli, folder)
        old_panel = json.loads(run(python, "-I", fixtures / "panel_demo.py", panel, "--binary", cli))
        compare({"allow_external": False, "protocol": protocol,
                 "reliability": {"adjudication": {"serious_dismissals": 1}}}, old_panel)
        require(len(old_panel["notes"]) == len(old_panel["findings"]) == 2,
                "Missing historical findings or corrections")
        old_skill = {Path(k).name: v for k, v in files.items() if k.startswith("src/stillonpar/skill/")}
        install_skill(run, cli, legacy, old_skill)
        install_skill(run, cli, edited, old_skill)
        local_skill = {**old_skill, "SKILL.md": old_skill["SKILL.md"] + b"\nSynthetic local edit.\n"}
        (edited / "stillonpar/SKILL.md").write_bytes(local_skill["SKILL.md"])
    retained = fixtures, demo, panel, legacy, edited
    before = snapshot(*retained)
    previous = reports(run, cli, *args, old_precision)
    require(snapshot(*retained) == before, "Legacy audit changed the inputs")
    reference = reports(run, clean, *args, "UNKNOWN")
    check_cutoff(reference["review"]["json"]["cases"])
    compare(previous, reference)
    require(snapshot(*retained) == before, "Clean install changed the inputs")
    print(f"{folder.name} {old_version} precision D {old_precision}, N PASS", flush=True)
    root = folder / "skills"
    for flag in ("--upgrade", "--force-reinstall"):
        upgrade = flag == "--upgrade"
        install(run, venv, candidate, version, sources, flag)
        current = reports(run, cli, *args, "UNKNOWN")
        same(reference, current, "clean install reports")
        if ledgers:
            if old_version == RC1:
                replay_probe(upgrade)
            else:
                replay_comparison()
            current_panel = json.loads(run(cli, "review", "report", "--store", panel / "store",
                                           "--reference", panel / "ref.json", "--format", "json"))
            check_panel(old_panel, current_panel)
            fresh = folder / "fresh-panel"
            if upgrade:
                run(cli, "review", "init", "--store", fresh, "--input", fixtures / "panel_case.json")
                preserved_panel = current_panel
                fresh_bytes = snapshot(fresh)
            fresh_panel = json.loads(run(cli, "review", "report", "--store", fresh, "--format", "json"))
            compare({"protocol": 6, "followup": {"stage": "blocked", "candidate_count": 0,
                                                "independent_count": 0}}, fresh_panel)
            if upgrade:
                preserved_fresh = fresh_panel
            else:
                same(preserved_panel, current_panel, "reinstalled panel")
                same(preserved_fresh, fresh_panel, "new panel after reinstall")
            require(snapshot(fresh) == fresh_bytes, "New review evidence changed")
            status = install_skill(run, cli, legacy, skill, old_skill)
            changed = install_skill(run, cli, edited, skill, local_skill)
            require(changed == "refused", "Expected a differing Skill installation")
            print(f"{flag} protocol {protocol} replayed, new round protocol 6. {old_version} Skill {status}, "
                  "edited copy refused.", flush=True)
        install_skill(run, cli, root, skill, None if upgrade else skill)
        require(snapshot(*retained) == before, "Retained inputs changed")
    print(f"{version} upgrade and reinstall passed. Precision D UNKNOWN, N PASS. "
          "All four reports match clean install. Unchanged inputs, pip check and bilingual Skill passed.",
          flush=True)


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
    require(version not in {release for _, release, _ in BASES.values()},
            "The upgrade candidate must use a version distinct from the historical wheels")
    # Identify each build before pip prints its diagnostics.
    print(f"Building current candidate {version}", file=sys.stderr, flush=True)
    candidate = build(run, work / "candidate", files)
    print(f"Candidate {candidate.name} input SHA-256 {digest(files)}", flush=True)
    _, clean = install(run, work / "clean", candidate, version, files)
    install_skill(run, clean, work / "clean-skills", skill)
    print(f"Clean installation of {version} matched all package files and both Skill documents.", flush=True)
    for ref, data in history.items():
        print(f"Building pinned {BASES[ref][1]} at {ref}", file=sys.stderr, flush=True)
        trial(run, work / ref, data, *BASES[ref][1:], candidate, version, files, skill, clean)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="stillonpar-upgrade-") as tmp:
            verify(Path(tmp))
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
