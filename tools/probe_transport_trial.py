"""Opt-in real Codex exec/resume transport trial with synthetic loopback responses."""
import argparse
from contextlib import contextmanager
from importlib.resources import files
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time
from unittest.mock import patch


VERSIONS = ("0.172.0-alpha.2", "0.180.0")
PREVIEW = {
    "mode": "preview", "real_inference": False,
    "endpoint": "Temporary HTTP fixture on 127.0.0.1 only",
    "scope": "Three isolated conversations, up to six CLI turns. P02 worker and P01 judge. "
             "Re-import only the new rollout from each temporary home. "
             "No credentials, synthetic usage and replies, no ledger.",
    "limits": "Uses the installed runner's turn loop with a local test provider. "
              "Does not test login, live inference or enforce host network isolation.",
    "next": "Inspect the script and use --run on a clean Linux test host.",
}


def verify_request(items, prompts, prior):
    """Require the exact user/assistant exchange, excluding client environment metadata."""
    from stillonpar.evaluate import loads
    from stillonpar.probe.runner import ENVELOPE

    exchange = [(item["role"], part["text"]) for item in items
                if item.get("role") in ("user", "assistant") for part in item["content"]]
    if exchange and exchange[0][0] == "user" and exchange[0][1].startswith("<environment_context>"):
        exchange.pop(0)
    expected = [("user" if i % 2 == 0 else "assistant", text) for i, text in enumerate(prior)]
    index = len(prior) // 2
    if (len(exchange) != len(prior) + 1 or exchange[:-1] != expected
            or exchange[-1][0] != "user" or index >= len(prompts)):
        raise ValueError("unexpected request history")
    request = exchange[-1][1]
    msg = loads(request)
    if (set(msg) != {"prompt", "receipt", "instructions"} or msg["prompt"] != prompts[index]
            or msg["instructions"] != ENVELOPE
            or not re.fullmatch("[0-9a-f]{32}", msg["receipt"])
            or (prior and msg["receipt"] == loads(prior[0])["receipt"])):
        raise ValueError("unexpected prompt or receipt")
    return request


def verify_skill(items, command, skill, enabled):
    """Distinguish automatic metadata discovery from including the whole Skill."""
    if any(i.get("role") == "assistant" for i in items):
        raise ValueError("unexpected assistant history in a fresh Skill request")
    user = [p["text"] for i in items if i.get("role") == "user" for p in i["content"]]
    if user and user[0].startswith("<environment_context>"):
        user.pop(0)
    seen = sum(p["text"].count(skill.strip()) for i in items for p in i.get("content", []))
    if (not skill.strip() or len(user) != 1 + int(enabled) or user[0] != command
            or seen != int(enabled) or (enabled and skill.strip() not in user[1])):
        raise ValueError("unexpected Skill inclusion")


def check_recording(path, expected, session, version, *, check_pages=None):
    """Compare the ephemeral client recording against both sides of the exchange."""
    from stillonpar.history import load_histories
    from stillonpar.probe.records import digest

    if path.is_symlink() or not path.is_file():
        raise ValueError("expected a client recording")
    before = path.read_bytes()
    header = json.loads(before.partition(b"\n")[0])
    history = load_histories([path], include_text=True)
    turns = history["turns"]
    items = [i for t in turns for i in t["items"]]
    if (before != path.read_bytes() or header["payload"].get("history_mode") != "paginated"
            or header["payload"].get("cli_version") != version or len(turns) != 2
            or any(not t["complete"] or t["status"] != "completed" or digest(t["thread"]) != session
                   for t in turns)
            or any([i["type"] for i in t["items"]] != ["userMessage", "agentMessage"] for t in turns)
            or not all(i["complete"] for i in items) or [i.get("text") for i in items] != expected):
        raise ValueError("installed reader did not reproduce the generated conversation")
    result = dict(history_mode="paginated", turns=len(turns), messages=len(items),
                  projection_gaps=len(history["gaps"]), bytes_unchanged=True)
    if check_pages:
        result["app_server"] = check_pages(turns)
        if path.read_bytes() != before:
            raise ValueError("App Server changed the recording")
    return result


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_POST(self):
        state = self.server
        try:
            length = int(self.headers["Content-Length"])
            if (self.path != "/v1/responses" or self.headers.get("Authorization") is not None
                    or not 0 < length <= 1024 * 1024):
                raise ValueError("unexpected call")
            req = json.loads(self.rfile.read(length))
            for tool in req.get("tools", []):
                # A read-only client may still advertise this tool. Never request it.
                if tool.get("name") != "apply_patch":
                    raise ValueError("additional tool advertised")
                state.patch_advertised = True
            n = len(state.history) // 2 + 1
            if state.skill:
                if state.history:
                    raise ValueError("unexpected extra Skill request")
                prompt = state.command
                verify_skill(req["input"], prompt, state.skill, state.enabled)
                reply = "simulated-local-response"
            else:
                prompt = verify_request(req["input"], state.prompts, state.history)
                receipt = json.loads(state.history[0] if state.stale and n == 2 else prompt)["receipt"]
                reply = json.dumps(dict(receipt=receipt, answer=dict(simulated_turn=n)))
            state.history.extend((prompt, reply))
        except (KeyError, TypeError, AttributeError, ValueError):
            state.invalid = True
            self.send_error(400)
            return
        # Codex's own responses fixture uses the same three SSE event types.
        response_id = f"resp-{n}"
        events = [
            dict(type="response.created", response=dict(id=response_id)),
            dict(type="response.output_item.done",
                 item=dict(id=f"msg-{n}", type="message", role="assistant",
                           content=[dict(type="output_text", text=reply)])),
            dict(type="response.completed", response=dict(
                id=response_id, usage=dict(input_tokens=107, output_tokens=13, total_tokens=120))),
        ]
        data = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@contextmanager
def client(binary, version, *, skills=False, paged=False):
    from stillonpar.probe import runner

    # A different temporary root can add environment messages on resume.
    with (TemporaryDirectory(dir="/tmp" if paged else None) as directory,
          ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server):
        root = Path(directory)
        home = root / "codex"
        home.mkdir()
        env = dict(HOME=str(root), CODEX_HOME=str(home), PATH=os.defpath, LC_ALL="C.UTF-8",
                   CODEX_NO_UPDATE="1", NO_PROXY="127.0.0.1", HTTP_PROXY="http://127.0.0.1:1",
                   HTTPS_PROXY="http://127.0.0.1:1")
        check = subprocess.run([binary, "--version"], cwd=root, env=env, capture_output=True,
                               timeout=10, check=True)
        if check.stdout.strip() != f"codex-cli {version}".encode():
            raise ValueError("use the pinned CLI for this optional test")
        # Change only the provider for this isolated test process. The installed
        # product accepts neither custom endpoints nor arbitrary trial prompts.
        settings = tuple(s for s in runner.SETTINGS if not s.startswith("model_provider=")) + (
            'model_provider="local_test"', 'model_providers.local_test.name="Test"',
            f'model_providers.local_test.base_url="http://127.0.0.1:{server.server_port}/v1"',
            'model_providers.local_test.wire_api="responses"',
            "model_providers.local_test.request_max_retries=0",
            "model_providers.local_test.stream_max_retries=0")
        if skills:
            settings = tuple(s for s in settings if not s.startswith("skills.")) + (
                "skills.include_instructions=true",)
        server.history, server.invalid, server.patch_advertised = [], False, False
        server.skill = None
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        try:
            with patch.object(runner, "SETTINGS", settings):
                yield root, env, server
        finally:
            server.shutdown()
            thread.join()


def skill_exercise(binary, version, enabled):
    """No model, no shell tool. Verify that the local request contains packaged bytes."""
    from stillonpar.probe import runner

    with client(binary, version, skills=True) as (root, env, server):
        cwd = root / "work"
        cwd.mkdir(mode=0o700)

        def install(*args):
            command = [sys.executable, "-I", "-B", "-m", "stillonpar", "skill", "install",
                       "--root", root / ".agents/skills", "--format", "json", *args]
            return json.loads(subprocess.run(command, env=env, cwd=cwd, capture_output=True,
                                             check=True, timeout=10).stdout)

        if install("--confirm", install()["id"])["status"] != "installed":
            raise ValueError("unexpected installation")
        server.skill = files("stillonpar").joinpath("skill", "SKILL.md").read_text(encoding="utf-8")
        server.enabled = enabled
        server.command = ("$stillonpar " if enabled else "") + "Read the approved audit only. No tools."
        command = [binary, *runner._flags(root, "gpt-5.5", None, True)]
        reply = subprocess.run(command, cwd=cwd, env=env, input=server.command.encode(),
                               capture_output=True, check=True, timeout=30)
        if (server.invalid or server.history != [server.command, "simulated-local-response"]
                or b"simulated-local-response" not in reply.stdout):
            raise ValueError("Skill transport unavailable")
        return dict(requested=enabled, full_instructions=enabled, calls=1,
                    apply_patch_advertised=server.patch_advertised)


def exercise(binary, version, task, role, stale=False, *, paged=False):
    from stillonpar.probe import runner

    with client(binary, version, paged=paged) as (root, env, server):
        plan = dict(material=runner.brief(task, role), model="gpt-5.5")
        result = dict(telemetry={}, turns=[], engine=version)
        server.prompts = plan["material"]["prompts"]
        server.stale = stale
        try:
            runner._trial(binary, plan, root, env, time.monotonic() + 30, result)
        except runner.Stopped as exc:
            result["status"] = exc.status
        turns, usage = result["turns"], result["telemetry"]
        if (server.invalid or len(server.history) != 4 or len(turns) != 2
                or not turns[0]["session"] or turns[0]["session"] != turns[1]["session"]
                or [t["delivered"] for t in turns] != [True, not stale]
                or result["status"] != ("protocol_error" if stale else "complete")
                or result.get("usage_basis") != "thread_total"
                or [(t["usage"]["input_tokens"], t["usage"]["output_tokens"])
                    for t in turns] != [(107, 13), (214, 26)]
                or (usage.get("input_tokens"), usage.get("output_tokens")) != (214, 26)):
            raise ValueError("unexpected client history, protocol or usage result")
        home = Path(env["CODEX_HOME"])
        paths = list(home.glob("sessions/*/*/*/rollout-*.jsonl"))
        if len(paths) != 1 or not paths[0].resolve().is_relative_to(home):
            raise ValueError("expected one local recording")

        def pages(recorded):
            server.shutdown()
            api = runpy.run_path(str(Path(__file__).with_name("codex_trial.py")))
            api["offline"]()
            checked = api["run_server"](binary, env, root / "work", f"codex-cli {version}",
                                        paged_turns=recorded)
            return dict(checked, network_guard=True)

        recording = check_recording(paths[0], server.history, turns[0]["session"], version,
                                    check_pages=pages if paged else None)
        return dict(task=task, role=role, stale_receipt=stale, status=result["status"], recording=recording,
                    exact_resume=True, delivered=[t["delivered"] for t in turns],
                    apply_patch_advertised=server.patch_advertised, simulated_usage=usage)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--run", action="store_true")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--skill", action="store_true", help="Check opt-in Skill inclusion instead of probes")
    group.add_argument("--paged", action="store_true", help="Check a new two-turn paginated recording")
    parser.add_argument("--client", choices=VERSIONS, default=VERSIONS[0])
    args = parser.parse_args()
    if not args.run:
        client = f"Trusted codex-cli {args.client} on PATH and this candidate installed"
        preview = dict(PREVIEW, client=client)
        if args.skill:
            preview["scope"] = ("Two temporary Skill installations and two isolated CLI turns. "
                                "Verify request without and with $stillonpar. No credentials or model.")
        if args.paged:
            preview["scope"] = ("One P02 worker conversation with two simulated responses. "
                                "Use a fresh home under /tmp to avoid extra resume context. "
                                "Compare the new rollout and its saved App Server pages. "
                                "No credentials, model or ledger.")
            preview["requests"] = ["initialize", "initialized", "thread/read", "thread/turns/list",
                                   "thread/items/list"]
            preview["guard"] = "Linux libseccomp.so.2 blocks new sockets for the App Server phase only."
        print(json.dumps(preview, indent=2))
        return
    binary = shutil.which("codex")
    if binary is None:
        parser.error("trusted codex executable required")
    try:
        binary = Path(binary).resolve()
        if args.skill:
            trials = [skill_exercise(binary, args.client, enabled) for enabled in (False, True)]
        elif args.paged:
            trials = [exercise(binary, args.client, "P02", "worker", paged=True)]
        else:
            trials = [exercise(binary, args.client, "P02", "worker"),
                      exercise(binary, args.client, "P01", "judge"),
                      exercise(binary, args.client, "P02", "worker", stale=True)]
    except (ImportError, AttributeError, KeyError, TypeError, ValueError, OSError,
            RuntimeError, subprocess.SubprocessError) as exc:
        parser.error(f"transport check failed ({type(exc).__name__}). Check installed versions and local access.")
    mode = "local_codex_skill_inclusion" if args.skill else "local_codex_synthetic_responses"
    if args.paged:
        mode = "local_codex_paginated_history"
    print(json.dumps(dict(mode=mode, version=args.client,
                          real_inference=False, trials=trials), indent=2))


if __name__ == "__main__":
    main()
