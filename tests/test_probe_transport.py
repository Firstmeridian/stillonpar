"""Offline unit controls for the optional real-client, simulated-response trial."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

from test_command import ROOT


SCRIPT = ROOT / "tools/probe_transport_trial.py"


class TransportTrial(unittest.TestCase):
    def test_session_conflicts_invalidate_totals_even_without_a_new_reading(self):
        from stillonpar.probe import analysis, runner
        first = dict(session="thread", usage=dict(input_tokens=120, output_tokens=30))
        for changes in (dict(session="other"), dict(session=None),
                        dict(additional_sessions=["other"]), dict(sessions_incomplete=True), {}):
            for counts in ({}, dict(usage=dict(input_tokens=0, output_tokens=0))):
                with self.subTest(changes=changes, counts=counts):
                    trial = dict(engine="0.172.0-alpha.2", telemetry=dict(expected_turns=2),
                                 turns=[first], origin="controlled", grader="checks-6",
                                 status="protocol_error", grades={"checks-6": {"outcome": "protocol_error"}})
                    runner._usage(trial)
                    trial["turns"].append({"session": "thread", **changes, **counts})
                    # Earlier ledgers can contain the stale aggregate from turn one.
                    historical = analysis.summary(trial)
                    runner._usage(trial)
                    expected = dict(expected_turns=2, usage_turns=1)
                    if not changes:
                        expected.update(first["usage"])
                    for summary in (trial, historical):
                        self.assertEqual(summary["usage_basis"], "inconsistent" if changes else "thread_total")
                        self.assertEqual(summary["telemetry"], expected)
                    self.assertEqual(first["usage"], dict(input_tokens=120, output_tokens=30))

    def test_default_only_previews_no_client_or_home_required(self):
        proc = subprocess.run([sys.executable, "-I", SCRIPT], capture_output=True,
                              text=True, env={"PATH": "", "HOME": os.devnull}, timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        preview = json.loads(proc.stdout)
        self.assertEqual(preview["mode"], "preview")
        self.assertIn("127.0.0.1", preview["endpoint"])
        self.assertFalse(preview["real_inference"])
        self.assertIn("rollout", preview["scope"])

    def test_real_client_check_requires_both_rounds_in_the_selected_recording(self):
        from stillonpar.probe.records import digest
        check = runpy.run_path(str(SCRIPT))["check_recording"]
        meta = dict(id="local", cli_version="0.172.0-alpha.2", history_mode="paginated")
        rows = [dict(type="session_meta", payload=meta)]
        texts = ["prompt", "PRIVATE_FIRST", "changed", "PRIVATE_SECOND"]
        for n in (0, 1):
            for event in (dict(type="task_started", turn_id=str(n), started_at=n),
                          dict(type="user_message", message=texts[2*n]),
                          dict(type="agent_message", message=texts[2*n+1]),
                          dict(type="task_complete", turn_id=str(n), completed_at=n)):
                rows.append(dict(type="event_msg", payload=event))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "recording.jsonl"
            lines = [json.dumps(dict(row, ordinal=i)) + "\n" for i, row in enumerate(rows)]
            path.write_text("".join(lines))
            result = check(path, texts, digest("local"))
            self.assertNotIn("PRIVATE", str(result))
            self.assertEqual(result["messages"], 4)
            for wanted, session in ((texts[::-1], "local"), (texts, "different")):
                with self.assertRaises(ValueError):
                    check(path, wanted, digest(session))
            path.write_text("".join(lines[:3] + lines[4:]))
            with self.assertRaises(ValueError):
                check(path, texts, digest("local"))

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
