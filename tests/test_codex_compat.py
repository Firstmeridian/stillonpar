"""Reader and metering claims are tied to versions checked with local fixtures."""
from pathlib import Path
import json
import runpy
import subprocess
import sys
import tempfile
import unittest

from stillonpar.history import load_history
from stillonpar.probe.runner import _usage
from test_command import ROOT, copy_pages


class CodexCompatibility(unittest.TestCase):
    def test_only_tested_client_versions_lose_version_gap(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        index = copy_pages(root / "pages") / "index.json"
        manifest = json.loads(index.read_bytes())
        seed = runpy.run_path(str(ROOT / "tools/codex_trial.py"))["seed"]
        for number, trusted in [("0.172.0-alpha.2", True), ("0.180.0", True),
                                ("0.180.0-dev", False), ("1.0.0", False)]:
            version = f"codex-cli {number}"
            with self.subTest(version=version):
                manifest["source"] = version
                index.write_text(json.dumps(manifest))
                raw = seed(root / number, root / "unused", version)
                for path in (index, raw):
                    before = path.read_bytes()
                    data = load_history(path)
                    self.assertEqual(len(data["turns"]), 2)
                    self.assertEqual(any("unverified source version" in g for g in data["gaps"]),
                                     not trusted)
                    self.assertEqual(any("event projection only" in g for g in data["gaps"]),
                                     path == raw)
                    self.assertEqual(path.read_bytes(), before)

    def test_observed_cumulative_totals_not_added_twice(self):
        for version, basis in [("0.172.0-alpha.2", "thread_total"), ("0.180.0", "thread_total"),
                               ("0.181.0", "cli_snapshot"), ("unreported", "cli_snapshot")]:
            with self.subTest(version=version):
                data = dict(engine=version, telemetry={}, turns=[
                    dict(session="x", usage=dict(input_tokens=107, output_tokens=13)),
                    dict(session="x", usage=dict(input_tokens=214, output_tokens=26))])
                _usage(data)
                self.assertEqual(data["usage_basis"], basis)
                self.assertEqual(data["telemetry"], dict(usage_turns=2, input_tokens=214, output_tokens=26))
                data["turns"].reverse()
                _usage(data)
                self.assertEqual(data["usage_basis"], "inconsistent")
                self.assertNotIn("input_tokens", data["telemetry"])

    def test_local_preview_has_no_runtime_dependency(self):
        for script, options in [("codex_trial.py", ["--installed"]),
                                ("probe_transport_trial.py", ["--client", "0.180.0"])]:
            with self.subTest(script=script):
                proc = subprocess.run([sys.executable, "-I", "-B", ROOT / "tools" / script, *options],
                                      capture_output=True, text=True, env={"PATH": ""}, timeout=10)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                preview = json.loads(proc.stdout)
                self.assertEqual(preview["mode"], "preview")
                self.assertIn("installed" if script == "codex_trial.py" else "0.180.0", str(preview))
