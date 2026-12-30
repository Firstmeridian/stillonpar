"""An observation window and a session have the same scope across retries."""
from tempfile import TemporaryDirectory
import unittest
from uuid import UUID

from stillonpar.probe import analysis, records, tasks
from test_probe_validity import window
from test_probe_windows import run_record, scored


SESSION = UUID("af657314-c5ab-4bd1-a350-54d5f9584f70")


class SessionIdentity(unittest.TestCase):
    def test_uuid_spelling_does_not_make_trials_independent(self):
        def match(alias):
            def edit(run, i):
                if i in (1, 10):
                    run["turns"][0]["session"] = str(SESSION) if i == 1 else alias
            return window(edit, grader="checks-5")

        for alias in (str(SESSION).upper(), SESSION.hex, "{" + str(SESSION) + "}",
                      SESSION.urn.upper(), records.digest(str(SESSION))):
            with self.subTest(alias=alias):
                result = match(alias)
                self.assertEqual(result["signals"][0]["status"], "INSUFFICIENT")
                self.assertIn("reused", str(result["gaps"]))
        other = match(str(UUID(int=SESSION.int + 1)))
        self.assertEqual(other["signals"][0]["status"], "RECHECK_DECLINE")
        self.assertEqual(other["signals"][0]["sign_p"], 0.0078125)
        self.assertEqual(other["comparison"], "matched-4")

    def test_missing_uuid_suppresses_even_legacy_comparisons(self):
        nil = UUID(int=0)
        for alias in ("{" + str(nil) + "}", nil.urn, nil.urn.upper()):
            def edit(run, i):
                if i == 7:
                    run["turns"][0]["session"] = alias
            with self.subTest(alias=alias):
                result = window(edit, grader="checks-5")
                self.assertEqual(result["pairs"][7]["before"]["outcome"], "PASS")
                self.assertEqual(result["signals"][0]["status"], "INSUFFICIENT")
                self.assertIsNone(result["signals"][0]["sign_p"])

    def test_regrade_keeps_prior_receipts_and_scores(self):
        root = self.enterContext(TemporaryDirectory())
        with records.ledger(root) as log:
            for i, aliases in enumerate([(SESSION.urn, SESSION.hex.upper()),
                                         (UUID(int=0).urn, UUID(int=0).urn)]):
                trial = run_record("P02", "worker", i)
                trial["grader"] = "checks-5"
                for step, alias in zip(trial["turns"], aliases, strict=True):
                    step["session"] = alias
                log.record(trial)
            self.assertEqual(tasks.CURRENT, "checks-6")
            self.assertEqual(log.regrade(tasks.CURRENT), 2)
            self.assertEqual(log.regrade(tasks.CURRENT), 0)
        with records.ledger(root) as log:
            for i, (old, new) in enumerate([("RUN_ERROR", "PASS"), ("PASS", "RUN_ERROR")]):
                self.assertEqual(analysis.report(log, f"p{i}", "checks-5")["first"], {old: 1})
                self.assertEqual(analysis.report(log, f"p{i}", tasks.CURRENT)["first"], {new: 1})
            first, second = log.runs.values()
            self.assertEqual(first["turns"][0]["session"], SESSION.urn)
            self.assertEqual(second["turns"][1]["session"], UUID(int=0).urn)

    def test_opaque_aliases_remain_case_sensitive(self):
        def edit(run, i):
            run["turns"][0]["answer"] = {"expression": "False" if i < 8 else
                                         "enabled and threshold <= value"}
            if i in (1, 10):
                run["turns"][0]["session"] = "Trial" if i == 1 else "trial"
        result = window(edit)
        self.assertEqual(result["signals"][0]["status"], "RECHECK_IMPROVEMENT")
        self.assertEqual(result["signals"][0]["sign_p"], 0.0078125)
        item = run_record("P02", "worker", 2)
        item["turns"][0]["session"] = "Trial"
        item["turns"][1]["session"] = "trial"
        self.assertEqual(records.assess(item, tasks.CURRENT)["outcome"], "RUN_ERROR")


class BaselineWindow(unittest.TestCase):
    def test_baseline_retry_must_finish_strictly_before_current_window(self):
        for elapsed, status in ((499, "RECHECK_DECLINE"), (500, "INSUFFICIENT"),
                                (501, "INSUFFICIENT"), (None, "INSUFFICIENT")):
            with self.subTest(elapsed=elapsed):
                retry = run_record("P01", "worker", 20)
                retry.update(period="p7", attempt=2, started="2026-03-09T11:59:59.500000Z",
                             elapsed_ms=elapsed)
                result = window(lambda r, i: None, extras=[scored(retry)])
                signal, = result["signals"]
                self.assertEqual(signal["status"], status)
                self.assertEqual(signal["changes"], {"PASS_TO_FAIL": 8})
                self.assertEqual(signal["sign_p"], 0.0078125 if elapsed == 499 else None)
                if elapsed != 499:
                    self.assertTrue(result["gaps"])

    def test_unrelated_retry_does_not_affect_matched_first_attempts(self):
        for role, period in (("worker", "p8"), ("reviewer", "p7"), ("worker", "outside")):
            with self.subTest(role=role, period=period):
                retry = run_record("P01", role, 20)
                retry.update(period=period, attempt=2, elapsed_ms=None)
                result = window(lambda r, i: None, extras=[scored(retry)])
                self.assertEqual(result["signals"][0]["status"], "RECHECK_DECLINE")
