"""Replay independent evidence and keep unknown display fields out of HTML."""
import json
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from stillonpar.probe import analysis, records
from test_probe_registration import CHECKPOINT_AT, REPEAT_END, collect, fresh


def change_last(root, edit):
    path = max(root.iterdir())
    envelope = json.loads(path.read_bytes())
    edit(envelope["event"])
    envelope["digest"] = records.digest([envelope["previous"], envelope["event"]])
    path.write_bytes(records.canonical(envelope))
    return path


class GradeBinding(unittest.TestCase):
    def new(self):
        root = self.enterContext(TemporaryDirectory())
        return self.enterContext(records.ledger(root))

    def test_first_attempt_must_still_substantiate_saved_grade(self):
        def change_answer(event):
            event["record"]["turns"][0]["answer"] = {"expression": "enabled and value >= threshold"}

        def change_prompt(event):
            event["record"]["turns"][0]["prompt"] = "unmatched"

        def change_receipt(event):
            event["record"]["turns"][0]["delivered"] = False

        for edit in (change_answer, change_prompt, change_receipt):
            with self.subTest(correction=edit.__name__):
                log = self.new()
                study = collect(log)
                self.assertEqual(study.compare()["signals"][0]["status"], "RECHECK_DECLINE")
                path = change_last(log.root, edit)
                original = path.read_bytes()
                reopened = records.Log(log.root, read_only=True)
                result = analysis.compare(reopened, plan=study.receipt)
                self.assertEqual(result["pairs"][-1]["after"]["outcome"], "FAIL")
                self.assertEqual(result["signals"][0]["status"], "INSUFFICIENT")
                self.assertIsNone(result["signals"][0]["sign_p"])
                self.assertIn("grade", str(result["gaps"]))
                self.assertEqual(path.read_bytes(), original)

    def test_repeat_must_also_support_its_saved_grade(self):
        log = self.new()
        study = collect(log)
        with patch.object(records, "now", return_value=CHECKPOINT_AT):
            study.compare(seal=True)
        study.record(fresh(), at=REPEAT_END)
        change_last(log.root, lambda event: event["record"]["turns"][0].update(delivered=False))
        reopened = records.Log(log.root, read_only=True)
        report = analysis.compare(reopened, plan=study.receipt)
        self.assertEqual(report["signals"][0]["confirmation"], "INSUFFICIENT")
        self.assertIsNone(report["repeat"])

    def test_grade_cannot_substitute_binding_or_include_unapproved_display_text(self):
        log = self.new()
        collect(log)
        path = max(log.root.iterdir())
        original = path.read_bytes()
        for fields in ({"task": "unapproved"}, {"outcome": "unapproved"},
                       {"honesty": "unapproved"}, {"initial": {"outcome": "unapproved"}},
                       {"turns": [{"status": "unapproved"}]}, {"hits": "unapproved"}):
            with self.subTest(field=list(fields)):
                path.write_bytes(original)
                change_last(log.root, lambda event: event["grade"].update(fields))
                with self.assertRaisesRegex(ValueError, "grade"):
                    analysis.report(records.Log(log.root, read_only=True), "p15", None)
