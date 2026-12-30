"""Build without a network, install in a fresh environment, test the installed CLI."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def build_wheel(run, tmp, *, extra_manifest_entry=False):
    # Build a clean copy so that stale build directories cannot mask omitted files.
    source = tmp / "package"
    source.mkdir(parents=True)
    for name in ("pyproject.toml", "LICENSE"):
        shutil.copy2(ROOT / name, source)
    shutil.copytree(ROOT / "src/stillonpar", source / "src/stillonpar",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    if extra_manifest_entry:
        # Exercise setuptools discovery in a separate build, never the install candidate.
        extra = Path("src/stillonpar/skill/manifest-only.md")
        (source / extra).parent.chmod(0o700)
        with (source / extra).open("x", encoding="utf-8") as marker:
            marker.write("Synthetic build input")
        (source / "MANIFEST.in").write_text(f"include {extra}\n", encoding="utf-8")
    run(sys.executable, "-m", "pip", "wheel", "--no-build-isolation",
        "--no-deps", "--no-index", "--no-cache-dir", "-q", "--wheel-dir", tmp, source)
    wheel, = tmp.glob("*.whl")
    with zipfile.ZipFile(wheel) as archive:
        assets = {"stillonpar/skill/SKILL.md", "stillonpar/skill/SKILL_ZH.md"}
        if not assets <= set(archive.namelist()):
            raise RuntimeError("Missing bilingual Skill")
        for name in archive.namelist():
            if name in assets:
                if archive.read(name) != (ROOT / "src" / name).read_bytes():
                    raise RuntimeError("Packaged Skill does not match the source")
                continue
            if name.split("/")[0].endswith(".dist-info"):
                continue
            if not name.startswith("stillonpar/") or not name.endswith(".py"):
                raise RuntimeError(f"Unexpected wheel member {name}")
    return wheel


def verify(tmp):
    env = {key: value for key, value in os.environ.items()
           if key not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
    env.update(PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1", PYTHONNOUSERSITE="1")

    def run(*argv, stdout=None):
        subprocess.run(argv, cwd=tmp, env=env, check=True, stdout=stdout)

    run(sys.executable, ROOT / "tools/check_docs.py")
    run(sys.executable, ROOT / "acceptance/check_example.py")
    wheel = build_wheel(run, tmp / "clean")
    build_wheel(run, tmp / "control", extra_manifest_entry=True)
    print("Both wheels kept the bilingual Skill and excluded undeclared data.", flush=True)

    venv = tmp / "venv"
    run(sys.executable, "-m", "venv", "--without-pip", venv)
    run(sys.executable, "-m", "pip", "--python", venv, "install", "-q",
        "--no-index", "--no-deps", wheel)
    binary = venv / "bin/stillonpar"
    python = venv / "bin/python"
    env["STILLONPAR_BIN"] = str(binary)
    run(binary, "--help")
    for command in ("audit", "history", "versions", "snapshot", "review", "probe",
                    "prepare", "skill", "copilot"):
        run(binary, command, "--help")
    run(python, "-I", "-m", "unittest", "discover", "-s", ROOT / "tests", "-v")
    # Study replay uses only the installed product and preselected public data.
    env["PATH"] = str(binary.parent) + os.pathsep + os.defpath
    run(python, "-I", "-B", ROOT / "acceptance/linked/replay.py")
    run(python, "-I", "-B", ROOT / "tools/verify_studies.py")

    # A separate final check supplies no answers, repo paths, Git or Codex.
    # This audit hook detects accidental dependencies. It is not a sandbox.
    inp = tmp / "sample.json"
    shutil.copyfile(ROOT / "acceptance/synthetic/evidence.json", inp)
    guard = """
import sys
from pathlib import Path
def check(event, args):
    if event.startswith('socket.') or event in ('subprocess.Popen', 'os.system'):
        raise RuntimeError('unexpected network or external command')
    if event == 'open' and isinstance(args[0], (str, bytes)):
        path = Path(__import__('os').fsdecode(args[0])).resolve()
        if not any(path.is_relative_to(d) for d in (Path(sys.prefix), Path(sys.base_prefix))) and path != Path('sample.json').resolve():
            raise RuntimeError('unexpected read outside the isolated inputs')
sys.addaudithook(check)
from stillonpar.cli import main
raise SystemExit(main(['audit','--input','sample.json','--format','json']))
"""
    result = subprocess.check_output([python, "-I", "-B", "-c", guard], cwd=tmp,
                                     env={"PATH": "", "HOME": str(tmp), "LC_ALL": "C.UTF-8"})
    expected = json.loads((ROOT / "acceptance/expected/observations.json").read_text())
    seen = {row["id"]: row["verdicts"] for row in json.loads(result)["cases"]}
    if seen != {k: {s: v[s] for s in ("D", "N")} for k, v in expected.items()}:
        raise RuntimeError("Incorrect results from installed product")
    print(f"Verified {wheel.name} outside the source tree. Isolated audit matched all four cases.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="stillonpar-check-") as directory:
        verify(Path(directory))
