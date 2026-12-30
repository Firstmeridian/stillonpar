"""Detect cached answers, changed types, ordering and inaccurate non-alarm actions."""
import importlib.util
import json
from pathlib import Path
import unittest


class StudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "tools/verify_studies.py"
        spec = importlib.util.spec_from_file_location("studies", path)
        cls.tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.tool)

    def test_type_and_rank_are_observable(self):
        original = [dict(a=True), dict(a=False)]
        self.tool.same(original, [dict(a=True), dict(a=False)], "identical")
        for changed in ([dict(a=1), dict(a=0)], original[::-1], original[1:]):
            with self.assertRaises(ValueError):
                self.tool.same(original, changed, "changed")

    def test_false_clear_and_missing_inputs_are_distinct(self):
        row = dict(id="case", expected=True, delivery=False, observed=True, version="v")
        self.tool.check_rows({"case": row}, [dict(row, action="NOT_REPRODUCED")])
        for rows in ([], [dict(row, action="PASS")], [dict(row, version="w", action="NOT_REPRODUCED")],
                     [dict(row, action="NOT_REPRODUCED")] * 2):
            with self.assertRaises(ValueError):
                self.tool.check_rows({"case": row}, rows)
        missing = dict(row, observed=None)
        self.tool.check_rows({"case": missing}, [dict(missing, action="RECOVER")])
        with self.assertRaises(ValueError):
            self.tool.check_rows({"case": missing}, [dict(missing, action="FIX")])

    def test_all_operator_nonalarms_are_checked(self):
        records = [{"name": "x1", "arm": "git",
                    "order": [["c", "NOT_REPRODUCED"], ["d", "PASS"]]}]
        trials = {"git": {"rows": [dict(id="d", action="PASS"), dict(id="c", action="NOT_REPRODUCED")]}}
        batches = [dict(batch="X", trials=trials)]
        self.tool.check_actions(batches, records)
        records[0]["order"][0][1] = "PASS"
        with self.assertRaisesRegex(ValueError, "operator"):
            self.tool.check_actions(batches, records)

    def test_raw_search_preserves_adverse_and_corrected_batches(self):
        import runpy
        from copy import deepcopy
        scores = runpy.run_path(str(self.tool.TOOLS / "query_trial.py"))["replay"]()
        self.tool.check_queries(scores)
        for name, field, value in [("X", "false_alarms", 0), ("Z", "first_hit_ms", 123),
                                   ("X_recheck", "exact_rows", 9), ("X", "no_hit", None)]:
            bad = deepcopy(scores)
            bad[name]["git"][field] = value
            with self.subTest(name=name, field=field), self.assertRaises(ValueError):
                self.tool.check_queries(bad)
        del scores["X_recheck"]
        with self.assertRaises(ValueError):
            self.tool.check_queries(scores)

    def test_pilot_sessions_are_distinct_across_trials_and_continuous_within_each(self):
        folder = self.tool.DATA / "adjudication" / "responses"
        rows = [json.loads(p.read_bytes()) for p in sorted(folder.glob("*.json"))]
        self.tool.check_sessions(rows)
        canonical = "abcdefff-e4d0-4771-bd44-1234567890ee"
        for alias in (canonical.upper(), canonical.replace("-", ""), "0" * 32,
                      "unknown", "missing", "pending", "-", "._.", "NIL", "TBD",
                      "not_collected", "Not-Available", "n.a.", "not.REPORTED",
                      "0" * 40, "sha256-" + "0" * 64, None, [], "未知"):
            trial = [dict(r, session={"A-G3": canonical, "A-S": alias}.get(r["trial"], r["session"]))
                     for r in rows]
            with self.subTest(alias=alias), self.assertRaisesRegex(ValueError, "session"):
                self.tool.check_sessions(trial)
        for trial in (rows[:-1], rows + [rows[0]], [dict(rows[0], session="changed"), *rows[1:]]):
            with self.assertRaisesRegex(ValueError, "session"):
                self.tool.check_sessions(trial)
        self.tool.check_sessions([dict(r, session={"A-G3": "judge-a", "A-S": "judgea"}.get(
            r["trial"], r["session"])) for r in rows])

    def test_malformed_pilot_receipt_cannot_supply_a_session(self):
        rows = [dict(trial=t, phase=n, session=t) for t in self.tool.PILOT for n in (1, 2)]
        for bad in (None, {"trial": "A-G3", "phase": 1}, dict(rows[0], phase=True),
                    dict(rows[0], trial=[]), dict(rows[0], phase="1")):
            with self.subTest(receipt=bad), self.assertRaisesRegex(ValueError, "session"):
                self.tool.check_sessions([bad, *rows[1:]])

    def test_relevance_replay_binds_citations_and_injected_controls(self):
        path = self.tool.DATA / "relevance.json"
        result = json.loads(path.read_bytes())
        self.tool.check_relevance(result)
        result["controls"][0]["row"][2] = "O1"
        with self.assertRaises(ValueError):
            self.tool.check_relevance(result)

    def test_temporal_replay_binds_both_versions_and_independent_observations(self):
        from copy import deepcopy
        first = json.loads((self.tool.HELD / "static.json").read_bytes())
        second = json.loads((self.tool.HELD / "temporal.json").read_bytes())
        self.tool.check_temporal(first, second)
        for field, stage, value in (("verdicts", "D", "PASS"), ("verdicts", "N", "PASS"),
                                    ("versions", "N", first["head"]), ("versions", "D", second["head"])):
            bad = deepcopy(second)
            row = next(r for r in bad["results"] if r["id"] == "export")
            row[field][stage] = value
            with self.subTest(field=field, stage=stage), self.assertRaises(ValueError):
                self.tool.check_temporal(first, bad)
        for rows in (second["results"][1:], second["results"]*2):
            with self.assertRaises(ValueError):
                self.tool.check_temporal(first, dict(second, results=rows))
