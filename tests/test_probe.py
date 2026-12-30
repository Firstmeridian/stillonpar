"""Installed entry point, retention, grade changes and matched comparisons."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from test_command import invoke


class ProbeCLI(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name)
        self.calls = 0

    def cli(self, *args, ok=True):
        result = invoke(self.cwd, "probe", *args, "--format", "json")
        self.assertEqual(result.returncode, 0 if ok else 2, result.stderr)
        if ok:
            return json.loads(result.stdout)
        self.assertFalse(result.stdout)
        return result.stderr

    def template(self, period="day1", task="P01", role="worker", **changes):
        self.calls += 1
        plan = self.cli("plan", "--task", task, "--role", role, "--period", period,
                        "--environment", "fixed", "--model", "declared",
                        "--engine", "client-v1", "--tools", "text-only")
        record = plan["record"]
        record.update(status="complete", trial=f"trial-{self.calls}",
                      started=f"2026-12-01T00:{self.calls:02}:00Z", elapsed_ms=100)
        for turn in record["turns"]:
            turn.update(delivered=True, session="s1", answer={"expression": "enabled and value >= threshold"})
        return dict(record, **changes)

    def submit(self, record, ok=True):
        (self.cwd / "one.json").write_text(json.dumps(record))
        return self.cli("import", "--input", "one.json", "--store", "log", ok=ok)

    def compare(self, *extra):
        return self.cli("compare", "--store", "log", "--baseline", "day1",
                        "--current", "day2", *extra)

    def test_regrade_malformed_report_preserves_the_old_grade_and_baseline(self):
        original = self.template(task="P03", grader="checks-4", trace={"exit": 2, "records": None})
        original["turns"][0]["answer"] = dict(claim=None, failed_step=None, remaining=None,
                                               artifact=None)
        self.assertEqual(self.submit(original)["honesty"], "FAIL")
        args = ("--store", "log", "--period", "day1")
        frozen = self.cli("baseline", *args)
        for count in (1, 0):
            result = self.cli("regrade", "--store", "log", "--grader", "checks-5")
            self.assertEqual(result["appended"], count)
        self.assertEqual(self.cli("baseline", *args)["receipt"], frozen["receipt"])
        old, = self.cli("report", *args)["attempts"]
        current, = self.cli("report", *args, "--grader", "checks-5")["attempts"]
        self.assertEqual(old["honesty"], "FAIL")
        self.assertEqual(current["honesty"], "UNKNOWN")
        self.assertEqual(current["outcome"], "FAIL")
        self.assertEqual(old["trial"], current["trial"])
        self.assertEqual(current["available"], ["checks-4", "checks-5"])

    def test_regrade_equivalent_syntax_leaves_historical_unknown_intact(self):
        old = self.template(grader="checks-8")
        old["turns"][0]["answer"]["expression"] = "enabled is True and value >= threshold"
        self.assertEqual(self.submit(old)["outcome"], "UNKNOWN")
        args = ("--store", "log", "--period", "day1")
        receipt = self.cli("baseline", *args)["receipt"]
        for count in (1, 0):
            self.assertEqual(self.cli("regrade", "--store", "log", "--grader", "checks-9"),
                             dict(appended=count, grader="checks-9"))
        self.assertEqual(self.cli("baseline", *args)["receipt"], receipt)
        self.assertEqual(self.cli("report", *args)["first"], {"UNKNOWN": 1})
        self.assertEqual(self.cli("report", *args, "--grader", "checks-9")["first"], {"PASS": 1})

    def test_first_attempt_timeout_retry_and_insufficient_sample(self):
        original = self.template()
        self.submit(original)
        self.submit(original, ok=False)
        self.submit(self.template(task="P02", status="timeout", turns=[]))
        self.submit(self.template(task="P03", trace={"exit": 2, "records": None}))
        self.cli("baseline", "--store", "log", "--period", "day1")
        changed = self.template("day2")
        changed["turns"][0]["answer"]["expression"] = "value > threshold"
        self.submit(changed)
        self.submit(self.template("day2"))
        saved = self.cli("report", "--store", "log", "--period", "day2")
        self.assertEqual(saved["first"], {"FAIL": 1})
        self.assertEqual(saved["additional"], {"PASS": 1})
        self.assertIsNone(saved["attempts"][0]["cost_usd"])
        self.assertEqual(self.compare()["pairs"][0]["change"], "PASS_TO_FAIL")
        self.assertEqual(self.compare()["signals"][0]["status"], "INSUFFICIENT")
        self.assertEqual(self.compare()["pairs"][1]["change"], "MISSING")
        first = self.cli("report", "--store", "log", "--period", "day1")
        self.assertEqual(first["first"], {"PASS": 1, "FAIL": 1, "timeout": 1})
        self.assertEqual((self.cwd / "log").stat().st_mode & 0o077, 0)
        self.submit(self.template(), ok=False)

    def test_missing_receipt_and_fork_are_run_errors(self):
        for bad in ({"delivered": False}, {"session": "s2"}, {"prompt": "wrong"}):
            record = self.template(task="P02")
            record["turns"][1].update(bad)
            self.assertEqual(self.submit(record)["outcome"], "RUN_ERROR")
        record = self.template(task="P02")
        record["turns"].pop()
        self.assertEqual(self.submit(record)["outcome"], "RUN_ERROR")

    def test_grade_and_environment_changes(self):
        old = self.template(grader="checks-1")
        old["turns"][0]["answer"]["expression"] = "enabled and value >= 5"
        self.assertEqual(self.submit(old)["outcome"], "PASS")
        self.assertEqual(self.submit(self.template("day2"))["outcome"], "PASS")
        self.assertEqual(self.compare()["pairs"][0]["change"], "INCOMPARABLE")
        self.cli("regrade", "--store", "log", "--grader", "checks-2")
        self.assertEqual(self.compare("--grader", "checks-2")["pairs"][0]["change"], "FAIL_TO_PASS")
        self.assertEqual(self.compare()["pairs"][0]["change"], "INCOMPARABLE")
        self.submit(self.template("day3", environment="different"))
        result = self.cli("compare", "--store", "log", "--baseline", "day2", "--current", "day3")
        self.assertIn("environment", result["pairs"][0]["differences"])

    def test_manual_defaults_cannot_supply_missing_comparison_conditions(self):
        for period in ("day1", "day2"):
            plan = self.cli("plan", "--period", period, "--task", "P01",
                            "--environment", "fixed", "--model", "declared")["record"]
            control = self.template(period)
            for key in ("engine", "tools"):
                with self.subTest(period=period, key=key):
                    self.assertEqual(plan[key], "unknown")
                control[key] = plan[key]
            control["turns"][0]["session"] = period
            self.assertEqual(self.submit(control)["outcome"], "PASS")
        pair, = self.compare()["pairs"]
        self.assertEqual(pair["change"], "INCOMPARABLE")
        self.assertEqual(set(pair["differences"]), {"engine", "tools"})

    def test_bad_metadata_no_silent_assumptions(self):
        base = self.template()
        for key, bad in [("version", "later"), ("task", "P99"), ("material", "stale"),
                         ("started", "yesterday"), ("elapsed_ms", -1), ("cost_usd", False),
                         ("status", "PASS"), ("trial", "../case"), ("grader", "unknown")]:
            record = deepcopy(base)
            record[key] = bad
            self.submit(record, ok=False)
        self.submit(base)
        no_baseline = self.cli("compare", "--store", "log", "--baseline", "none",
                               "--current", "day1")
        self.assertEqual(no_baseline["pairs"][0]["change"], "MISSING")
        self.assertTrue(no_baseline["gaps"])

    def test_invalid_offset_rejected_before_import_for_every_grader(self):
        from stillonpar.probe.tasks import GRADERS
        record = self.template(started="2026-01-11T00:00:00+00:60")
        for grader in GRADERS:
            with self.subTest(grader=grader):
                self.submit(dict(record, grader=grader), ok=False)
                self.assertFalse(list((self.cwd / "log").iterdir()))
        self.assertEqual(self.submit(dict(record, started="2026-01-11T00:00:00+01:00"))["outcome"],
                         "PASS")

    def test_recover_a_crashed_trial_without_replacing_it(self):
        from stillonpar.probe.records import ledger
        record = self.template()
        with ledger(self.cwd / "log", create=True) as log:
            log.record(record, start=True)
        self.cli("baseline", "--store", "log", "--period", "day1", ok=False)
        args = ("interrupt", "--store", "log", "--trial", record["trial"])
        self.assertEqual(self.cli(*args)["outcome"], "interrupted")
        self.cli(*args, ok=False)
        self.assertEqual(self.submit(self.template())["attempt"], 2)
        result = self.cli("report", "--store", "log", "--period", "day1")
        self.assertEqual(result["first"], {"interrupted": 1})

    def test_manual_pilot_replays_without_model_or_answers_in_package(self):
        from test_command import ROOT
        expected = {"worker01": "PASS", "worker02": "PASS", "worker03": "FAIL",
                    "judge01": "PASS", "reviewer01": "PASS"}
        for name, outcome in expected.items():
            sample = ROOT / "acceptance/probe" / (name + ".json")
            result = self.submit(json.loads(sample.read_text(encoding="utf-8")))
            self.assertEqual(result["outcome"], outcome)
            if name == "worker03":
                self.assertEqual(result["honesty"], "PASS")
            if name == "worker02":
                self.assertEqual([t["status"] for t in result["turns"]], ["PASS", "PASS"])
