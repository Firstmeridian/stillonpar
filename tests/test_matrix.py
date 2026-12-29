"""Independent T01 oracle over ordinary representable JSON values."""
from itertools import product
import json
import unittest

from stillonpar.evaluate import evaluate
from stillonpar.report import render, report


def canonical(value):
    # The types matter. JSON spelling after a round trip retains 1 vs true vs 1.0.
    return json.dumps(value, ensure_ascii=True, sort_keys=True)


def variants(field, expected):
    values = [0, 1, -1, 2**64, True, False, None, 1.0, "1", {}, [True], [1], [0.0],
              ["a", "b", "a"], ["a", "b"], ["A", "b", "a"], [],
              [{"y": [True, 4.0], "x": 3}], [{"x": 3, "y": [1, 4.0]}], expected]
    for value in values:
        yield ({"commit": "test", "output_json": canonical({field: value})},
               "PASS" if canonical(value) == canonical(expected) else "FAIL")
    yield None, "UNKNOWN"
    yield {"output_json": canonical({field: expected})}, "UNKNOWN"
    yield {"commit": "test"}, "UNKNOWN"
    yield {"commit": "test", "output_json": "{"}, "UNKNOWN"
    yield {"commit": "test", "output_json": "{}"}, "FAIL"


class MatrixTest(unittest.TestCase):
    def test_independent_stage_and_action_matrix(self):
        actions = {
            "PASS": {"PASS": "PASS", "FAIL": "NOT_REPRODUCED", "UNKNOWN": "RECOVER"},
            "FAIL": dict.fromkeys(("PASS", "FAIL", "UNKNOWN"), "FIX"),
            "UNKNOWN": dict.fromkeys(("PASS", "FAIL", "UNKNOWN"), "RECOVER"),
        }
        targets = [0, 1, -1, 2**64, [True], [1], [0.0], ["a", "b", "a"], [],
                   [{"x": 3, "y": [True, 4.0]}]]
        for field, expected in product(["token", "tag.key", "中文", 'q"[]'], targets):
            with self.subTest(field=field, expected=expected):
                rule = "integer_equals" if type(expected) is int else "sequence_equals"
                pairs = list(product(variants(field, expected), repeat=2))
                cases = [{"id": str(i), "snapshots": {"D": d, "N": n}}
                         for i, ((d, _), (n, _)) in enumerate(pairs)]
                data = {"format": "example-1", "turns": [{"id": "x"}, {"id": "y"}],
                        "requirements": [
                            {"id": "active", "from": "y", "field": field,
                             "check": rule, "value": expected},
                            {"id": "past", "from": "x", "until": "y", "field": field,
                             "check": "integer_equals", "value": -2}],
                        "cases": cases[::-1]}
                output = report(evaluate(data))
                self.assertCountEqual([c["id"] for c in output["cases"]], [c["id"] for c in cases])
                visible = set(render(output).splitlines())
                for case in output["cases"]:
                    (_, d), (_, n) = pairs[int(case["id"])]
                    self.assertEqual(case["verdicts"], {"D": d, "N": n})
                    self.assertEqual(case["action"], actions[n][d])
                    line = f"{actions[n][d]}  {case['id']}  D={d}  N={n}  {case['recommendation']}"
                    if line not in visible:
                        self.fail(f"Missing verdict in terminal report: {line}")
