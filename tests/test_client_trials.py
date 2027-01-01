"""Preview without executables. Only opt-in trials may reach an isolated client."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

from test_command import ROOT

TRANSPORT = ROOT / "tools/probe_transport_trial.py"
G2 = ROOT / "tools/copilot_trial.py"


class LocalClients(unittest.TestCase):
    def test_no_call_or_artifact_on_preview(self):
        with tempfile.TemporaryDirectory() as home:
            for script, args in ((G2, ()), (G2, ("--api-only",)), (TRANSPORT, ("--skill",))):
                with self.subTest(script=script, args=args):
                    outcome = subprocess.run([sys.executable, "-I", "-B", script, *args],
                                             env={"HOME": home, "PATH": ""}, capture_output=True,
                                             text=True, timeout=10, cwd=home)
                    self.assertEqual(outcome.returncode, 0, outcome.stderr)
                    data = json.loads(outcome.stdout)
                    self.assertEqual(data["mode"], "preview")
                    self.assertFalse(data["real_inference"])
                    self.assertIn("--run", data["next"])
                    abbreviated = subprocess.run(
                        [sys.executable, "-I", "-B", script, *args, "--ru"], capture_output=True,
                        text=True, env={"HOME": home, "PATH": ""}, timeout=10, cwd=home)
                    self.assertEqual(abbreviated.returncode, 2)
                    self.assertIn("--ru", abbreviated.stderr)
                    self.assertFalse(abbreviated.stdout)
                    self.assertEqual(list(Path(home).iterdir()), [])

    def test_exact_skill_inclusion_requires_the_full_text_and_a_matching_control(self):
        verify = runpy.run_path(str(TRANSPORT))["verify_skill"]
        skill = "HEADER\nOnly inspect the approved copy.\n"
        def user(text):
            return dict(role="user", content=[dict(type="input_text", text=text)])
        index = dict(user("HEADER"), role="developer")
        command, enabled = user("Task"), user("$stillonpar Task")
        body = user("<skill>\n" + skill + "</skill>")
        verify([index, command], "Task", skill, False)
        verify([index, enabled, body], "$stillonpar Task", skill, True)
        for items, present in [([index, dict(enabled, role="assistant"), body], True),
                               ([index, enabled, dict(body, role="assistant")], True),
                               ([index, enabled], True), ([index, enabled, user("HEADER")], True),
                               ([index, enabled, body, body], True), ([index, body, enabled], True),
                               ([index, enabled, body], False), ([index, command], False)]:
            with self.subTest(present=present):
                with self.assertRaises(ValueError):
                    verify(items, "$stillonpar Task", skill, present)

    def test_skill_instructions_cover_scope_and_confirmation(self):
        for name in ("SKILL.md", "SKILL_ZH.md"):
            data = (ROOT / "src/stillonpar/skill" / name).read_text()
            for word in ("prepare correct", "probe register", "G3-check", "G1B", "--format html",
                         "--include-labels", "probe confirm", "review absent"):
                self.assertIn(word, data)
