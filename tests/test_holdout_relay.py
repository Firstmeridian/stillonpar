"""Synthetic checks for transcript binding, blinded input and relay time."""
from hashlib import sha256
import importlib.util
from pathlib import Path
import unittest


class RelayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "tools/holdout_operators.py"
        spec = importlib.util.spec_from_file_location("relay", path)
        cls.tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.tool)

    def setUp(self):
        self.row = dict(id="A", path="test", expected=False, delivery=True, observed=False,
                        version="later", action="NOT_REPRODUCED")
        self.trial = dict(rows=[self.row], elapsed_ms=10)
        self.query = self.tool.project("X", "git", self.trial)
        self.reply = dict(order=[["A", "FIX"]], relay_ms=5000, arm="git",
                          query_sha256=sha256(self.query).hexdigest())

    def test_preserve_operator_error_and_total_cost(self):
        self.assertNotIn(b"NOT_REPRODUCED", self.query)
        self.assertIn(b"NOT_REPRODUCED", self.tool.project("X", "stillonpar", self.trial))
        self.assertEqual(self.tool.restore("X", self.trial, self.reply),
                         dict(rows=[dict(self.row, action="FIX")], elapsed_ms=5010))

    def test_require_complete_unmodified_input(self):
        for override in (dict(order=[]), dict(order=[["A", "FIX"]] * 2),
                         dict(order=[["B", "PASS"]]), dict(query_sha256="x"), dict(relay_ms=False)):
            with self.assertRaises(ValueError):
                self.tool.restore("X", self.trial, dict(self.reply, **override))
        self.row["observed"] = True
        with self.assertRaises(ValueError):
            self.tool.restore("X", self.trial, self.reply)

    def test_preserve_unknown(self):
        self.row["observed"] = None
        self.assertIn(b"\t?\tlater", self.tool.project("Z", "git", self.trial))
