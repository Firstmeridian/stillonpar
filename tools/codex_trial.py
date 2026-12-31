"""Opt-in local Codex App Server trial using only invented legacy history."""
import argparse
import ctypes
from datetime import datetime, timezone
import errno
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
THREAD = "01a2bd5c-b438-7000-8000-000000000001"
START = 1798473300
PREVIEW = {
    "mode": "preview",
    "runtime": "Linux system libseccomp.so.2, trusted codex, Python 3.11+ and Git",
    "scope": "Fresh HOME and CODEX_HOME, temporary Skill installation, synthetic Git demo and two invented turns",
    "access": "No inherited provider credentials, new sockets blocked, no model turn requested",
    "requests": ["initialize", "initialized", "skills/list", "thread/read", "thread/turns/list", "thread/items/list"],
    "next": "Run again with --run to invoke the installed codex app-server --stdio.",
}


def offline():
    """Install an inherited Linux filter before starting any external program."""
    sec = ctypes.CDLL("libseccomp.so.2")
    sec.seccomp_init.argtypes = [ctypes.c_uint32]
    sec.seccomp_init.restype = ctypes.c_void_p
    sec.seccomp_release.argtypes = [ctypes.c_void_p]
    sec.seccomp_release.restype = None
    sec.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    sec.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    sec.seccomp_load.argtypes = [ctypes.c_void_p]
    # SCMP_ACT_ALLOW and SCMP_ACT_ERRNO(EPERM) from seccomp.h
    ctx = sec.seccomp_init(0x7fff0000)
    if not ctx:
        raise RuntimeError("No seccomp context")
    try:
        for syscall in (b"socket", b"connect", b"io_uring_setup"):
            number = sec.seccomp_syscall_resolve_name(syscall)
            if number < 0 or sec.seccomp_rule_add(ctx, 0x00050000 | errno.EPERM, number, 0):
                raise RuntimeError("Cannot install network rules")
        if sec.seccomp_load(ctx):
            raise RuntimeError("Cannot load network guard")
    finally:
        sec.seccomp_release(ctx)
    try:
        with socket.socket():
            raise RuntimeError("Network guard check failed")
    except PermissionError:
        pass


def seed(home, repo, version):
    def stamp(offset):
        dt = datetime.fromtimestamp(START + offset, timezone.utc)
        return dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")

    meta = dict(id=THREAD, session_id=THREAD, timestamp=stamp(0), cwd=str(repo),
                originator="codex", cli_version=version.split()[-1], model_provider="openai",
                source="cli", history_mode="legacy")
    rows = [dict(timestamp=stamp(0), type="session_meta", payload=meta)]

    def event(offset, kind, **fields):
        rows.append(dict(timestamp=stamp(offset), type="event_msg", payload=dict(type=kind, **fields)))

    messages = [(0, 45, "version=1, trim=1", "I will check it."),
                (280, 370, 'withdraw trim. tags=["a","a","B"]', "Delivered.")]
    for n, (start, end, prompt, reply) in enumerate(messages, 1):
        turn = f"01a2bd60-fde0-7000-8000-{n:012}"
        event(start, "task_started", turn_id=turn, started_at=START + start, model_context_window=None)
        event(start + 1, "user_message", message=prompt)
        event(end - 1, "agent_message", message=reply, phase="final_answer")
        event(end, "task_complete", turn_id=turn, started_at=START + start,
              completed_at=START + end, last_agent_message=reply, duration_ms=(end - start) * 1000)
    dt = datetime.fromtimestamp(START, timezone.utc)
    folder = home / "sessions" / dt.strftime("%Y/%m/%d")
    folder.mkdir(parents=True)
    path = folder / f"rollout-{dt.strftime('%Y-%m-%dT%H-%M-%S')}-{THREAD}.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def exchange(proc, directory, version):
    counter = 0

    def request(method, params, notify=False):
        nonlocal counter
        counter += 1
        msg = dict(method=method, params=params)
        if not notify:
            msg["id"] = counter
        proc.stdin.write(json.dumps(msg) + "\n")
        proc.stdin.flush()
        if notify:
            return None
        for line in proc.stdout:
            response = json.loads(line)
            if response.get("id") == counter and "method" not in response:
                return response
        raise RuntimeError("Unexpected end of local server output")

    request("initialize", dict(clientInfo=dict(name="stillonpar_local_test", version="1.0.0"),
                               capabilities=dict(experimentalApi=True)))["result"]
    request("initialized", {}, notify=True)
    scopes = request("skills/list", dict(cwds=[str(directory)], forceReload=True))["result"]["data"]
    found = [skill for scope in scopes for skill in scope["skills"]
             if skill["name"] == "stillonpar" and skill["enabled"]]
    expected = directory.parent / "home/.agents/skills/stillonpar/SKILL.md"
    if len(found) != 1 or Path(found[0]["path"]).resolve() != expected.resolve():
        raise RuntimeError("Installed Skill not discovered by the local server")
    meta = request("thread/read", dict(threadId=THREAD, includeTurns=False))["result"]
    if meta["thread"]["id"] != THREAD:
        raise RuntimeError("Metadata did not match the selected thread")
    index = dict(format="stillonpar-codex-pages-1", source=version,
                 method="thread/turns/list", pages=[])
    cursor = None
    for n in range(2):
        params = dict(threadId=THREAD, itemsView="full", sortDirection="desc", limit=1, cursor=cursor)
        page = request("thread/turns/list", params)["result"]
        filename = f"page-{n}.json"
        (directory / filename).write_text(json.dumps(page), encoding="utf-8")
        index["pages"].append(dict(file=filename, params=params))
        cursor = page["nextCursor"]
        if len(page["data"]) != 1 or bool(cursor) != (n == 0):
            raise RuntimeError("Local API did not return two complete pages")
    (directory / "index.json").write_text(json.dumps(index), encoding="utf-8")
    item = request("thread/items/list", dict(threadId=THREAD, turnId=page["data"][0]["id"], limit=1))
    return item.get("error", {}).get("code")


def run_server(binary, env, directory, version):
    def timeout(*args):
        raise TimeoutError

    proc = subprocess.Popen([binary, "app-server", "--stdio", "-c", "analytics.enabled=false",
                             "-c", "check_for_update_on_startup=false"],
                            env=env, cwd=directory, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True, start_new_session=True)
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(30)
    try:
        return exchange(proc, directory, version)
    finally:
        signal.alarm(0)
        proc.stdin.close()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait(timeout=3)
        proc.stdout.close()


def trial(root, binary, *, installed=False):
    start = time.perf_counter()
    home, codex, local = (root / name for name in ("home", "codex", "work"))
    for path in (home, codex, local):
        path.mkdir(mode=0o700)
    env = dict(PATH=os.defpath, HOME=str(home), CODEX_HOME=str(codex), LC_ALL="C.UTF-8",
               TERM="dumb", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

    def call(*args):
        return subprocess.run(args, env=env, cwd=local, capture_output=True, text=True,
                              check=True, timeout=30).stdout

    version = call(binary, "--version").strip()
    if not re.fullmatch(r"codex-cli [0-9][A-Za-z0-9.+-]{0,60}", version):
        raise RuntimeError("Cannot identify the installed Codex version")
    package = (call(sys.executable, "-I", "-B", "-m", "stillonpar", "--version").strip()
               if installed else None)
    sample = root / "demo"
    call(sys.executable, "-I", ROOT / "acceptance/demo.py", sample)
    repo = sample / "repo"
    rollout = seed(codex, repo, version)
    original = rollout.read_bytes()
    calls = 0

    def cli(*args):
        nonlocal calls
        calls += 1
        if installed:
            return json.loads(call(sys.executable, "-I", "-B", "-m", "stillonpar",
                                   *args, "--format", "json"))
        entry = ("import sys\nsys.path.insert(0, sys.argv.pop(1))\n"
                 "from stillonpar.cli import main\nraise SystemExit(main())")
        return json.loads(call(sys.executable, "-I", "-B", "-c", entry, ROOT / "src",
                               *args, "--format", "json"))

    install = ("skill", "install", "--root", home / ".agents/skills")
    skill = cli(*install)
    if cli(*install, "--confirm", skill["id"])["status"] != "installed":
        raise RuntimeError("Temporary Skill installation failed")
    items_error = run_server(binary, env, local, version)
    if rollout.read_bytes() != original:
        raise RuntimeError("Local server changed the synthetic input")
    exported = time.perf_counter()
    calls = 0
    pages = ("--index", "index.json", "--repo", repo)
    inventory = cli("prepare", "list", *pages)
    raw = cli("prepare", "list", "--index", rollout)
    for listing in (inventory, raw):
        if len(listing["turns"]) != 2 or any(
                t["instructions"] != 1 or t["responses"] != 1 for t in listing["turns"]):
            raise RuntimeError("Unexpected local projection")
    # The trusted demo collected D and N independently. Do not execute the target.
    data = json.loads((sample / "review.json").read_text(encoding="utf-8"))
    observations = next(e for e in data["entries"] if e.get("corrections"))["observations"]
    draft = ["prepare", "draft", *pages, "--suggest", "--out", "draft.json"]
    for turn in inventory["turns"]:
        draft.extend(("--turn", turn["token"]))
    for stage in ("D", "N"):
        draft.extend(("--map", f"{stage}={observations[stage]['version']}"))
    cli(*draft)
    approve = ("prepare", "approve", *pages, "--input", "draft.json", "--include-text")
    preview = cli(*approve)
    rules = preview["entries"][0]["requirements"]
    if [(r["field"], r.get("until")) for r in rules] != [
            ("version", None), ("trim", "U2"), ("tags", None)]:
        raise RuntimeError("Unexpected extracted clauses")
    cli(*approve, "--confirm", preview["confirmation"], "--out", "approved.json")
    approved = ("--repo", repo, "--input", "approved.json")
    cli("prepare", "template", *approved, "--out", "checks.json")
    path = local / "checks.json"
    checks = json.loads(path.read_text(encoding="utf-8"))
    for request in checks["records"]:
        observed = observations[request["stage"]]
        if observed["version"] != request["version"]:
            raise RuntimeError("Version mismatch")
        request.update(observed)
    path.write_text(json.dumps(checks), encoding="utf-8")
    cli("prepare", "observe", *approved, "--observations", "checks.json", "--out", "ready.json")
    case, = cli("audit", *pages, "--input", "ready.json")["cases"]
    if case["verdicts"] != {"D": "FAIL", "N": "PASS"} or case["action"] != "NOT_REPRODUCED":
        raise RuntimeError("Unexpected report")
    return {"mode": "local_codex_synthetic", "version": version, "network_guard": True,
            "distribution": package, "execution": "installed" if installed else "checkout",
            "pages": 2, "turns": len(inventory["turns"]), "page_gaps": len(inventory["gaps"]),
            "rollout_gaps": len(raw["gaps"]), "items_list_error": items_error,
            "git_candidates": len(inventory["git_candidates"]), "clauses": len(rules),
            "unmapped": [k for k, v in case["versions"].items() if not v], "verdicts": case["verdicts"],
            "action": case["action"], "cli_calls": calls, "manual_steps": None,
            "skill_discovered": True, "skill_calls": 2,
            "fixture_skill_api_ms": round((exported - start) * 1000),
            "cli_ms": round((time.perf_counter() - exported) * 1000)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--run", action="store_true", help="Start the local synthetic-only experiment")
    parser.add_argument("--installed", action="store_true",
                        help="Exercise the package installed in this interpreter, in isolated mode")
    args = parser.parse_args()
    if not args.run:
        execution = "installed" if args.installed else "checkout"
        print(json.dumps(dict(PREVIEW, execution=execution), indent=2))
        return 0
    binary = shutil.which("codex")
    if not binary:
        parser.error("codex is required")
    try:
        offline()
    except (OSError, AttributeError, RuntimeError):
        parser.error("Linux libseccomp.so.2 network guard unavailable. Codex was not started.")
    try:
        with tempfile.TemporaryDirectory(prefix="stillonpar-local-") as folder:
            result = trial(Path(folder), str(Path(binary).absolute()), installed=args.installed)
    except (OSError, ValueError, KeyError, StopIteration, subprocess.SubprocessError, RuntimeError) as exc:
        reason = str(exc) if type(exc) is RuntimeError else type(exc).__name__
        parser.error(f"local synthetic experiment failed ({reason})")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
