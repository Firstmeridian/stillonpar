"""Second-pass counterexamples from independent review."""
from pathlib import Path
import tempfile
import unittest

from stillonpar.probe import analysis, records, tasks


class Rechecks(unittest.TestCase):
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

    def test_window_reuse_and_reference_controls(self):
        for mode in ("session", "overlap", "ok", "no_baseline"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as d, records.ledger(d) as log:
                old, new = [], []
                for i in range(8):
                    label = f"before-{i}"
                    old.append(label)
                    log.record(self.record(label, i+1, "enabled and value >= threshold", label))
                    if mode != "no_baseline":
                        log.append(dict(kind="baseline", period=label, at=records.now()))
                for i in range(8):
                    label = f"after-{i}"
                    new.append(label)
                    log.record(self.record(label, i + (2 if mode == "overlap" else 10),
                                           "False", "same" if mode == "session" else label))
                signal, = analysis.compare(log, old, new, None)["signals"]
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
