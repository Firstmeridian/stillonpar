"""Detect cached answers, changed types, ordering and inaccurate non-alarm actions."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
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
                      "not_collected", "Not-Available", "n.a.", "not.REPORTED", "NA.TBD", "NA-TBD",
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

    def metered_rows(self):
        return [dict(trial=t, phase=n, session=t, model="model-a", settings="preset-1",
                     elapsed=12.5, input_tokens=1300, output_tokens=180)
                for t in self.tool.PILOT for n in (1, 2)]

    def test_matching_pilot_labels_must_describe_known_conditions(self):
        rows = self.metered_rows()
        result = self.tool.metering_report(rows, True)
        self.assertTrue(result["eligible"])
        self.assertFalse(result["gaps"])
        self.assertFalse(self.tool.metering_report(rows, False)["eligible"])
        for key in ("model", "settings"):
            missing = rows[0].copy()
            del missing[key]
            for changed in (missing, dict(rows[0], **{key: "changed"})):
                self.assertIn(key, self.tool.metering_report([changed, *rows[1:]], True)["gaps"])
            for label in ("N/A", "not_collected", "Ｎ．Ａ．", "未知", "未记录",
                          "N/A (unknown)", "未记录（未知）", "N/A — not available", "TBD + NA", "NA.TBD",
                          "TBD", "\u2800", "\u3164", "0" * 32, None):
                trial = [dict(r, **{key: label}) for r in rows]
                with self.subTest(key=key, label=label):
                    report = self.tool.metering_report(trial, True)
                    self.assertTrue(report["frozen_matched_metering"])
                    self.assertFalse(report["eligible"])
                    self.assertIn(key, report["gaps"])
            for label in ("preset-2", "TBD-lab-1", "测试模型 v2", "N/A + engine-4"):
                trial = [dict(r, **{key: label}) for r in rows]
                with self.subTest(key=key, label=label):
                    self.assertTrue(self.tool.metering_report(trial, True)["eligible"])

    def test_pilot_metering_requires_usage_for_each_completed_request(self):
        rows = self.metered_rows()
        for key, invalid in (("input_tokens", [0, -1, 1.5, True, None]),
                             ("output_tokens", [0, -1, 1.5, True, None]),
                             ("elapsed", [-1, float("nan"), float("inf"), True, None])):
            for value in invalid:
                with self.subTest(key=key, value=value):
                    report = self.tool.metering_report([*rows[:-1], dict(rows[-1], **{key: value})],
                                                       True)
                    self.assertFalse(report["eligible"])
                    self.assertIn(key, report["gaps"])
        with self.assertRaisesRegex(ValueError, "session"):
            self.tool.metering_report(rows[:-1], True)
        with self.assertRaisesRegex(ValueError, "session"):
            self.tool.metering_report([dict(r, session="reused") for r in rows], True)

    def test_pilot_session_check_still_passes_without_eligible_metering(self):
        pilot = self.tool.DATA / "adjudication"
        cli = [sys.executable, "-I", "-B", self.tool.__file__]
        subprocess.run([*cli, "--check-sessions", pilot], capture_output=True, check=True, timeout=10)
        cp = subprocess.run([*cli, "--check-metering", pilot], capture_output=True, timeout=10)
        self.assertEqual(cp.returncode, 1, cp.stderr)
        report = json.loads(cp.stdout)
        self.assertFalse(report["eligible"])
        self.assertFalse(report["frozen_matched_metering"])
        for key in ("model", "input_tokens", "output_tokens"):
            self.assertIn(key, report["gaps"])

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
