"""Only synthetic checks of the harness, without using the holdout corpus."""
import importlib.util
from pathlib import Path
import unittest


class MatcherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "tools/template_trial.py"
        spec = importlib.util.spec_from_file_location("trial", path)
        cls.tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.tool)

    def test_negative_pattern_and_parent(self):
        for method in ("git", "reference"):
            for target, expected in (("tmp/object", True), ("tmp/log", False), ("source", False)):
                self.assertIs(self.tool.match(method, "tmp/*\n!tmp/log\n", target), expected)

    def test_paths_are_inert_and_confined(self):
        for path in (":other", "/etc/example", "../outside", "sub/../../other", "sub/.git/config",
                     ".git", ".gitignore", "dir/.gitignore", "file\x00x", "dir//name"):
            with self.assertRaises(ValueError):
                self.tool.match("reference", "tmp/*\n", path)

    def test_exact_bytes_required(self):
        from hashlib import sha256
        key = sha256(b"tmp/*\n").hexdigest()
        with self.assertRaises(ValueError):
            self.tool.template({key: "tmp/*"}, key)
        self.assertEqual(self.tool.template({key: "tmp/*\n"}, key), "tmp/*\n")
