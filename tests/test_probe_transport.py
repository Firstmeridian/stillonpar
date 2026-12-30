"""Offline unit controls for the optional real-client, simulated-response trial."""
import json
import os
import runpy
import subprocess
import sys
import unittest

from test_command import ROOT


SCRIPT = ROOT / "tools/probe_transport_trial.py"


class TransportTrial(unittest.TestCase):
    def test_default_only_previews_no_client_or_home_required(self):
        proc = subprocess.run([sys.executable, "-I", SCRIPT], capture_output=True,
                              text=True, env={"PATH": "", "HOME": os.devnull}, timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        preview = json.loads(proc.stdout)
        self.assertEqual(preview["mode"], "preview")
        self.assertIn("127.0.0.1", preview["endpoint"])
        self.assertFalse(preview["real_inference"])

    def test_require_exact_history_and_hide_future_instructions(self):
        verify = runpy.run_path(str(SCRIPT))["verify_request"]

        def payload(n):
            return json.dumps(dict(prompt=f"part {n}", receipt=str(n)*32, instructions="return"))

        def item(text, role="user"):
            return dict(type="message", role=role, content=[dict(
                type="input_text" if role == "user" else "output_text", text=text)])

        first = item(payload(1))
        reply = item('{"stub":1}', "assistant")
        follow = item(payload(2))
        plan = ["part 1", "part 2"]
        prior = [payload(1), '{"stub":1}']
        self.assertEqual(verify([first], plan, []), payload(1))
        self.assertEqual(verify([first, reply, follow], plan, prior), payload(2))
        for history, previous in (([follow], []), ([first, follow], []), ([follow], prior),
                                  ([first, follow], prior), ([first, reply, first], prior),
                                  ([first, item('{"stub":1}'), follow], prior),
                                  ([first, item("wrong", "assistant"), follow], prior)):
            with self.subTest(history=history, previous=previous):
                with self.assertRaises(ValueError):
                    verify(history, plan, previous)
