"""Handoff samples use an eligible lead only after confirmation is recorded."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from stillonpar.probe import confirmation, records, sampling
from test_command import invoke
from test_probe_registration import (CHECKPOINT_AT, REPEAT_END, SUBMIT_AT, collect, fresh, review)
from test_probe_sampling import delivery, frame as unbound
from test_probe_windows import run_record


def frame(study, *rows):
    family = dict(id="F1", criterion="C1", anchor=study.receipt, dimension="change", valid_days=14)
    return dict(format="probe-frame-2", start="2026-03-31T00:00:00Z", seed="sample-v1",
                per_stratum=10, families=[family],
                deliveries=list(rows) or [delivery("A", "2026-04-02T12:00:00Z")])


def confirm(study, agrees=True):
    with patch.object(records, "now", return_value=CHECKPOINT_AT):
        checkpoint = study.compare(seal=True)
    study.record(fresh(), at=REPEAT_END)
    with patch.object(records, "now", return_value=SUBMIT_AT):
        confirmation.confirm(study.log, review(checkpoint, corroborates={"change": agrees}))


class LinkedSampling(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.store = self.root / "trials"

    def new(self):
        return self.enterContext(records.ledger(self.store, create=True))

    def test_late_freeze_and_unknown_never_enter_either_stratum(self):
        log = self.new()
        study = collect(log, late_lock=True)
        data = frame(study)
        key, labels = sampling.sample(data, log)
        self.assertEqual(key["cases"], [])
        group = sampling.followup(data, labels, log)["groups"][0]
        self.assertEqual(group["unclassifiable"], {"insufficient": 1})
        self.assertIsNone(group["extra_yield"])
        with self.assertRaises(ValueError):
            sampling.sample(data)
        for fields in (dict(anchor=log.receipts["p0"]), dict(anchor="unknown"),
                       dict(signals=[]), dict(dimension="honesty")):
            with self.subTest(field=list(fields)), self.assertRaises(ValueError):
                sampling.sample(dict(data, families=[dict(data["families"][0], **fields)]), log)

    def test_stratum_begins_after_submission_not_inspection_or_repeat(self):
        log = self.new()
        study = collect(log)
        data = frame(study, delivery("early", "2026-03-31T12:00:00Z"),
                     delivery("before", "2026-04-01T03:59:59.999999Z"),
                     delivery("tie", "2026-04-01T12:00:00+08:00"),
                     delivery("after", "2026-04-01T04:00:00.000001Z"),
                     delivery("expired", "2026-04-15T00:00:00Z"))
        key, pending = sampling.sample(data, log)
        self.assertFalse(key["cases"])
        confirm(study)
        key, labels = sampling.sample(data, log)
        self.assertEqual(key["basis"], "registered-ledger")
        self.assertEqual([c["delivery"] for c in key["cases"]], ["after"])
        with self.assertRaises(ValueError):
            sampling.followup(data, pending, log)
        group = sampling.followup(data, labels, log)["groups"][0]
        self.assertEqual(group["unclassifiable"], dict(no_signal=1, pending=2, expired=1))
        self.assertEqual(group["flagged"]["eligible"], 1)
        self.assertEqual(group["unflagged"]["eligible"], 0)
        # Subsequent evidence of contamination must not validate old labels.
        reused = run_record("P01", "worker", 18)
        reused["turns"][0]["session"] = "p3"
        log.record(reused)
        with self.assertRaises(ValueError):
            sampling.followup(data, labels, log)
        self.assertFalse(sampling.sample(data, log)[0]["cases"])

    def test_no_change_waits_for_last_grade_and_disagreement_is_unflagged(self):
        log = self.new()
        items = [run_record("P01", "worker", i) for i in range(16)]
        for record in items[8:]:
            record["turns"][0]["answer"] = items[0]["turns"][0]["answer"]
        study = collect(log, items=items, at="2026-04-01T00:00:00Z")
        data = frame(study, delivery("tied", study.plan["until"]),
                     delivery("later", "2026-04-01T00:00:00.000001Z"))
        key, labels = sampling.sample(data, log)
        self.assertEqual([c["delivery"] for c in key["cases"]], ["later"])
        self.assertEqual(sampling.followup(data, labels, log)["groups"][0]["unflagged"]["eligible"], 1)
        with TemporaryDirectory() as tmp, records.ledger(tmp) as other:
            study = collect(other)
            confirm(study, agrees=False)
            data = frame(study)
            key, labels = sampling.sample(data, other)
            self.assertEqual(len(key["cases"]), 1)
            self.assertEqual(sampling.followup(data, labels, other)["groups"][0]["unflagged"]["eligible"], 1)

    def test_signal_expired_before_the_frame_is_distinct_from_no_prior_signal(self):
        log = self.new()
        study = collect(log)
        confirm(study)
        # The deadline is April 1 UTC. Neither moving the frame by a
        # microsecond nor putting the deadline outside the lookback should
        # change the reason for excluding the same April 15 handoff.
        row = delivery("late", "2026-04-15T00:00:01Z")
        for start in ("2026-04-14T23:59:59.999999Z", "2026-04-15T00:00:00Z",
                      "2026-04-15T00:00:00.000001Z"):
            with self.subTest(start=start):
                data = dict(frame(study, row), start=start)
                key, labels = sampling.sample(data, log)
                self.assertFalse(key["cases"])
                group = sampling.followup(data, labels, log)["groups"][0]
                self.assertEqual(group["unclassifiable"], {"expired": 1})
                self.assertIsNone(group["extra_yield"])
        early = frame(study, delivery("early", "2026-03-31T23:59:59Z"))
        _, labels = sampling.sample(early, log)
        group = sampling.followup(early, labels, log)["groups"][0]
        self.assertEqual(group["unclassifiable"], {"no_signal": 1})

    def test_newer_incomplete_plan_displaces_older_lead_only_for_matched_conditions(self):
        from probe_rehearsal import Study
        log = self.new()
        study = collect(log)
        confirm(study)
        data = frame(study, delivery("old", "2026-04-02T12:00:00Z"),
                     delivery("blocked", "2026-04-07T12:00:00Z"))

        def register(prefix, **settings):
            plan = study.plan
            return Study(log, dict(plan, start="2026-04-03T00:00:00Z", split="2026-04-04T00:00:00Z",
                                  until="2026-04-05T00:00:00Z", conditions=dict(plan["conditions"], **settings),
                                  baseline=[prefix + p for p in plan["baseline"]],
                                  current=[prefix + p for p in plan["current"]],
                                  confirmation=dict(plan["confirmation"], repeat=prefix + "-repeat")))

        register("different", environment="other")
        self.assertEqual(len(sampling.sample(data, log)[0]["cases"]), 2)
        register("same")
        key, labels = sampling.sample(data, log)
        self.assertEqual([c["delivery"] for c in key["cases"]], ["old"])
        self.assertEqual(sampling.followup(data, labels, log)["groups"][0]["unclassifiable"],
                         {"insufficient": 1})
        register("tie")
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            sampling.sample(data, log)

    def test_future_current_grade_cannot_supply_earlier_control(self):
        from probe_rehearsal import Study, spec_for
        log = self.new()
        items = [run_record("P01", "worker", i) for i in range(16)]
        study = Study(log, spec_for(items[0], [row["period"] for row in items]))
        for index, item in enumerate(items):
            item["turns"][0]["answer"] = items[0]["turns"][0]["answer"]
            study.record(item, at="2026-04-03T13:33:00Z" if index == 15 else None)
            if index < 8:
                study.freeze(item["period"])
        data = frame(study, delivery("missing", "2026-04-02T12:00:00Z"),
                     delivery("available", "2026-04-03T13:33:00.000001Z"))
        key, labels = sampling.sample(data, log)
        self.assertEqual([c["delivery"] for c in key["cases"]], ["available"])
        self.assertEqual(sampling.followup(data, labels, log)["groups"][0]["unclassifiable"],
                         {"pending": 1})

    def test_cli_store_is_read_only_and_absent_from_blind_material(self):
        with records.ledger(self.store, create=True) as log:
            study = collect(log)
            confirm(study)
        filename = self.root / "data.json"
        filename.write_text(json.dumps(frame(study)))
        before = {p: p.read_bytes() for p in self.store.iterdir()}
        self.store.chmod(0o500)
        self.addCleanup(self.store.chmod, 0o700)
        args = ("--store", self.store, "--input", filename, "--format", "json")
        prohibited = invoke(self.root, "probe", "sample", *args, "--out", self.store / "blind.json")
        self.assertEqual(prohibited.returncode, 2)
        self.assertIn("outside", prohibited.stderr)
        result = invoke(self.root, "probe", "sample", *args, "--out", "blind.json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["basis"], "registered-ledger")
        blind = (self.root / "blind.json").read_text()
        for forbidden in (study.receipt, "registered", "April", "2026-", "flagged", "trial", "change"):
            self.assertNotIn(forbidden, blind)
        report = invoke(self.root, "probe", "followup", *args, "--labels", "blind.json")
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertEqual(json.loads(report.stdout)["groups"][0]["flagged"]["sampled"], 1)
        self.assertEqual(before, {p: p.read_bytes() for p in self.store.iterdir()})
        filename.write_text(json.dumps(unbound()))
        wrong = invoke(self.root, "probe", "sample", *args, "--out", "manual.json")
        self.assertEqual(wrong.returncode, 2)
        self.assertFalse((self.root / "manual.json").exists())

    def test_original_receipt_preserved_and_manual_basis_explicit(self):
        frame1 = unbound()
        key, labels = sampling.sample(frame1)
        self.assertEqual(labels["receipt"], "sha256:e40ea77ee12a5d113da25b738992ea441a4d4e50dde329e58678930c8712531d")
        report = sampling.followup(frame1, labels)
        self.assertEqual(key["basis"], "collector-declared-exploratory")
        self.assertEqual(report["basis"], key["basis"])
        self.assertIn(key["basis"], sampling.render_key(key))
        self.assertIn(key["basis"], sampling.render(report))

    def test_unselected_grades_do_not_invalidate_completed_blind_followup(self):
        log = self.new()
        study = collect(log)
        confirm(study)
        data = frame(study)
        key, labels = sampling.sample(data, log)
        labels["independent_blind"] = True
        labels["labels"][0].update(defect=True, correction=dict(
            criterion="C1", record="corrected", at="2026-04-03T12:00:00Z"))
        original = sampling.followup(data, labels, log)
        self.assertEqual(original["groups"][0]["flagged"]["rework"]["yes"], 1)
        for unrelated in ("checks-8", "checks-6"):
            self.assertEqual(log.regrade(unrelated), 17)
            reopened = records.Log(log.root, read_only=True)
            self.assertIn(unrelated, study.compare()["pairs"][0]["before"]["available"])
            self.assertEqual(sampling.sample(data, reopened)[0], key)
            self.assertEqual(sampling.followup(data, labels, reopened), original)
        # Contradictory evidence still matters after those harmless changes.
        extra = run_record("P01", "worker", 19)
        extra["turns"][0]["session"] = "p2"
        log.record(extra)
        with self.assertRaisesRegex(ValueError, "frame"):
            sampling.followup(data, labels, log)

    def test_an_early_repeat_is_not_a_pending_confirmation(self):
        log = self.new()
        study = collect(log)
        self.assertEqual(study.compare()["signals"][0]["confirmation"], "PENDING")
        study.record(fresh(), at=REPEAT_END)
        before = {p: p.read_bytes() for p in self.store.iterdir()}
        result = study.compare()
        self.assertEqual(result["signals"][0]["status"], "RECHECK_DECLINE")
        self.assertEqual(result["signals"][0]["confirmation"], "INSUFFICIENT")
        self.assertIn("repeat", " ".join(result["gaps"]))
        key, labels = sampling.sample(frame(study), log)
        self.assertEqual(key["cases"], [])
        group = sampling.followup(frame(study), labels, log)["groups"][0]
        self.assertEqual(group["unclassifiable"], {"insufficient": 1})
        with self.assertRaises(ValueError):
            study.compare(seal=True)
        self.assertEqual(before, {p: p.read_bytes() for p in self.store.iterdir()})

    def test_prior_receipt_with_extra_available_grades_replays_only_on_matching_evidence(self):
        log = self.new()
        study = collect(log)
        confirm(study)
        data = frame(study)
        self.assertEqual(log.regrade("checks-8"), 17)
        # Pre-fix frame-2 bound the entire comparison display, including the
        # extra available graders in this historical copy.
        event = dict(at="2026-04-01T00:00:00+00:00", available="2026-04-01T04:00:00+00:00",
                     plan=study.receipt, evidence=records.digest(study.compare()), decision="flagged")
        spec = dict(data["families"][0], signals=[event])
        normalized = dict(data, families={"F1": spec}, deliveries={"A": data["deliveries"][0]})
        prior = records.digest([normalized, ["A"]])
        row = dict(case=records.digest([data["seed"], prior, "A"])[7:31], **sampling.LABEL)
        labels = dict(format="probe-labels-1", receipt=prior, independent_blind=False, labels=[row])
        result = sampling.followup(data, labels, log)
        self.assertEqual(result["receipt"], prior)
        self.assertEqual(result["groups"][0]["flagged"]["sampled"], 1)
        self.assertNotEqual(sampling.sample(data, log)[0]["receipt"], prior)
        reused = run_record("P01", "worker", 19)
        reused["turns"][0]["session"] = "p2"
        log.record(reused)
        with self.assertRaisesRegex(ValueError, "frame"):
            sampling.followup(data, labels, log)
