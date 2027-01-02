"""Contradictions between collection receipts must not backdate a decision."""
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from probe_rehearsal import Study, spec_for
from stillonpar.probe import analysis, confirmation, protocol, records, sampling
from test_probe_linked_sampling import confirm, delivery, frame
from test_probe_registration import (CHECKPOINT_AT, PERIODS, REPEAT_END, SUBMIT_AT,
                                     collect, fresh, review)
from test_probe_windows import run_record


def historical(log, **event):
    """Build a synthetic receipt under the earlier policy without changing its prefix."""
    row = dict(previous=log.previous, event=event, digest=records.digest([log.previous, event]))
    (log.root / log.filename()).write_bytes(records.canonical(row))
    return records.Log(log.root)


def retry(study, at, period="p15"):
    extra = run_record("P01", "worker", 18)
    extra.update(period=period)
    if period == "repeat":
        extra["started"] = "2026-04-01T03:02:00Z"
    study.record(extra, at=at)


class ReceiptClock(unittest.TestCase):
    def ledger(self):
        root = self.enterContext(TemporaryDirectory())
        return self.enterContext(records.ledger(root))

    def test_damaged_retry_receipt_cannot_restore_a_lead_or_enter_a_sample(self):
        valid = "2026-04-01T04:30:00Z"
        for period in ("p15", "repeat", "unrelated"):
            for stamp in (valid, "2026-04-01T04:30:00+00:60", "2026-04-01T04:30:00", None):
                with self.subTest(period=period, stamp=stamp):
                    log = self.ledger()
                    study = collect(log)
                    confirm(study)
                    original = study.compare()
                    if period == "unrelated":
                        first = dict(run_record("P01", "worker", 16), period=period)
                        study.record(first, at=valid)
                    extra = dict(run_record("P01", "worker", 18), period=period)
                    if period == "repeat":
                        extra["started"] = "2026-04-01T03:02:00Z"
                    with patch.object(records, "now", return_value=stamp):
                        log.record(extra)
                    before = {p: p.read_bytes() for p in log.root.iterdir()}
                    for current in (log, records.Log(log.root, read_only=True)):
                        result = analysis.compare(current, plan=study.receipt)
                        self.assertEqual(result["checkpoint"], original["checkpoint"])
                        self.assertEqual(result["independent_review"], original["independent_review"])
                        self.assertEqual(current.runs[extra["trial"]]["attempt"], 2)
                        signal, = result["signals"]
                        self.assertEqual(signal["changes"], {"PASS_TO_FAIL": 8})
                        eligible = stamp == valid or period == "unrelated"
                        if not eligible and period == "p15":
                            self.assertEqual(signal["status"], "INSUFFICIENT")
                            self.assertIsNone(signal["sign_p"])
                            self.assertIn("retry", str(result["chronology_gaps"]))
                        else:
                            self.assertEqual(signal["status"], "RECHECK_DECLINE")
                            self.assertEqual(signal["confirmation"], "CORROBORATED" if eligible else "INSUFFICIENT")
                        key, _ = sampling.sample(frame(study), current)
                        self.assertEqual(len(key["cases"]), int(eligible))
                    self.assertEqual(before, {p: p.read_bytes() for p in log.root.iterdir()})

    def test_controlled_retry_needs_both_opening_and_finishing_clocks(self):
        good = "2026-04-01T04:30:00Z"
        for start, end in ((None, good), (good, None), (good, good)):
            with self.subTest(start=start, end=end):
                log = self.ledger()
                study = collect(log)
                confirm(study)
                extra = dict(run_record("P01", "worker", 18), period="p15")
                with patch.object(records, "now", return_value=start):
                    log.record(extra, start=True)
                with patch.object(records, "now", return_value=end):
                    log.finish(extra["trial"], {"status": "complete", "elapsed_ms": 500})
                old = records.Log(log.root, read_only=True)
                signal, = analysis.compare(old, plan=study.receipt)["signals"]
                self.assertEqual(signal["status"], "RECHECK_DECLINE" if start and end else "INSUFFICIENT")

    def test_registration_cannot_predate_an_earlier_ledger_receipt(self):
        log = self.ledger()
        spec = spec_for(run_record("P01", "worker", 0), PERIODS)
        for i, stamp in enumerate(["2025-12-31T00:00:00.000001Z", "2025-12-30T23:59:59Z"], 17):
            with patch.object(records, "now", return_value=stamp):
                log.record(dict(run_record("P01", "worker", i), started="2025-12-28T00:00:00Z"))
        with self.assertRaisesRegex(ValueError, "ledger"):
            Study(log, spec)
        self.assertEqual(log.size, 2)
        # A clock caught up to the previous maximum, expressed with another offset.
        with patch.object(records, "now", return_value="2025-12-31T08:00:00.000001+08:00"):
            self.assertEqual(protocol.register(log, spec)["number"], 1)

    def test_old_registration_stays_descriptive_even_after_the_clock_recovers(self):
        log = self.ledger()
        with patch.object(records, "now", return_value="2025-12-31T00:01:00Z"):
            log.record(dict(run_record("P01", "worker", 17), started="2025-12-30T12:00:00Z"))
        rows = [run_record("P01", "worker", n) for n in range(16)]
        spec = spec_for(rows[0], PERIODS)
        log = historical(log, kind="registration", plan=spec, at="2025-12-31T00:00:00Z")
        receipt = log.previous
        for n, row in enumerate(rows):
            at = "2026-03-09T11:00:00Z" if n < 8 else spec["until"]
            with patch.object(records, "now", return_value=at):
                log.record(row)
            if n < 8:
                log.append(dict(kind="baseline", period=row["period"], at=at))
        result = analysis.compare(records.Log(log.root, read_only=True), plan=receipt)
        signal, = result["signals"]
        self.assertEqual((result["design"], signal["status"], signal["sign_p"]),
                         ("unknown", "INSUFFICIENT", None))
        self.assertEqual(signal["net_change_pp"], -100)

    def test_unselected_event_before_freeze_or_grade_withholds_the_test(self):
        for index in (0, 14):
            with self.subTest(index=index):
                log = self.ledger()
                rows = [run_record("P01", "worker", n) for n in range(16)]
                study = Study(log, spec_for(rows[0], PERIODS))
                for n, row in enumerate(rows):
                    study.record(row)
                    if index == n == 0:
                        study.record(run_record("P01", "reviewer", 20), at="2026-04-01T00:00:00Z")
                    if index == n == 14:
                        retry(study, "2026-04-01T00:00:00.000001Z", "p14")
                    if n < 8:
                        study.freeze(row["period"])
                for ledger in (log, records.Log(log.root, read_only=True)):
                    result = analysis.compare(ledger, plan=study.receipt)
                    signal, = result["signals"]
                    self.assertEqual(signal["changes"], {"PASS_TO_FAIL": 8})
                    self.assertEqual((result["design"], signal["status"], signal["sign_p"]),
                                     ("unknown", "INSUFFICIENT", None))
                    self.assertIn("ledger", str(result["chronology_gaps"]))
                    self.assertEqual(result["freeze_order"], "unknown" if index == 0 else "before_current")

    def test_backdated_checkpoint_and_submission_cannot_be_appended(self):
        for stage in ("checkpoint", "submission"):
            with self.subTest(stage=stage):
                log = self.ledger()
                study = collect(log)
                if stage == "submission":
                    with patch.object(records, "now", return_value=CHECKPOINT_AT):
                        checkpoint = study.compare(seal=True)
                    study.record(fresh(), at=REPEAT_END)
                retry(study, "2026-04-01T05:00:00Z", "p15" if stage == "checkpoint" else "repeat")
                original = {p: p.read_bytes() for p in log.root.iterdir()}
                with self.assertRaisesRegex(ValueError, "ledger"):
                    if stage == "checkpoint":
                        with patch.object(records, "now", return_value=CHECKPOINT_AT):
                            study.compare(seal=True)
                    else:
                        with patch.object(records, "now", return_value=SUBMIT_AT):
                            confirmation.confirm(log, review(checkpoint))
                self.assertEqual({p: p.read_bytes() for p in log.root.iterdir()}, original)
                self.assertEqual(study.compare()["signals"][0]["confirmation"], "PENDING")

    def test_historical_rollback_cannot_enter_an_earlier_handoff(self):
        for stage in ("checkpoint", "repeat", "submission", "valid"):
            with self.subTest(stage=stage):
                log = self.ledger()
                study = collect(log)
                if stage == "checkpoint":
                    retry(study, "2026-04-01T05:00:00Z")
                    proof, _ = confirmation._proof(log, study.compare())
                    log = historical(log, kind="checkpoint", at=CHECKPOINT_AT,
                                     plan_receipt=study.receipt, evidence=proof)
                    study.log = log
                else:
                    with patch.object(records, "now", return_value=CHECKPOINT_AT):
                        study.compare(seal=True)
                if stage == "repeat":
                    retry(study, "2026-04-01T03:01:00.000001Z")
                repeat = fresh()
                study.record(repeat, at=REPEAT_END)
                if stage == "submission":
                    retry(study, "2026-04-01T05:00:00Z", "repeat")
                inspection = dict(format="probe-confirmation-1", plan_receipt=study.receipt,
                                  checkpoint=log.checkpoints[study.receipt]["receipt"],
                                  reviewer="audit-team", independent=True,
                                  reviewed_at="2026-04-01T02:00:00Z", evidence="notes",
                                  corroborates={"change": True})
                log = historical(log, kind="confirmation", at=SUBMIT_AT, plan_receipt=study.receipt,
                                 repeat_receipt=log.trials[repeat["trial"]]["finish"]["receipt"],
                                 review=inspection)
                if stage == "valid":
                    study.log = log
                    retry(study, "2026-04-01T05:00:00Z", "repeat")
                before = {p: p.read_bytes() for p in log.root.iterdir()}
                reopened = records.Log(log.root, read_only=True)
                result = analysis.compare(reopened, plan=study.receipt)
                self.assertEqual(result["independent_review"]["review"], inspection)
                signal, = result["signals"]
                self.assertEqual(signal["status"], "RECHECK_DECLINE")
                self.assertEqual(signal["confirmation"],
                                 "CORROBORATED" if stage == "valid" else "INSUFFICIENT")
                data = frame(study, delivery("D", "2026-04-01T04:30:00Z"))
                key, _ = sampling.sample(data, reopened)
                self.assertEqual(len(key["cases"]), int(stage == "valid"))
                self.assertEqual({p: p.read_bytes() for p in log.root.iterdir()}, before)

    def test_future_or_unfinished_imported_retry_cannot_support_a_decline(self):
        for elapsed, receipt, eligible in (
                (0, "2026-04-01T08:00:00.000001+08:00", False),
                (2, "2026-04-01T00:00:00.001000Z", False),
                (2, "2026-04-01T00:00:00.002001Z", True),
                (None, "2026-04-01T00:00:00.000001Z", False),
                (None, "2026-04-01T00:00:00.000002Z", True)):
            with self.subTest(elapsed=elapsed, receipt=receipt):
                log = self.ledger()
                study = collect(log)
                extra = run_record("P01", "worker", 18)
                extra.update(period="p15", started="2026-04-01T00:00:00.000002Z", elapsed_ms=elapsed)
                if elapsed == 2:
                    extra["started"] = "2026-04-01T00:00:00.000001Z"
                study.record(extra, at=receipt)
                initial = {p: p.read_bytes() for p in log.root.iterdir()}
                for current in (log, records.Log(log.root, read_only=True)):
                    result = analysis.compare(current, plan=study.receipt)
                    signal, = result["signals"]
                    self.assertEqual(signal["changes"], {"PASS_TO_FAIL": 8})
                    self.assertEqual(signal["sign_p"], 0.0078125 if eligible else None)
                    self.assertEqual(signal["status"], "RECHECK_DECLINE" if eligible else "INSUFFICIENT")
                    if not eligible:
                        self.assertIn("retry", str(result["chronology_gaps"]))
                        with patch.object(records, "now", return_value=CHECKPOINT_AT), self.assertRaises(ValueError):
                            study.compare(seal=True)
                self.assertEqual(initial, {p: p.read_bytes() for p in log.root.iterdir()})

    def test_mistimed_retry_blocks_only_confirmation_and_preserves_old_receipts(self):
        log = self.ledger()
        study = collect(log)
        with patch.object(records, "now", return_value=CHECKPOINT_AT):
            checkpoint = study.compare(seal=True)
        repeat = fresh()
        study.record(repeat, at=REPEAT_END)
        retry(study, "2026-04-01T03:01:59.999999Z", "repeat")
        inspection = review(checkpoint)
        # An earlier build could accept this submission. The old event must
        # remain readable, but cannot flag the next delivery.
        old = historical(log, kind="confirmation", at=SUBMIT_AT, plan_receipt=study.receipt,
                         repeat_receipt=log.trials[repeat["trial"]]["finish"]["receipt"], review=inspection)
        initial = {p: p.read_bytes() for p in log.root.iterdir()}
        result = analysis.compare(old, plan=study.receipt)
        self.assertEqual(result["independent_review"]["review"], inspection)
        signal, = result["signals"]
        self.assertEqual(signal["status"], "RECHECK_DECLINE")
        self.assertEqual(signal["confirmation"], "INSUFFICIENT")
        self.assertIn("retry", str(result["gaps"]))
        key, _ = sampling.sample(frame(study), old)
        self.assertEqual(key["cases"], [])
        self.assertEqual(initial, {p: p.read_bytes() for p in log.root.iterdir()})

    def test_legacy_checkpoint_with_impossible_current_retry_remains_readable(self):
        log = self.ledger()
        study = collect(log)
        extra = run_record("P01", "worker", 18)
        extra.update(period="p15", started="2026-04-01T02:00:00Z")
        study.record(extra, at="2026-04-01T00:10:00Z")
        # The old seal covers the selected first grades only.
        proof = records.digest([study.plan["comparison"], study.receipt, log.baselines,
                                [log.trials[r["trial"]]["grades"][study.plan["grader"]]
                                 for pair in study.compare()["pairs"] for r in (pair["before"], pair["after"])],
                                {"change": "RECHECK_DECLINE"}])
        saved = historical(log, kind="checkpoint", at=CHECKPOINT_AT, plan_receipt=study.receipt, evidence=proof)
        result = analysis.compare(saved, plan=study.receipt)
        self.assertEqual(result["checkpoint"]["evidence"], proof)
        self.assertEqual(result["signals"][0]["status"], "INSUFFICIENT")
        self.assertIn("retained checkpoint no longer supports confirmation", result["gaps"])

    def test_unresolved_inspection_alias_is_retained_but_cannot_confirm_a_lead(self):
        log = self.ledger()
        study = collect(log)
        with patch.object(records, "now", return_value=CHECKPOINT_AT):
            checkpoint = study.compare(seal=True)
        repeat = fresh()
        study.record(repeat, at=REPEAT_END)
        for alias in ("HEAD", "latest", "000", "NA.TBD"):
            with self.subTest(alias=alias), patch.object(records, "now", return_value=SUBMIT_AT):
                with self.assertRaisesRegex(ValueError, "evidence"):
                    confirmation.confirm(log, review(checkpoint, evidence=alias))
        inspection = review(checkpoint, evidence="HEAD")
        reopened = historical(log, kind="confirmation", at=SUBMIT_AT, plan_receipt=study.receipt,
                              repeat_receipt=log.trials[repeat["trial"]]["finish"]["receipt"], review=inspection)
        result = analysis.compare(reopened, plan=study.receipt)
        self.assertEqual(result["independent_review"]["review"], inspection)
        self.assertIn("evidence", str(result["gaps"]))
        self.assertEqual(result["signals"][0]["confirmation"], "INSUFFICIENT")
        self.assertEqual(sampling.sample(frame(study), reopened)[0]["cases"], [])

    def test_legacy_plan_needs_a_reported_reviewer_and_conditions(self):
        for key in ("reviewer", "environment"):
            with self.subTest(key=key):
                rows = [run_record("P01", "worker", i) for i in range(16)]
                spec = spec_for(rows[0], PERIODS)
                if key == "reviewer":
                    spec["confirmation"][key] = "TBD.NA"
                else:
                    spec["conditions"][key] = "TBD.NA"
                    for row in rows:
                        row[key] = "TBD.NA"
                log = historical(self.ledger(), kind="registration", plan=spec, at="2025-12-31T00:00:00Z")
                receipt = log.previous
                for n, row in enumerate(rows):
                    at = "2026-03-09T11:00:00Z" if n < 8 else spec["until"]
                    with patch.object(records, "now", return_value=at):
                        log.record(row)
                    if n < 8:
                        log.append(dict(kind="baseline", period=row["period"], at=at))
                result = analysis.compare(records.Log(log.root, read_only=True), plan=receipt)
                self.assertEqual(result["registration"]["plan"], spec)
                self.assertEqual(result["signals"][0]["status"], "INSUFFICIENT")
                self.assertIn(key, str(result["gaps"] if key == "reviewer" else result["pairs"][0]["differences"]))

    def test_archived_omissions_preserve_scores_and_seals_but_cannot_supply_a_sample(self):
        for location in ("current", "repeat", "inspection", "control"):
            with self.subTest(location=location):
                log = self.ledger()
                rows = [run_record("P01", "worker", i) for i in range(16)]
                repeat = fresh()
                if location in ("current", "repeat"):
                    trial = repeat if location == "repeat" else rows[8]
                    trial["turns"][0]["session"] = "N/A, TBD"
                study = collect(log, items=rows)
                proof = records.digest([study.plan["comparison"], study.receipt, log.baselines,
                                        [log.trials[r["trial"]]["grades"][study.plan["grader"]]
                                         for p in study.compare()["pairs"] for r in (p["before"], p["after"])],
                                        {"change": "RECHECK_DECLINE"}])
                study.log = historical(log, kind="checkpoint", at=CHECKPOINT_AT,
                                       plan_receipt=study.receipt, evidence=proof)
                inspection = dict(format="probe-confirmation-1", plan_receipt=study.receipt,
                                  checkpoint=study.log.previous, reviewer="audit-team", independent=True,
                                  reviewed_at="2026-04-01T02:00:00Z", corroborates={"change": True},
                                  evidence="NA.TBD" if location == "inspection" else "notes-1")
                study.record(repeat, at=REPEAT_END)
                old = historical(study.log, kind="confirmation", at=SUBMIT_AT, plan_receipt=study.receipt,
                                 repeat_receipt=study.log.trials[repeat["trial"]]["finish"]["receipt"],
                                 review=inspection)
                before = {p: p.read_bytes() for p in old.root.iterdir()}
                current = records.Log(old.root, read_only=True)
                result = analysis.compare(current, plan=study.receipt)
                self.assertEqual(result["checkpoint"]["evidence"], proof)
                self.assertEqual(result["independent_review"]["review"], inspection)
                self.assertEqual(result["pairs"][0]["after"]["outcome"], "FAIL")
                self.assertEqual(analysis.report(current, "repeat", None)["first"], {"FAIL": 1})
                signal, = result["signals"]
                if location == "current":
                    self.assertEqual(signal["status"], "INSUFFICIENT")
                    self.assertIsNone(signal["sign_p"])
                else:
                    self.assertEqual(signal["status"], "RECHECK_DECLINE")
                    self.assertEqual(signal["confirmation"],
                                     "CORROBORATED" if location == "control" else "INSUFFICIENT")
                key, _ = sampling.sample(frame(study), current)
                self.assertEqual(len(key["cases"]), int(location == "control"))
                self.assertEqual(before, {p: p.read_bytes() for p in old.root.iterdir()})

    def test_frozen_repeat_period_without_the_registered_role_cannot_be_pending(self):
        for sealed in (False, True):
            with self.subTest(sealed=sealed):
                log = self.ledger()
                study = collect(log)
                if sealed:
                    with patch.object(records, "now", return_value=CHECKPOINT_AT):
                        study.compare(seal=True)
                other = run_record("P01", "reviewer", 18)
                other.update(period="repeat", started="2026-04-01T01:20:00Z")
                study.record(other, at="2026-04-01T01:25:00Z")
                self.assertEqual(study.compare()["signals"][0]["confirmation"], "PENDING")
                study.freeze("repeat", at="2026-04-01T01:30:00Z")
                initial = {p: p.read_bytes() for p in log.root.iterdir()}
                result = study.compare()
                self.assertEqual(result["signals"][0]["confirmation"], "INSUFFICIENT")
                self.assertIn("frozen", str(result["gaps"]))
                self.assertNotIn("review_template", result)
                if not sealed:
                    with patch.object(records, "now", return_value=SUBMIT_AT), self.assertRaisesRegex(
                            ValueError, "frozen"):
                        study.compare(seal=True)
                self.assertEqual(initial, {p: p.read_bytes() for p in log.root.iterdir()})
                if not sealed:
                    # An earlier build allowed the seal. Keep its receipt readable.
                    proof, _ = confirmation._proof(log, result)
                    reopened = historical(log, kind="checkpoint", at=SUBMIT_AT,
                                          plan_receipt=study.receipt, evidence=proof)
                    saved = analysis.compare(reopened, plan=study.receipt)
                    self.assertEqual(saved["checkpoint"]["evidence"], proof)
                    self.assertEqual(saved["signals"][0]["confirmation"], "INSUFFICIENT")

    def test_freezing_after_a_matched_first_repeat_does_not_hide_valid_evidence(self):
        log = self.ledger()
        study = collect(log)
        with patch.object(records, "now", return_value=CHECKPOINT_AT):
            checkpoint = study.compare(seal=True)
        study.record(fresh(), at=REPEAT_END)
        study.freeze("repeat", at="2026-04-01T03:02:00Z")
        with patch.object(records, "now", return_value=SUBMIT_AT):
            result = confirmation.confirm(log, review(checkpoint))
        self.assertEqual(result["signals"][0]["confirmation"], "CORROBORATED")
