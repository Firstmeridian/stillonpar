"""Upgrade two pinned local StillOnPar archives to the working tree, offline."""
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
# The two dev0 wheels have the same filename. Pin their inputs independently,
# including the synthetic driver, and never share a wheel or pip cache.
BASES = {
    "f75057c615e389b98d41b676ebb3e8369d0db0e3":
        ("defa3fadf24c7ac82f1965c05704d8aa0366374fe077a68fe0828c92bc7905d8", "PASS"),
    "3e752a65166f063f19af6700e851567c63cf0c48":
        ("ec6d5ca8936d2b098fc3087be309eae9656d9d6475a6e43b8277479274653c35", "UNKNOWN"),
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
    expected, _ = BASES[revision]
    try:
        raw = run("git", "-C", ROOT, "--no-replace-objects", "-c", "protocol.allow=never",
                  "archive", "--format=zip", revision, "pyproject.toml", "LICENSE",
                  "src/stillonpar", "acceptance/demo.py", "acceptance/synthetic")
    except subprocess.CalledProcessError:
        raise RuntimeError(f"Local archive unavailable for {revision}. "
                           "Use a trusted checkout with both commits. No fetch attempted.") from None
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


def trial(run, folder, files, old_precision, candidate, version, skill):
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

    install(build(run, folder, files), "0.1.0.dev0")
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

    def inputs():
        return {p: p.read_bytes() for root in (fixtures, demo)
                for p in root.rglob("*") if p.is_file()}

    before = inputs()
    previous = reports(*args, old_precision)
    require(inputs() == before, "Legacy audit changed the inputs")
    print(f"{folder.name} 0.1.0.dev0 precision D {old_precision}, N PASS", flush=True)
    root = folder / "skills"
    cmd = (cli, "skill", "install", "--root", root, "--format", "json")
    for flag, status in (("--upgrade", "installed"), ("--force-reinstall", "unchanged")):
        install(candidate, version, flag)
        require(run(cli, "--version").decode().strip() == f"stillonpar {version}", "Wrong CLI")
        current = reports(*args, "UNKNOWN")
        compare(previous, current)
        previous = current
        require(inputs() == before, "Audit inputs changed")
        plan = json.loads(run(*cmd))
        require(plan["status"] == "preview" and (status != "installed" or not root.exists()),
                "Missing or unexpected Skill preview")
        result = json.loads(run(*cmd, "--confirm", plan["id"]))
        require(result["status"] == status, "Unexpected Skill installation status")
        require({p.name: p.read_bytes() for p in (root / "stillonpar").iterdir()} == skill,
                "Installed Skill differs from the bilingual source bundle")
    print(f"{version} upgrade and reinstall passed. Precision D UNKNOWN, N PASS. "
          "Four reports, unchanged inputs, pip check and bilingual Skill passed.", flush=True)


def verify(work):
    env = {"PATH": os.defpath, "HOME": str(work), "LC_ALL": "C.UTF-8", "PIP_NO_INDEX": "1",
           "PIP_CONFIG_FILE": os.devnull, "PIP_DISABLE_PIP_VERSION_CHECK": "1",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_NO_LAZY_FETCH": "1"}

    def run(*args):
        return subprocess.check_output(args, cwd=work, env=env)

    history = {ref: archive(run, ref) for ref in BASES}
    paths = [ROOT / "pyproject.toml", ROOT / "LICENSE", *(ROOT / "src/stillonpar").rglob("*.py")]
    paths.extend(ROOT / "src/stillonpar/skill" / name for name in ("SKILL.md", "SKILL_ZH.md"))
    files = {p.relative_to(ROOT).as_posix(): p.read_bytes() for p in paths}
    skill = {Path(k).name: v for k, v in files.items() if k.endswith(".md")}
    version = tomllib.loads(files["pyproject.toml"].decode())["project"]["version"]
    candidate = build(run, work / "candidate", files)
    print(f"Candidate {candidate.name} input SHA-256 {digest(files)}", flush=True)
    for ref, data in history.items():
        trial(run, work / ref, data, BASES[ref][1], candidate, version, skill)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="stillonpar-upgrade-") as tmp:
            verify(Path(tmp))
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
