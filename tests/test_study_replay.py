"""Detect cached answers, changed types, ordering and inaccurate non-alarm actions."""
import importlib.util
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
