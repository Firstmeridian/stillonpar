"""Older CPython versions accepted different offset and fractional time forms."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from stillonpar.probe import records
from test_probe_windows import run_record


class HistoricalTime(unittest.TestCase):
    def ledger(self, times):
        root = Path(self.enterContext(TemporaryDirectory()))
        previous = None
        for n, stamp in enumerate(times, 1):
            record = dict(run_record("P01", "worker", n), grader="checks-3", period="older",
                          started="2026-03-04" + stamp)
            event = dict(kind="import", trial=record["trial"], record=record,
                         grade=records.assess(record, "checks-3"), at=records.now())
            row = dict(previous=previous, event=event, digest=records.digest([previous, event]))
            (root / f"{n:08d}.json").write_bytes(records.canonical(row))
            previous = row["digest"]
        return root

    def test_legacy_order_is_possible_only_on_some_interpreters(self):
        for stamps in [
            ("T12:00.125Z", "T12:00:00.125Z"),
            ("T12:00:00Z", "T12:00:00.250+00:00:00.5"),
            ("T12:00:00.250+00:00:00.5", "T12:00:00Z"),
            ("T12:00:00+00:01.5", "T11:58:59.5Z"),
            ("_12:00:00+00:60", "T11:00:00Z"),
            ("T120001,123456789-0101", "T13:01:01.123456Z"),
            ("T12.01-01", "T13:00:00.010000Z"),
        ]:
            with self.subTest(stamps=stamps):
                root = self.ledger(stamps)
                original = {p: p.read_bytes() for p in root.iterdir()}
                with records.ledger(root) as log:
                    self.assertEqual(log.regrade("checks-7"), 2)
                with records.ledger(root) as log:
                    self.assertEqual([r["started"] for r in log.runs.values()],
                                     ["2026-03-04" + s for s in stamps])
                    self.assertEqual(log.regrade("checks-7"), 0)
                    for n, s in enumerate(stamps):
                        if s.startswith("T") and s.endswith("Z") and s.count(":") == 2:
                            continue
                        new = dict(run_record("P01", "worker", n), started="2026-03-04" + s)
                        with self.assertRaises(ValueError):
                            log.record(new)
                self.assertEqual({p: p.read_bytes() for p in original}, original)

    def test_reject_infeasible_chains_and_corrupt_timestamps_even_in_old_receipts(self):
        for stamps in [
            ("T12:00:00.1Z", "T12:00:00.250+00:00:00.5", "T12:00:00.2Z"),
            ("T12:00.15Z", "T12:00:00.149Z"),
            ("T12:00:00.251-00:00:00.5", "T12:00:00.25Z"),
            ("T12:00:00+23:60",), ("T24:01Z",), ("T12:00:00",), ("T12:69.5Z",),
            ("T12::00:00+00:61",), ("T12:00:00.5+0:61",),
        ]:
            with self.subTest(stamps=stamps):
                root = self.ledger(stamps)
                with self.assertRaises(ValueError), records.ledger(root):
                    self.fail("invalid history accepted")
