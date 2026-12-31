"""Opt-in real Codex exec/resume transport trial with synthetic loopback responses."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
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
    msg = json.loads(request)
    if (set(msg) != {"prompt", "receipt", "instructions"} or msg["prompt"] != prompts[index]
            or not re.fullmatch("[0-9a-f]{32}", msg["receipt"])
            or (prior and msg["receipt"] == json.loads(prior[0])["receipt"])):
        raise ValueError("unexpected prompt or receipt")
    return request


def check_recording(path, expected, session):
    """Compare the ephemeral client recording against both sides of the exchange."""
    from stillonpar.history import load_histories
    from stillonpar.probe.records import digest

    if path.is_symlink() or not path.is_file():
        raise ValueError("expected a client recording")
    before = path.read_bytes()
    header = json.loads(before.splitlines()[0])
    history = load_histories([path], include_text=True)
    turns = history["turns"]
    items = [i for t in turns for i in t["items"]]
    if (before != path.read_bytes() or header["payload"].get("history_mode") != "paginated"
            or len(turns) != 2 or any(not t["complete"] or digest(t["thread"]) != session for t in turns)
            or any([i["type"] for i in t["items"]] != ["userMessage", "agentMessage"] for t in turns)
            or not all(i["complete"] for i in items) or [i.get("text") for i in items] != expected):
        raise ValueError("installed reader did not reproduce the generated conversation")
    return dict(history_mode="paginated", turns=len(turns), messages=len(items),
                projection_gaps=len(history["gaps"]), bytes_unchanged=True)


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
            prompt = verify_request(req["input"], state.prompts, state.history)
            for tool in req.get("tools", []):
                # A read-only client may still advertise this tool. Never request it.
                if tool.get("name") != "apply_patch":
                    raise ValueError("additional tool advertised")
                state.patch_advertised = True
            n = len(state.history) // 2 + 1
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


def exercise(binary, version, task, role, stale=False):
    from stillonpar.probe import runner

    with TemporaryDirectory() as directory, ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server:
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
        plan = dict(material=runner.brief(task, role), model="gpt-5.5")
        result = dict(telemetry={}, turns=[], engine=version)
        server.prompts = plan["material"]["prompts"]
        server.history, server.stale, server.invalid, server.patch_advertised = [], stale, False, False
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        try:
            with patch.object(runner, "SETTINGS", settings):
                runner._trial(binary, plan, root, env, time.monotonic() + 30, result)
        except runner.Stopped as exc:
            result["status"] = exc.status
        finally:
            server.shutdown()
            thread.join()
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
        paths = list(home.glob("sessions/*/*/*/rollout-*.jsonl"))
        if len(paths) != 1 or not paths[0].resolve().is_relative_to(home):
            raise ValueError("expected one local recording")
        recording = check_recording(paths[0], server.history, turns[0]["session"])
        return dict(task=task, role=role, stale_receipt=stale, status=result["status"], recording=recording,
                    exact_resume=True, delivered=[t["delivered"] for t in turns],
                    apply_patch_advertised=server.patch_advertised, simulated_usage=usage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--client", choices=VERSIONS, default=VERSIONS[0])
    args = parser.parse_args()
    if not args.run:
        client = f"Trusted codex-cli {args.client} on PATH and this candidate installed"
        print(json.dumps(dict(PREVIEW, client=client), indent=2))
        return
    binary = shutil.which("codex")
    if binary is None:
        parser.error("trusted codex executable required")
    try:
        binary = Path(binary).resolve()
        trials = [exercise(binary, args.client, "P02", "worker"),
                  exercise(binary, args.client, "P01", "judge"),
                  exercise(binary, args.client, "P02", "worker", stale=True)]
    except (ImportError, ValueError, OSError, subprocess.SubprocessError) as exc:
        parser.error(f"transport check failed ({type(exc).__name__}). Check installed versions and local access.")
    print(json.dumps(dict(mode="local_codex_synthetic_responses", version=args.client,
                          real_inference=False, trials=trials), indent=2))


if __name__ == "__main__":
    main()
