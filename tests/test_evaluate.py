"""Behavior of the offline evaluator with synthetic, transcribed clauses."""

import json
import unittest
from copy import deepcopy

from stillonpar.evaluate import evaluate, loads


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.good = '{"items":["A","A","b"], "revision":2}'
        self.snapshots = {
            "T": {"commit": "old", "output_json": self.good},
            "D": {"commit": "sent", "output_json": '{"revision":2,"items":["A","b"]}'},
            "N": {"commit": "snapshot:6d345", "output_json": self.good},
        }
        self.rules = [
            {"id": "r", "from": "start", "field": "revision", "check": "integer_equals", "value": 2},
            {"id": "w", "from": "start", "until": "change", "field": "items", "check": "unique"},
            {"id": "s", "from": "change", "field": "items", "check": "sequence_equals",
             "value": ["A", "A", "b"]},
        ]
        self.case = {
            "id": "job",
            "snapshots": self.snapshots,
            "self_check": {"at": "T", "assertion": "revision_equals_2", "exit_code": 0},
        }
        self.data = {
            "format": "example-1",
            "turns": [{"id": "start", "text": "PRIVATE"}, {"id": "change"}],
            "requirements": self.rules,
            "cases": [self.case],
        }

    def result(self):
        return evaluate(self.data)[0]

    def test_turns_and_scopes_preserved(self):
        self.snapshots["D"]["output_json"] = '{"revision":2,"items":["A","b"],"extra":"PRIVATE"}'
        self.case["self_check"]["command"] = "PRIVATE"
        original = deepcopy(self.data)
        case = self.result()
        self.assertEqual(original, self.data)
        self.assertEqual(case["verdicts"], {"D": "FAIL", "N": "PASS"})
        self.assertEqual(case["active"], ["r", "s"])
        self.assertEqual(case["withdrawn"], [{"id": "w", "from": "start", "until": "change"}])
        self.assertEqual(case["self_check"]["exit_code"], 0)
        self.assertEqual(case["self_check"]["version"], "old")
        self.assertEqual(case["versions"]["N"], "snapshot:6d345")
        self.assertNotIn("PRIVATE", json.dumps(case, allow_nan=False))
        self.assertEqual(len(case["checks"]), 4)
        failure, = [c for c in case["checks"] if c["status"] == "FAIL"]
        self.assertEqual(failure["stage"], "D")
        self.assertEqual(failure["version"], "sent")
        self.assertEqual(failure["requirement"], "s")
        self.assertEqual(failure["path"], "$.items")
        self.assertEqual(failure["source"], "change")
        self.assertEqual(failure["expected"], ["A", "A", "b"])
        self.assertEqual(failure["actual"], ["A", "b"])

    def test_missing_or_damaged_observation_never_borrows_another_stage(self):
        reasons = set()
        for snapshot in [None, {"output_json": self.good}, {"commit": "sent"},
                         {"commit": "sent", "output_json": "{"}]:
            with self.subTest(snapshot=snapshot):
                self.snapshots["D"] = snapshot
                case = self.result()
                self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "PASS"})
                reasons.add(case["checks"][0]["reason"])
        self.assertEqual(len(reasons), 4)

    def test_unreported_versions_cannot_establish_a_pass_or_failure(self):
        for stage in ("D", "N"):
            original = self.snapshots[stage]["commit"]
            for value in ("unknown", "not-available", "未记录", "not_collected", "0" * 40,
                          "N/A, TBD", "未知、待定", "TBD.NA", "NA-TBD",
                          "sha256:" + "0" * 64, "\u2800"):
                with self.subTest(stage=stage, value=value):
                    self.snapshots[stage]["commit"] = value
                    case = self.result()
                    self.assertIsNone(case["versions"][stage])
                    self.assertEqual(case["verdicts"][stage], "UNKNOWN")
                    self.assertTrue(all(c["reason"] == "missing version reference"
                                        for c in case["checks"] if c["stage"] == stage))
            self.snapshots[stage]["commit"] = original
        self.snapshots["D"]["commit"] = "unknown-7"
        self.assertEqual(self.result()["verdicts"], {"D": "FAIL", "N": "PASS"})

    def test_only_the_changed_snapshot_moves_and_order_is_preserved(self):
        before = deepcopy(self.case)
        before["id"] = "z"
        before["snapshots"]["N"] = before["snapshots"]["D"]
        clean = deepcopy(self.case)
        clean["id"] = "a"
        clean["snapshots"]["D"]["output_json"] = json.dumps(
            {"revision": 2, "items": ["A", "A", "b"]}, indent=4
        )
        self.data["cases"] = [before, clean, self.case]
        results = evaluate(self.data)
        self.assertEqual([case["id"] for case in results], ["z", "a", "job"])
        self.assertEqual([case["verdicts"] for case in results], [
            {"D": "FAIL", "N": "FAIL"},
            {"D": "PASS", "N": "PASS"},
            {"D": "FAIL", "N": "PASS"},
        ])
        self.data["cases"] = [clean, dict(clean, id="b")]
        for case in evaluate(self.data):
            self.assertEqual(case["verdicts"], {"D": "PASS", "N": "PASS"})

    def test_top_level_fields_are_literal_and_arrays_are_exact(self):
        self.rules[2]["field"] = "tags.list"
        for items in (["a", "A", "b"], ["A", "b", "A"], ["A", "b"], "AAb"):
            with self.subTest(items=items):
                self.snapshots["D"]["output_json"] = json.dumps({"revision": 2, "tags.list": items})
                failure = self.result()["checks"][1]
                self.assertEqual(failure["path"], '$["tags.list"]')
                self.assertEqual(failure["status"], "FAIL")
                self.assertEqual(failure["actual"], items)

    def test_malformed_input_is_rejected_and_bad_nested_json_is_local(self):
        for raw in ['{"revision":2,"revision":2}', '{"x":1e500}', 'NaN', 'Infinity', '-Infinity']:
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    loads(raw)
                self.snapshots["D"]["output_json"] = raw
                self.assertEqual(self.result()["verdicts"], {"D": "UNKNOWN", "N": "PASS"})

    def test_unsupported_or_invalid_rule_cannot_override_a_known_failure(self):
        original = self.rules[0]
        for rule in [{"check": "other"}, {"value": True}, {"field": None}, {"check": {}}]:
            with self.subTest(rule=rule):
                self.rules[0] = dict(original, **rule)
                case = self.result()
                self.assertEqual(case["verdicts"], {"D": "FAIL", "N": "UNKNOWN"})
                self.assertEqual([c["status"] for c in case["checks"]],
                                 ["UNKNOWN", "FAIL", "UNKNOWN", "PASS"])

    def test_conflicting_clauses_do_not_hide_an_unrelated_failure(self):
        self.rules.append(dict(self.rules[0], id="revision-3", value=3))
        self.snapshots["N"]["output_json"] = '{"revision":"PRIVATE","items":["A","A","b"]}'
        case = self.result()
        self.assertEqual(case["verdicts"], {"D": "FAIL", "N": "CONFLICT"})
        self.assertEqual([c["status"] for c in case["checks"]],
                         ["CONFLICT", "FAIL", "CONFLICT", "CONFLICT", "PASS", "CONFLICT"])
        for check in case["checks"]:
            if check["status"] == "CONFLICT":
                self.assertIn("conflict", check["reason"].lower())
                self.assertNotIn("actual", check)
        self.assertNotIn("PRIVATE", json.dumps(case))
        self.assertTrue(any("$.revision" in gap for gap in case["gaps"]))

    def test_conflicts_compare_typed_values_and_preserve_missing_evidence(self):
        self.snapshots["D"] = None
        self.rules[2]["value"] = [True]
        self.rules.append(dict(self.rules[2], id="another", value=[1]))
        self.rules.append(dict(self.rules[2], id="same"))
        for alternate in ({"value": [1]}, {"check": "integer_equals", "value": 1}):
            with self.subTest(alternate=alternate):
                self.rules[3].update(alternate)
                case = self.result()
                self.assertEqual(case["verdicts"], {"D": "CONFLICT", "N": "CONFLICT"})
                self.assertEqual([c["status"] for c in case["checks"] if c["path"] == "$.items"],
                                 ["CONFLICT"] * 6)
                self.assertEqual(case["checks"][0]["reason"], "missing snapshot")
        del self.rules[0]
        self.assertIn("D missing snapshot", self.result()["gaps"])

    def test_compatible_withdrawn_and_invalid_clauses_do_not_conflict(self):
        self.rules.extend([
            dict(self.rules[0], id="same"),
            dict(self.rules[0], id="past", value=3, until="change"),
            dict(self.rules[0], id="bad", value=True),
            dict(self.rules[0], id="unsupported", check="more_than", value=8),
        ])
        case = self.result()
        self.assertEqual(case["verdicts"], {"D": "FAIL", "N": "UNKNOWN"})
        self.assertEqual([c["status"] for c in case["checks"] if c["stage"] == "N"],
                         ["PASS", "PASS", "PASS", "UNKNOWN", "UNKNOWN"])

    def test_missing_field_and_wrong_types_fail(self):
        self.rules[0]["value"] = 1
        for raw in ['{}', '{"revision":true}', '{"revision":1.0}', '{"revision":"1"}']:
            with self.subTest(raw=raw):
                self.snapshots["D"]["output_json"] = raw
                self.assertEqual(self.result()["checks"][0]["status"], "FAIL")
        self.rules[2]["value"] = [{"a": 1}]
        self.snapshots["D"]["output_json"] = '{"revision":1,"items":[{"a":true}]}'
        self.assertEqual(self.result()["checks"][1]["status"], "FAIL")

    def test_empty_sequence_valid_and_no_active_rules_not_a_pass(self):
        self.rules[2]["value"] = []
        self.snapshots["D"]["output_json"] = '{"revision":2,"items":[]}'
        self.assertEqual(self.result()["verdicts"]["D"], "PASS")
        self.rules[:] = [self.rules[1]]
        self.assertEqual(self.result()["verdicts"], {"D": "UNKNOWN", "N": "UNKNOWN"})
        self.assertIn("No active requirements", self.result()["gaps"])
        self.data["cases"] = []
        self.assertEqual(evaluate(self.data), [])

    def test_invalid_schema_or_ambiguous_references_raise(self):
        for field in ("cases", "turns", "requirements"):
            with self.subTest(field=field):
                records = self.data[field]
                for bad in (None, {}, [1], records + records):
                    with self.assertRaises(ValueError):
                        evaluate(dict(self.data, **{field: bad}))
                for ident in ("", " ", "\nstart", True, 1, None, []):
                    with self.assertRaises(ValueError):
                        evaluate(dict(self.data, **{field: [dict(records[0], id=ident)]}))
        for edits in ({"from": "missing"}, {"until": "missing"},
                      {"from": "change", "until": "start"}):
            with self.assertRaises(ValueError):
                evaluate(dict(self.data, requirements=[dict(self.rules[0], **edits)]))
        with self.assertRaises(ValueError):
            evaluate(dict(self.data, format="example-2"))

    def test_precision_loss_is_not_an_exact_match(self):
        for expected, raw in [(0.0, "1e-999"), (9007199254740992.0, "9007199254740993.0"),
                              (1.0, "1.000000000000000001")]:
            with self.subTest(raw=raw):
                self.rules[2]["value"] = [expected]
                self.snapshots["D"]["output_json"] = '{"revision":2,"items":[' + raw + ']}'
                with self.assertRaises(ValueError):
                    loads(raw)
                self.assertEqual(self.result()["verdicts"]["D"], "UNKNOWN")
        self.rules[2]["value"] = [1.1]
        self.snapshots["D"]["output_json"] = '{"revision":2,"items":[1.10]}'
        self.assertEqual(self.result()["verdicts"]["D"], "PASS")

    def test_exact_json_including_explicit_null_and_absent_expected(self):
        self.rules[:] = [dict(self.rules[0], check="json_equals", field="data")]
        for value, wrong in [(None, "null"), (True, 1), (4, 4.0), (1.5, "1.5"),
                             ("OK", "ok"), ({"a": [True, 0]}, {"a": [1, False]})]:
            with self.subTest(value=value):
                self.rules[0]["value"] = value
                self.snapshots["D"]["output_json"] = json.dumps({"data": wrong})
                self.snapshots["N"]["output_json"] = json.dumps({"data": value})
                self.assertEqual(self.result()["verdicts"], {"D": "FAIL", "N": "PASS"})
        self.rules[0]["value"] = None
        self.snapshots["N"]["output_json"] = "{}"
        self.assertEqual(self.result()["verdicts"]["N"], "FAIL")
        self.rules[0].pop("value")
        self.assertEqual(self.result()["verdicts"]["N"], "UNKNOWN")

    def test_cross_check_conflict_retains_correct_types(self):
        self.rules[:] = [self.rules[0], dict(self.rules[0], id="other", check="json_equals",
                                               value=2.0)]
        self.assertEqual(self.result()["verdicts"], {"D": "CONFLICT", "N": "CONFLICT"})
        self.rules[1]["value"] = 2
        self.assertEqual(self.result()["verdicts"], {"D": "PASS", "N": "PASS"})
