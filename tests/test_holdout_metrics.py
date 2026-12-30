"""Score withheld references independently of an operator's recommendations."""
import importlib.util
import unittest
from pathlib import Path


def load():
    path = Path(__file__).resolve().parents[1] / "tools/holdout_metrics.py"
    spec = importlib.util.spec_from_file_location("holdout_metrics", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def row(i, observed=True, action="FIX"):
    return dict(id=str(i), expected=False, observed=observed, action=action, version="N")


class HoldoutMeasures(unittest.TestCase):
    def setUp(self):
        self.score = load().measure
        self.ref = {str(i): dict(expected=False, observed=i in (0, 5), version="N") for i in range(6)}

    def run_rows(self, *rows, elapsed=155):
        return self.score(self.ref, {"elapsed_ms": elapsed, "rows": list(rows)})

    def test_capped_no_hit_and_unsupported_claim(self):
        result = self.run_rows(row(0, False), row(1))
        self.assertEqual((result["hits"], result["false_alarms"], result["misses"]), (0, 1, 2))
        self.assertTrue(result["no_hit"])
        self.assertIsNone(result["first_hit_ms"])
        self.assertEqual(result["capped_ms"], 600000)
        self.assertEqual(result["unsupported"], 1)
        result = self.run_rows(dict(row(5), version="D"))
        self.assertEqual(result["hits"], 0)

    def test_late_hit_and_missing_review_cost(self):
        result = self.run_rows(*[row(i, False, "PASS") for i in range(5)], row(5))
        self.assertEqual(result["top5_hits"], 0)
        self.assertEqual(result["hits"], 1)
        self.assertEqual(result["first_hit_ms"], 155)
        self.assertEqual(result["misses"], 1)
        self.assertIsNone(result["serious_dismissals"])
        self.assertIsNone(result["human_review_ms"])
        late = self.run_rows(row(0), elapsed=600001)
        self.assertEqual(late["hits"], 0)
        self.assertTrue(late["over_budget"])

    def test_clean_controls_and_missing_reference(self):
        self.ref = {"1": self.ref["1"]}
        result = self.run_rows(row(1, False, "NOT_REPRODUCED"))
        self.assertIsNone(result["no_hit"])
        self.assertIsNone(result["capped_ms"])
        self.assertEqual(result["false_alarms"], 0)
        self.ref["1"]["observed"] = None
        result = self.run_rows(row(1))
        self.assertEqual(result["unverified_alerts"], 1)
        self.assertEqual(result["false_alarms"], 0)
        self.assertIsNone(result["no_hit"])

    def test_duplicate_unknown_or_ill_typed_rows_do_not_count(self):
        for group in [(row(0), row(0)), (row(9),), (row(1, 0),), (row(0, True, "maybe"),)]:
            with self.assertRaises(ValueError):
                self.run_rows(*group)
        with self.assertRaises(ValueError):
            self.run_rows(row(0), elapsed=True)
