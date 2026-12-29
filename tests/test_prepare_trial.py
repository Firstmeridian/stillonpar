"""The opt-in field helper must never disclose selected values or label a demo real."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_command import ROOT


class TrialTests(unittest.TestCase):
    def helper(self, *args, error=False):
        result = subprocess.run([sys.executable, "-I", ROOT / "tools/wsl_trial.py", *args],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 2 if error else 0, result.stderr)
        self.assertNotIn("do-not-share", result.stderr + result.stdout)
        if not error:
            return json.loads(result.stdout)

    def test_synthetic_trial_labels_unknown_manual_costs(self):
        result = self.helper()
        self.assertEqual(result["mode"], "synthetic")
        self.assertEqual(result["turns"], 2)
        self.assertEqual(result["deliveries"], 4)
        self.assertEqual(result["missing_D"], 1)
        self.assertIsNone(result["manual_steps"])
        self.assertIsNone(result["correction_seconds"])
        self.assertNotIn("catalog", json.dumps(result))

    def test_selected_input_metrics_are_numeric_and_never_echo_private_material(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "do-not-share"
            subprocess.run([sys.executable, "-I", ROOT / "acceptance/demo.py", folder], check=True)
            path = folder / "review.json"
            data = json.loads(path.read_text())
            data["entries"][0]["task"] = "do-not-share"
            path.write_text(json.dumps(data))
            result = self.helper("--index", folder / "codex/index.json", "--repo", folder / "repo",
                                 "--input", path, "--manual-steps", "3", "--correction-seconds", "12")
            self.assertEqual(result["mode"], "selected")
            self.assertEqual(result["manual_steps"], 3)
            self.assertEqual(result["correction_seconds"], 12)
            self.assertNotIn(data["entries"][1]["versions"]["N"]["id"], json.dumps(result))
            self.helper("--index", folder / "do-not-share.jsonl", "--repo", folder / "repo",
                        error=True)

    def test_codex_trial_is_preview_only_by_default(self):
        result = subprocess.run([sys.executable, "-I", ROOT / "tools/codex_trial.py"],
                                capture_output=True, text=True, timeout=10, env={"PATH": ""})
        self.assertEqual(result.returncode, 0, result.stderr)
        preview = json.loads(result.stdout)
        self.assertEqual(preview["mode"], "preview")
        self.assertIn("--run", preview["next"])

    def test_comparison_does_not_zero_fill_or_hide_slower_assisted_time(self):
        result = self.helper("--preparation-seconds", "80", "--correction-seconds", "20",
                             "--review-seconds", "100", "--manual-total-seconds", "130")
        self.assertEqual(result["seconds_saved"], -50)
        self.helper("--preparation-seconds", "12", "--correction-seconds", "50", error=True)
        self.helper("--manual-steps", "do-not-share", error=True)
