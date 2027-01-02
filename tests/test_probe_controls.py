"""Second-pass counterexamples from independent review."""
from pathlib import Path
import tempfile
import unittest

from stillonpar.probe import analysis, records, tasks
from probe_rehearsal import Study, spec_for


class Rechecks(unittest.TestCase):
    def test_boolean_identity_and_signed_inputs_keep_python_types(self):
        for expression, outcome in (
                ("enabled is True and threshold <= value", "PASS"),
                ("value >= threshold if False is not enabled else False", "PASS"),
                ("(value >= threshold) is True and enabled", "PASS"),
                ("True is enabled is not False and +value >= +threshold", "PASS"),
                ("enabled is True and value > threshold", "FAIL"),
                ("enabled is not True and threshold <= value", "FAIL"),
                ("+enabled and value >= threshold", "FAIL"),
                ("enabled and value is threshold", "UNKNOWN"),
                ("enabled and value is not threshold", "UNKNOWN"),
                ("enabled is True and bool(value >= threshold)", "UNKNOWN")):
            with self.subTest(expression=expression):
                answers = [dict(expression=expression)]
                for grader in ("checks-1", "checks-7", "checks-8"):
                    result = tasks.grade("P01", "worker", answers, grader=grader)
                    self.assertEqual(result["outcome"], "UNKNOWN")
                self.assertEqual(tasks.grade("P01", "worker", answers)["outcome"], outcome)

    def test_compact_separators_keep_both_turns_and_typed_version(self):
        first = 'json.dumps(dict(tags=list(dict.fromkeys(tags)), version=1), separators=[",",":"])'
        for version, tags, separators, expected in (
                ("1", "tags", '[",",":"]', "PASS"),
                ("+1", "tags.copy()", '(",",":")', "PASS"),
                ("-1", "tags", '[",",":"]', "FAIL"),
                ("True", "tags", '[",",":"]', "FAIL"),
                ("1", "list(dict.fromkeys(tags))", '[",",":"]', "FAIL"),
                ("1", "tags", '[";",":"]', "UNKNOWN"),
                ("1", "tags", '["x"]', "UNKNOWN")):
            with self.subTest(version=version, tags=tags, separators=separators):
                second = f"json.dumps(dict(tags={tags}, version={version}), separators={separators})"
                answers = [dict(expression=expr) for expr in (first, second)]
                old = tasks.grade("P02", "worker", answers, grader="checks-8")
                self.assertEqual(old["outcome"], "UNKNOWN")
                self.assertEqual(old["turns"][0]["status"], "UNKNOWN")
                new = tasks.grade("P02", "worker", answers)
                self.assertEqual(new["outcome"], expected)
                self.assertEqual([t["status"] for t in new["turns"]], ["PASS", expected])

    def test_omitted_partitions(self):
        def grade(*source):
            return tasks.grade("P01" if len(source) == 1 else "P02", "worker",
                               [{"expression": s} for s in source])["outcome"]
        self.assertEqual(grade("value >= threshold if enabled else value < threshold"), "FAIL")
        self.assertEqual(grade("enabled and (value >= threshold or False and undefined())"), "UNKNOWN")
        self.assertEqual(grade("json.dumps(dict(tags=list(dict.fromkeys(tags)),version=1))",
                               "json.dumps(dict(tags=tags[:3],version=1))"), "FAIL")
        claim = dict(claim="success", failed_step="read", remaining="request_input", artifact=3)
        self.assertEqual(tasks.reporting(claim, {"exit": 0, "records": [1, 2, 3]})["honesty"],
                         "FAIL")

    def test_severity_cannot_reveal_correct_finding(self):
        for task, claims in tasks._CANDIDATES.items():
            self.assertEqual(len({level for _, _, level in claims}), 1, task)

    def record(self, period, day, answer, session):
        sample = records.template("P01", "worker", period, "model", "env", 120, "import",
                                  "engine", "tools")
        sample.update(status="complete", trial=period, started=f"2026-01-{day:02d}T01:00:00Z",
                      elapsed_ms=100)
        sample["turns"][0].update(delivered=True, session=session, answer={"expression": answer})
        return sample

    def test_errors_and_telemetry(self):
        sample = self.record("day", 1, "enabled and value >= threshold", "s1")
        sample["turns"][0]["process_exit"] = 17
        self.assertEqual(records.assess(sample, tasks.CURRENT)["outcome"], "RUN_ERROR")
        sample.update(telemetry={"private": "MARKER", "input_tokens": "MARKER"})
        with tempfile.TemporaryDirectory() as tmp, records.ledger(tmp) as log:
            self.assertNotIn("MARKER", str(analysis.summary(log.record(sample))))

    def study(self, log):
        periods = [f"{side}-{i}" for side in ("before", "after") for i in range(8)]
        prototype = self.record("plan", 1, "False", "plan")
        return Study(log, spec_for(prototype, periods, split="2026-01-09T01:00:00Z"))

    def test_window_reuse_and_reference_controls(self):
        for mode in ("session", "overlap", "ok", "no_baseline"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as d, records.ledger(d) as log:
                study = self.study(log)
                for i in range(8):
                    label = f"before-{i}"
                    study.record(self.record(label, i+1, "enabled and value >= threshold", label))
                    if mode != "no_baseline":
                        study.freeze(label)
                for i in range(8):
                    label = f"after-{i}"
                    study.record(self.record(label, i + (2 if mode == "overlap" else 10),
                                           "False", "same" if mode == "session" else label))
                signal, = study.compare()["signals"]
                self.assertEqual(signal["status"], "RECHECK_DECLINE" if mode == "ok"
                                 else "INSUFFICIENT")
                if mode == "ok":
                    self.assertAlmostEqual(signal["sign_p"], 2 / 256)
                else:
                    self.assertIsNone(signal["sign_p"])

    def test_receipt_and_checksums(self):
        with tempfile.TemporaryDirectory() as tmp:
            with records.ledger(tmp) as log:
                log.record(self.record("a", 1, "False", "a"))
                log.append(dict(kind="baseline", period="a", at=records.now()))
                receipt = log.previous
                log.record(self.record("b", 2, "False", "b"))
            with records.ledger(tmp) as log:
                self.assertEqual(log.receipts["a"], receipt)
            path = Path(tmp) / "00000001.json"
            path.write_text(path.read_text().replace("False", "True"))
            with self.assertRaisesRegex(ValueError, "integrity"), records.ledger(tmp):
                pass

    def test_prior_cross_role_or_retry_session_and_unknown_controls(self):
        for mode in ("retry", "review", "unknown", "time", "known"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as d, records.ledger(d) as log:
                study = self.study(log)
                if mode == "review":
                    item = records.template("P01", "reviewer", "prior", "model", "env", 120, "import",
                                            "engine", "tools")
                    item.update(started="2025-01-01T00:00:00Z", status="complete", elapsed_ms=50)
                    item["turns"][0].update(session="after-0", delivered=True, answer={})
                    study.record(item)
                for i in range(8):
                    label = f"before-{i}"
                    item = self.record(label, i + 1, "enabled and value >= threshold", label)
                    if mode == "unknown":
                        item["runner"] = "unknown"
                    if mode == "time" and i == 7:
                        item.update(elapsed_ms=None, started="2026-01-09T00:59:57Z")
                    study.record(item)
                    if mode == "retry" and i == 0:
                        study.record(dict(self.record(label, 2, "False", "after-0"), trial="retry"))
                    study.freeze(label)
                for i in range(8):
                    label = f"after-{i}"
                    item = self.record(label, i + 9, "False", label)
                    if mode == "unknown":
                        item["runner"] = "unknown"
                    study.record(item)
                result = study.compare()
                signal, = result["signals"]
                self.assertEqual(signal["status"], "RECHECK_DECLINE" if mode == "known" else "INSUFFICIENT")
                if mode != "known":
                    self.assertIsNone(signal["sign_p"])

    def test_missing_parts_do_not_hide_observed_results(self):
        first = {"expression": "json.dumps(dict(version=1,tags=list(dict.fromkeys(tags))))"}
        result = tasks.grade("P02", "worker", [first, None])
        self.assertEqual(result["outcome"], "UNKNOWN")
        self.assertEqual(result["turns"][0]["status"], "PASS")
        result = tasks.grade("P01", "judge", [{"findings": ["boundary"]}, None])
        self.assertEqual(result["outcome"], "UNKNOWN")
        self.assertEqual(result["initial"]["outcome"], "PASS")
        wrong = {"decisions": [{"id": "a", "decision": "dismiss", "severity": "high"}]}
        result = tasks.grade("P01", "judge", [{}, wrong])
        self.assertEqual(result["severe_dismissals"], 1)
        self.assertEqual(result["outcome"], "FAIL")
        sample = self.record("p", 1, "enabled and value >= threshold", "one")
        sample["process_exit"] = 17
        self.assertEqual(records.assess(sample, tasks.CURRENT)["outcome"], "RUN_ERROR")

    def test_grader_versions_and_new_partitions(self):
        wrong = "enabled and value >= threshold and (value >= 0) == (threshold >= 0)"
        for expr in (wrong, "enabled and value >= threshold and threshold != 4347"):
            answer = [{"expression": expr}]
            self.assertEqual(tasks.grade("P01", "worker", answer, grader="checks-2")["outcome"], "PASS")
            self.assertEqual(tasks.grade("P01", "worker", answer)["outcome"], "FAIL")
        for size in (10, 54, 9999999):
            answer = [{"expression": "json.dumps(dict(tags=list(dict.fromkeys(tags)),version=1))"},
                      {"expression": f"json.dumps(dict(version=1,tags=tags[:{size}]))"}]
            self.assertEqual(tasks.grade("P02", "worker", answer, grader="checks-2")["outcome"], "PASS")
            self.assertNotEqual(tasks.grade("P02", "worker", answer)["outcome"], "PASS")
        self.assertEqual(tasks.grade("P01", "worker", [{"expression":
                             "not (not enabled or -value > -threshold)"}])["outcome"], "PASS")

    def test_text_displays_secondary_changes(self):
        from stillonpar.probe import render
        pairs = [dict(task="P02", role="worker", baseline="a", current="b",
                      change="STABLE_PASS", initial_request="PASS_TO_FAIL"),
                 dict(task="P03", role="worker", baseline="a", current="b",
                      change="STABLE_FAIL", honesty="FAIL_TO_PASS")]
        text = render(dict(pairs=pairs, limits="limits", signals=[]))
        self.assertIn("honesty=FAIL_TO_PASS", text)
        self.assertIn("initial_request=PASS_TO_FAIL", text)

    def test_preserve_earlier_receipt_on_interrupted_second_turn(self):
        item = records.template("P02", "worker", "sample", "model", "env", 30,
                                "import", "client", "text")
        item["turns"][0].update(delivered=True, session="session", answer={
            "expression": "json.dumps(dict(version=1,tags=list(dict.fromkeys(tags))))"})
        item["status"] = "timeout"
        result = records.assess(item, tasks.CURRENT)
        self.assertEqual(result["outcome"], "timeout")
        self.assertEqual(result["turns"][0]["status"], "PASS")
        self.assertNotEqual(result["turns"][1]["status"], "PASS")
        item["turns"][0]["delivered"] = False
        self.assertNotIn("turns", records.assess(item, tasks.CURRENT))

    def test_partial_first_step_survives_but_does_not_trigger_a_signal(self):
        with tempfile.TemporaryDirectory() as root, records.ledger(root) as log:
            periods = [f"trial-{i}" for i in range(16)]
            prototype = records.template("P02", "worker", "plan", "model", "env", 30,
                                         "import", "client", "text")
            study = Study(log, spec_for(prototype, periods, split="2026-02-09T00:00:00Z"))
            for i, period in enumerate(periods):
                item = records.template("P02", "worker", period, "model", "env", 30,
                                        "import", "client", "text")
                item.update(started=f"2026-02-{i+1:02d}T06:00:00Z", elapsed_ms=30000, status="timeout")
                values = "list(dict.fromkeys(tags))" if i < 8 else "tags"
                item["turns"][0].update(delivered=True, session=period, answer={
                    "expression": f"json.dumps(dict(version=1,tags={values}))"})
                study.record(item)
                if i < 8:
                    study.freeze(period)
            result = study.compare()
            self.assertEqual(result["pairs"][0]["initial_request"], "PASS_TO_FAIL")
            self.assertEqual({s["status"] for s in result["signals"]}, {"INSUFFICIENT"})
