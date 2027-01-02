"""The repeatable comparison uses the installed product and reports script costs only."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

from test_command import ROOT


class RehearsalTests(unittest.TestCase):
    def test_comparable_first_use_costs_and_explicit_unknowns(self):
        with tempfile.TemporaryDirectory() as tmp:
            command = [sys.executable, "-I", ROOT / "tools/prepare_trial.py"]
            preview = subprocess.run(command, cwd=tmp, capture_output=True, text=True, timeout=15)
            self.assertEqual(preview.returncode, 0, preview.stderr)
            self.assertEqual(json.loads(preview.stdout)["mode"], "preview")
            if not os.environ.get("STILLONPAR_BIN"):
                # The full installed comparison runs in tools/verify.py.
                return
            report = subprocess.run([*command, "--run"], cwd=tmp, capture_output=True, text=True, timeout=240)
            self.assertEqual(report.returncode, 0, report.stderr)
            self.assertNotIn(tmp, report.stdout + report.stderr)
            data = json.loads(report.stdout)
            self.assertEqual(data["mode"], "synthetic")
            self.assertEqual(data["runtime"], "installed")
            self.assertEqual(data["operator"], "script")
            self.assertIsNone(data["human_minutes"])
            self.assertIsNone(data["seconds_saved"])
            self.assertIsNone(data["manual_review_ms"])
            self.assertEqual(data["missing_DN"], 1)
            self.assertEqual(data["slots"], 6)
            self.assertEqual(len(data["cases"]), 3)
            self.assertEqual({case["action"] for case in data["cases"]}, {"RECOVER", "NOT_REPRODUCED", "PASS"})
            for case in data["cases"]:
                self.assertTrue(case["identical_reviews"])
                self.assertEqual(case["sessions"], 2)
                self.assertGreaterEqual(case["template"]["json_documents_edited"], 2)
                self.assertEqual(case["guided"]["json_documents_edited"], 0)
                for arm in ("template", "guided"):
                    self.assertGreaterEqual(case[arm]["cli_calls"], 7)
                    self.assertGreaterEqual(case[arm]["preparation_ms"], case[arm]["correction_ms"])
                    self.assertGreater(case[arm]["review_ms"], 0)
                    self.assertEqual(case[arm]["confirmations"], 1)
