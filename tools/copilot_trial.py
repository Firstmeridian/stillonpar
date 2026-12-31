"""Preview a local G2 API exchange and a credential-free, offline Copilot preflight."""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = "GitHub Copilot CLI 1.0.129."
PREVIEW = {
    "mode": "preview", "real_inference": False,
    "runtime": "Linux, libseccomp.so.2 and the installed StillOnPar wheel",
    "scope": "Only the fictional queue. Local G2 preview, export, simulated API response, "
             "validation, manual import step and revocation in a new temporary directory.",
    "access": "New sockets and connects blocked, empty home, no inherited provider credentials.",
    "next": "Inspect the installation and retry with --run. This never authorizes live dispatch.",
}


def require(test):
    if not test:
        raise ValueError("unexpected preflight result")


def copilot(binary, cwd, env):
    from stillonpar.integrations import COPILOT_FLAGS, PROMPT

    def invoke(*args):
        return subprocess.run([binary, *COPILOT_FLAGS, *args], input=b"{}", capture_output=True,
                              cwd=cwd, env=env, timeout=60)

    result = invoke("--version")
    require(result.returncode == 0 and result.stdout.splitlines()[:1] == [VERSION.encode()])
    help_page = invoke("--help")
    require(help_page.returncode == 0 and all(option in help_page.stdout for option in (
        b"--available-tools", b"--deny-tool", b"--max-ai-credits", b"--disable-builtin-mcps")))
    permissions = invoke("help", "permissions")
    require(permissions.returncode == 0 and b"Permissions" in permissions.stdout)
    # Pass only an empty object, with no token, even after the OS guard is active.
    for limit, stop in (("1", b"at least 30 AI credits"), ("30", b"No authentication information found")):
        reply = invoke("--model", "gpt-5", "--max-ai-credits", limit, "-p", PROMPT)
        require(reply.returncode != 0 and stop in reply.stderr)
    return dict(version=VERSION, help_verified=True, rejected_credits=1, auth_required_at=30,
                packet_sent=False, authenticated=False)


def api(root, cwd, env):
    from stillonpar.integrations import exchange

    store = root / "store"

    def review(action, *args, target=store):
        result = subprocess.run([sys.executable, "-I", "-B", "-m", "stillonpar", "review",
                                 action, "--store", target, "--format", "json", *args],
                                env=env, cwd=cwd, capture_output=True, check=True, timeout=20)
        return json.loads(result.stdout)

    review("init", "--input", ROOT / "acceptance/panel_case.json")
    args = ("--role", "G2")
    packet = review("preview", *args)
    calls = []

    def adapter(payload):
        data = json.loads(payload)
        calls.append(data["role"])
        require(data == packet and data["role"] == "G2" and b"PRIVATE-CANARY" not in payload)
        require(not data["response"]["inspected"]["process"])
        response = data["response"]
        response["reviewer"].update(session="local-api", provider="fixture",
                                    model="simulated", tools="disabled")
        response["summary"] = "Local interface control. No live reviewer was used."
        return response

    def blocked(target):
        before = len(calls)
        try:
            exchange(target, packet["id"], adapter)
        except ValueError:
            require(len(calls) == before)
        else:
            raise ValueError("unapproved packet available")

    blocked(store)
    review("export", *args, "--confirm", packet["id"], "--out", root / "approved.json")
    ledger = store / "ledger.jsonl"
    # A second, fictional copy still has an empty G2 seat. Denial here
    # must not depend on an already imported result.
    revoked = root / "revoked"
    revoked.mkdir(mode=0o700)
    shutil.copy(ledger, revoked / "ledger.jsonl")
    review("revoke", target=revoked)
    blocked(revoked)
    before = ledger.read_bytes()
    response = exchange(store, packet["id"], adapter)
    require(ledger.read_bytes() == before and calls == ["G2"])
    path = root / "reply.json"
    path.write_text(json.dumps(response), encoding="utf-8")
    review("import", "--input", path)
    review("revoke")
    blocked(store)
    report = review("report")
    require(not report["allow_external"] and report["roles"]["G2"]["result"] == response)
    return dict(simulated=True, calls=len(calls), role="G2", no_implicit_import=True,
                explicit_import=True, blocked_before_export=True, blocked_after_revoke=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--api-only", action="store_true", help="Omit the optional real Copilot executable")
    parser.add_argument("--run", action="store_true", help="Start only the local fictional exercise")
    args = parser.parse_args()
    if not args.run:
        provider = None if args.api_only else dict(
            client=VERSION, requests=["--version", "--help", "help permissions",
                                      "parse 1 credit", "parse 30 credits"], input="{}")
        print(json.dumps(dict(PREVIEW, copilot=provider), indent=2))
        return
    binary = None if args.api_only else shutil.which("copilot")
    if not args.api_only and not binary:
        parser.error("use a trusted Copilot executable or select --api-only")
    try:
        runpy.run_path(str(ROOT / "tools/codex_trial.py"))["offline"]()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cwd = root / "work"
            cwd.mkdir(mode=0o700)
            env = dict(HOME=directory, PATH=os.defpath, CI="1", LC_ALL="C.UTF-8",
                       COPILOT_HOME=str(root / "config"), COPILOT_CACHE_HOME=str(root / "cache"),
                       COPILOT_DISABLE_LOGIN_SHELL_ENV="1")
            result = api(root, cwd, env)
            provider = copilot(Path(binary).resolve(), cwd, env) if binary else None
    except (OSError, RuntimeError, ValueError, ImportError, AttributeError, KeyError,
            subprocess.SubprocessError) as exc:
        parser.error(f"preflight failed ({type(exc).__name__}). Check installation and offline guard.")
    print(json.dumps(dict(mode="local_g2_synthetic", real_inference=False, network_guard=True,
                          api=result, copilot=provider), indent=2))


if __name__ == "__main__":
    main()
