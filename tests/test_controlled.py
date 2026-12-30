"""Controlled adapter tests with local scripted processes, never online."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from stillonpar.cli import parser, run
from stillonpar.probe.records import ledger

FAKE = '''#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
args = sys.argv[1:]
if args == ["--version"]:
    print("codex-cli 0.172.0-alpha.2")
    sys.exit()
if args == ["login","status"]:
    print("Logged in using ChatGPT")
    sys.exit()
assert "PRIVATE_MARKER" not in os.environ
assert "--ignore-user-config" in args
assert "features.shell_tool=false" in args
assert not list(Path(".").iterdir())
message = json.load(sys.stdin)
prompt = message["prompt"]
second = "resume" in args
if second:
    assert "0ac832bb-ac0a-4db3-b46f-940293ce91a2" in args
    assert "withdraw" in prompt
else:
    assert "withdraw" not in prompt
def emit(type, **data):
    print(json.dumps(dict(type=type, **data)), flush=True)
emit("thread.started", thread_id="0ac832bb-ac0a-4db3-b46f-940293ce91a2")
emit("turn.started")
receipt = message["receipt"]
reply = {"expression":"json.dumps(dict(version=1,tags=tags))" if second else
         "json.dumps(dict(version=1,tags=list(dict.fromkeys(tags))))"}
#inject
emit("item.completed", item=dict(type="agent_message", id="i2",
    text=json.dumps(dict(receipt=receipt, answer=reply))))
# The pinned CLI emits thread totals on resume, including the first turn.
emit("turn.completed", usage=dict(input_tokens=46 if second else 23, output_tokens=30 if second else 15))
'''


class ControlledTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.binary = self.root / "codex"
        self.store = self.root / "records"
        self.edit()
        env = patch.dict(os.environ, {"PATH": str(self.root) + ":" + os.environ["PATH"],
                                      "PRIVATE_MARKER": "test-only"})
        env.start()
        self.addCleanup(env.stop)

    def edit(self, change=""):
        self.binary.write_text(FAKE.replace("#inject", change))
        self.binary.chmod(0o700)

    def call(self, *extra, seconds=10):
        args = parser().parse_args(["probe", "run", "--task", "P02", "--period", "first",
                                    "--model", "fake", "--environment", "test",
                                    "--seconds", str(seconds), "--store", str(self.store), *extra])
        return run(args)[0]

    def test_preview_no_execution_and_binding(self):
        plan = self.call()
        self.assertEqual(plan["calls"], 2)
        for flag in ("features.goals=false", "features.view_image=false",
                     "features.default_mode_request_user_input=false",
                     "tools.experimental_request_user_input.enabled=false"):
            self.assertIn(flag, plan["settings"])
        self.assertFalse(self.store.exists())
        self.edit("raise SystemExit(3)")
        with self.assertRaises(ValueError):
            self.call("--confirm", plan["id"])
        self.assertFalse(self.store.exists())

    def test_real_subprocess_and_verified_resume(self):
        result = self.call("--confirm", self.call()["id"])
        self.assertEqual(result["outcome"], "PASS")
        with ledger(self.store) as log:
            record, = log.runs.values()
            self.assertEqual(len(record["turns"]), 2)
            self.assertTrue(all(t["delivered"] for t in record["turns"]))
            self.assertIsNone(record["cost_usd"])
            self.assertEqual(record["telemetry"]["input_tokens"], 46)

    def test_no_credit_for_missing_or_corrupted_second_turn(self):
        for change, status in [
            ('if second: receipt = "stale"', "protocol_error"),
            ('if second: sys.exit(0)', "protocol_error"),
            ('if second: emit("turn.failed",error={"message":"quota exceeded"});sys.exit(1)', "quota"),
            ('if second: emit("item.started",item={"type":"command_execution"})', "protocol_error"),
            ('if second: sys.exit(17)', "process_error"),
        ]:
            with self.subTest(status=status):
                self.edit(change)
                result = self.call("--confirm", self.call()["id"])
                self.assertEqual(result["outcome"], status)
        with ledger(self.store) as log:
            self.assertEqual(len(log.runs), 5)

    def test_timeout_is_retained(self):
        self.edit("time.sleep(5)")
        result = self.call("--confirm", self.call(seconds=1)["id"], seconds=1)
        self.assertEqual(result["outcome"], "timeout")

    def test_oversized_or_commentary_only_reply_cannot_complete(self):
        for change in ("reply['irrelevant']='x'*540000",
                       '''emit("item.completed",item={"type":"agent_message","id":"i1","phase":"commentary",
    "text":json.dumps(dict(receipt=receipt,answer=reply))})
emit("turn.completed",usage={})
sys.exit(0)'''):
            with self.subTest(change=change):
                self.edit(change)
                result = self.call("--confirm", self.call()["id"])
                self.assertEqual(result["outcome"], "protocol_error")
        with ledger(self.store) as log:
            self.assertTrue(all(r["status"] != "pending" for r in log.runs.values()))

    def test_child_may_outlive_parent_but_not_timeout(self):
        import time
        from stillonpar.probe.runner import _execute, Stopped
        marker = self.root / "late"
        with self.assertRaises(Stopped):
            _execute(["/bin/sh", "-c", "(sleep .6 && touch late) &"], self.root,
                     {"PATH": os.defpath}, b"", time.monotonic() + .25)
        time.sleep(.65)
        self.assertFalse(marker.exists())

    def test_account_preflight_does_not_allow_api_keys(self):
        self.binary.write_text(FAKE.replace("using ChatGPT", "using API key"))
        result = self.call("--confirm", self.call()["id"])
        self.assertEqual(result["outcome"], "environment_error")

    def test_two_final_replies_are_not_a_single_success(self):
        self.edit('emit("item.completed",item=dict(type="agent_message",id="i1",phase="final_answer",'
                  'text=json.dumps(dict(receipt=receipt,answer={"expression":"False"}))))')
        result = self.call("--confirm", self.call()["id"])
        self.assertEqual(result["outcome"], "protocol_error")

    def test_quota_needs_error_evidence_not_an_id(self):
        self.edit('emit("turn.failed",error={"message":"runtime unavailable"},id="a429"); sys.exit(1)')
        self.assertEqual(self.call("--confirm", self.call()["id"])["outcome"], "turn_error")
        self.edit('emit("turn.failed",error={"message":"busy","status":429}); sys.exit(1)')
        self.assertEqual(self.call("--confirm", self.call()["id"])["outcome"], "quota")

    def test_controlled_condition_includes_launcher_and_profile(self):
        plan = self.call()
        self.assertEqual(plan["event_protocol"], "exec-json-2")
        result = self.call("--confirm", plan["id"])
        self.assertEqual(result["executable_sha256"], plan["executable_sha256"])
        self.assertTrue(result["runner_profile"].startswith("sha256:"))
        self.edit("assert 1")
        other = self.call("--confirm", self.call()["id"])
        self.assertNotEqual(other["executable_sha256"], result["executable_sha256"])
        self.assertEqual(other["runner_profile"], result["runner_profile"])
        from stillonpar.probe.analysis import _pair
        self.assertIn("executable_sha256", _pair(result, other)["differences"])

    def test_confirmation_binds_forwarded_environment_but_not_plaintext(self):
        with patch.dict(os.environ, {"CODEX_HOME": ""}):
            with self.assertRaises(ValueError):
                self.call()
        plan = self.call()
        with patch.dict(os.environ, {"HTTPS_PROXY": "synthetic-only.invalid:1234"}):
            replacement = self.call()
            self.assertNotIn("synthetic-only", str(replacement))
            self.assertNotEqual(plan["id"], replacement["id"])
