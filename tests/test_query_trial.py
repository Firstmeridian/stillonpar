"""Operator packets must not supply measured outcomes or unselected revisions."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
import unittest


ROOT = Path(__file__).resolve().parents[1]


class Queries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = runpy.run_path(str(ROOT / "tools/query_trial.py"))
        cls.x, _, cls.z = json.loads((ROOT / "acceptance/holdout/machine.json").read_bytes())["batches"]

    def test_inputs_have_no_reference_labels_or_answers(self):
        for batch in (self.x, self.z):
            data = self.tool["packet"](batch["batch"])
            self.assertEqual(len(data["cases"]), 10)
            self.assertEqual(set(data), {"cases", "templates"})
            for case in data["cases"]:
                self.assertEqual(set(case), {"id", "path", "D", "N", "messages"})
                ref = batch["reference"][case["id"]]
                self.assertEqual(len(case["messages"]), 2)
                self.assertEqual([case[t] for t in ("D", "N")], [ref["D"], ref["version"]])
            self.assertEqual(set(data["templates"]), {r[t] for r in data["cases"] for t in ("D", "N")})

    def test_measurement_preserves_bad_observations_missed_hits_and_cost(self):
        rows = deepcopy(self.x["trials"]["git"]["rows"])
        score = self.tool["score"]
        for elapsed, hits in ((600000, 3), (600001, 0)):
            result = score(self.x["reference"], rows, elapsed)
            self.assertEqual(result["hits"], hits)
            self.assertEqual(result["exact_rows"], 10)
        hit = next(r for r in rows if r["action"] == "FIX")
        hit["version"] = "0"*40
        changed = next(r for r in rows if r["action"] == "PASS")
        changed["action"] = "FIX"
        result = score(self.x["reference"], rows, 2)
        self.assertEqual((result["exact_rows"], result["hits"], result["misses"],
                          result["false_alarms"], result["unsupported"]), (8, 2, 1, 1, 1))
        self.assertTrue(score(self.x["reference"], [], 0)["no_hit"])
        self.assertFalse(score(self.z["reference"], [], 0)["hits"])
        self.assertIsNone(score(self.z["reference"], [], 0)["no_hit"])
        self.assertEqual(score(self.x["reference"], rows * 2, 90)["hits"], 0)
