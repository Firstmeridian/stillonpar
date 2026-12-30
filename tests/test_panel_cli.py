"""End-to-end CLI checks through a fresh, offline review directory."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_command import invoke, ROOT


class PanelCommands(unittest.TestCase):
    def test_demo_installed_private_and_replayable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = {"HOME": tmp, "PATH": "", "LC_ALL": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
            command = [sys.executable, ROOT / "acceptance/panel_demo.py", "run"]
            if "STILLONPAR_BIN" in os.environ:
                command.extend(["--binary", os.environ["STILLONPAR_BIN"]])
            else:
                env["PYTHONPATH"] = str(ROOT / "src")
            demo = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True,
                                  timeout=90)
            self.assertEqual(demo.returncode, 0, demo.stderr)
            sample = json.loads(demo.stdout)
            private = root / "run/store/ledger.jsonl"
            self.assertIn("PRIVATE-CANARY", private.read_text())
            for role in ("G1B", "G2", "G3", "G3-check"):
                self.assertNotIn("PRIVATE-CANARY", (root / f"run/{role}.json").read_text())
            original = private.read_bytes()
            args = ["review", "report", "--store", "run/store", "--reference", "run/ref.json"]
            actual = invoke(root, *args, "--format", "json", no_tools=True)
            self.assertEqual(actual.returncode, 0, actual.stderr)
            self.assertEqual(json.loads(actual.stdout), sample)
            self.assertEqual(sample["reliability"]["adjudication"]["serious_dismissals"], 1)
            self.assertEqual(sample["reliability"]["initial"]["G2"]["false_alarms"], 1)
            self.assertEqual(len(sample["dissent"]), 1)
            challenge = sample["dissent"][0]
            self.assertEqual(sample["latest_adjudication"][challenge]["decision"]["outcome"],
                             "confirm")
            self.assertFalse(sample["allow_external"])
            text = invoke(root, *args, no_tools=True)
            self.assertEqual(text.returncode, 0, text.stderr)
            self.assertIn("No automatic suppression", text.stdout)
            self.assertIn("Serious dismissals  1", text.stdout)
            self.assertIn("G3 amendment", text.stdout)
            self.assertIn("Open after review", text.stdout)
            self.assertIn("First adjudication only", text.stdout)
            self.assertIn("retained disagreements", text.stdout)
            self.assertIn(sample["dissent"][0], text.stdout)
            self.assertEqual(private.read_bytes(), original)
            replay = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True,
                                    timeout=15)
            self.assertNotEqual(replay.returncode, 0)
            self.assertEqual(private.read_bytes(), original)

    def test_invalid_approval_has_no_output_and_starts_no_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            example = json.loads((ROOT / "acceptance/panel_case.json").read_text())
            example["approved"] = False
            (root / "in.json").write_text(json.dumps(example))
            p = invoke(root, "review", "init", "--store", "new", "--input", "in.json",
                       no_tools=True)
            self.assertEqual(p.returncode, 2, p.stderr)
            self.assertFalse((root / "new").exists())
            self.assertEqual(p.stdout, "")
            self.assertNotIn("PRIVATE-CANARY", p.stderr)
