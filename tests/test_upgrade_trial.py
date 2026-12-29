"""Check the upgrade verifier without any project history or build tooling."""
import io
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

SCRIPT = Path(__file__).resolve().parents[1] / "tools/upgrade_trial.py"


class UpgradeTests(unittest.TestCase):
    def test_legacy_json_allows_new_keys_but_preserves_existing_values_and_types(self):
        compare = runpy.run_path(str(SCRIPT))["compare"]
        old = {"cases": [{"exit": 1}, {"reason": None}]}
        compare(old, {"cases": [{"exit": 1, "complete": True}, {"reason": None}]})
        for rows in ([{"exit": True}, {"reason": None}], [{"exit": 1}, {}],
                     list(reversed(old["cases"])), old["cases"][:1]):
            with self.subTest(rows=rows), self.assertRaises(RuntimeError):
                compare(old, {"cases": rows})

    def test_incomplete_or_changed_archive_is_rejected_before_building(self):
        tool = runpy.run_path(str(SCRIPT))
        raw = io.BytesIO()
        with zipfile.ZipFile(raw, "w") as package:
            package.writestr("LICENSE", b"changed")
        for ref in tool["BASES"]:
            with self.subTest(ref=ref), self.assertRaisesRegex(RuntimeError, "Unexpected archive"):
                tool["archive"](lambda *args: raw.getvalue(), ref)

    def test_refuses_revision_argument_and_reports_missing_history(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "tools").mkdir()
            script = shutil.copyfile(SCRIPT, root / "tools/upgrade_trial.py")
            env = {"HOME": folder, "PATH": os.defpath, "LC_ALL": "C.UTF-8",
                   "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
            # Avoid finding the real project if the system temp root is in its checkout.
            subprocess.run(["git", "init", "-q", "--template="], cwd=root, env=env, check=True)
            for args, message in [(("HEAD",), "unrecognized arguments"), ((), "f75057c")]:
                with self.subTest(args=args):
                    result = subprocess.run([sys.executable, "-I", script, *args], cwd=root,
                                            env=env, capture_output=True, text=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(message, result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
