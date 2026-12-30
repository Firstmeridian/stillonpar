"""Operator packets must not supply measured outcomes or unselected revisions."""
from copy import deepcopy
from hashlib import sha1, sha256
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
                self.assertEqual(set(case), {"id", "path", "D", "N", "messages", "D_sha256", "N_sha256"})
                ref = batch["reference"][case["id"]]
                self.assertEqual(len(case["messages"]), 2)
                self.assertEqual([case[t] for t in ("D", "N")], [ref["D"], ref["version"]])
            self.assertEqual(set(data["templates"]), {r[t + "_sha256"] for r in data["cases"] for t in ("D", "N")})

    def test_each_packet_supplies_exactly_the_selected_file_at_each_stage(self):
        pairs = json.loads((ROOT / "acceptance/holdout/selection.json").read_bytes())["pairs"]
        for batch in ("X", "Z"):
            data = self.tool["packet"](batch)
            for case in data["cases"]:
                pair, = [p for p in pairs if case["path"] in dict(p["targets"])]
                for stage in ("D", "N"):
                    point, = [p for p in pair["points"] if p["version"] == case[stage]]
                    key = case.get(stage + "_sha256", case[stage])
                    body = data["templates"][key].encode()
                    with self.subTest(batch=batch, path=case["path"], stage=stage):
                        self.assertEqual(sha256(body).hexdigest(), point["sha256"])
                        self.assertEqual(sha1(f"blob {len(body)}\0".encode() + body).hexdigest(), point["blob"])

    def test_original_six_reports_keep_the_adverse_result(self):
        scores = self.tool["replay"]()
        for key, match, false in (("X", 9, 1), ("Z", 10, 0)):
            for arm in self.tool["ARMS"]:
                record = scores[key][arm]
                self.assertEqual((record["exact_rows"], record["false_alarms"]), (match, false))

    def test_recheck_cannot_substitute_the_original_packet_or_fabricate_time(self):
        def records(name):
            return json.loads((ROOT / "acceptance/holdout" / name).read_bytes())
        old = records("queries.json")["runs"][0]
        new = records("queries-recheck.json")
        for updates in [dict(input_sha256=old["input_sha256"]), dict(submitted_ms=0),
                        dict(started_ms=True), dict(batch="Z"), dict(arm="unknown")]:
            modified = deepcopy(new)
            modified["runs"][0].update(updates)
            with self.subTest(changes=updates), self.assertRaises(ValueError):
                self.tool["replay_runs"]({"X": self.x["reference"]}, modified, original=False)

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

    def test_malformed_reports_cannot_earn_credit_from_another_row(self):
        hit = dict(id="a", path="first", D="v1", version="v2", expected=True,
                   delivery=False, observed=False)
        clean = dict(hit, id="b", path="second", delivery=True, observed=True)
        ref = {"a": hit, "b": clean}
        first, second = dict(hit, action="FIX"), dict(clean, action="PASS")
        invalid = [None, {}, [first], [first, first], [first, None], [first, clean]]
        for bad in (dict(delivery="true"), dict(delivery=1), dict(path="first"), dict(path=123),
                    dict(D=[]), dict(D=" "), dict(version=" "), dict(id=[]), dict(id="invented"),
                    dict(extra=True), dict(expected=1), dict(observed=0), dict(action="CONFLICT")):
            invalid.append([first, dict(second, **bad)])
        for rows in invalid:
            with self.subTest(rows=rows):
                result = self.tool["score"](ref, rows, 17)
                self.assertFalse(result["valid_submission"])
                self.assertEqual((result["hits"], result["misses"], result["elapsed_ms"]), (0, 1, 17))
                self.assertTrue(result["no_hit"])

    def test_missing_submission_preserves_an_otherwise_bound_receipt(self):
        records = json.loads((ROOT / "acceptance/holdout/queries-recheck.json").read_bytes())
        missing = records["runs"][0]
        del missing["rows"]
        replay = self.tool["replay_runs"]({"X": self.x["reference"]}, records, original=False)
        result = replay["X"][missing["arm"]]
        self.assertFalse(result["valid_submission"])
        self.assertEqual((result["hits"], result["misses"], result["elapsed_ms"]), (0, 3, missing["elapsed_ms"]))
        self.assertEqual(sum(r["valid_submission"] for r in replay["X"].values()), 2)

    def test_null_observations_keep_delivery_and_current_evidence_separate(self):
        row = dict(id="a", path="first", D="v1", version="v2", expected=True,
                   delivery=None, observed=False)
        for current, action, hits in ((False, "FIX", 1), (True, "RECOVER", 0), (None, "RECOVER", 0)):
            ref = dict(row, observed=current)
            result = self.tool["score"]({"a": ref}, [dict(ref, action=action)], 1)
            self.assertTrue(result["valid_submission"])
            self.assertEqual((result["hits"], result["exact_rows"]), (hits, 1))
        wrong = dict(row, D="another-version", action="FIX")
        result = self.tool["score"]({"a": row}, [wrong], 1)
        self.assertEqual((result["valid_submission"], result["hits"], result["exact_rows"]), (True, 1, 0))
