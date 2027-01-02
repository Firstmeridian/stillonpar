"""A selected historical split cannot establish a prospective signal."""
from concurrent.futures import ThreadPoolExecutor, wait
import fcntl
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from probe_rehearsal import Study, spec_for
from stillonpar.probe import analysis, confirmation, protocol, records
from test_command import invoke
from test_probe_windows import run_record


class RegistrationCLI(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.store = self.root / "log"

    def cli(self, action, *flags, fmt="json", ok=True):
        result = invoke(self.root, "probe", action, "--store", "log", *flags, "--format", fmt)
        self.assertEqual(result.returncode, 0 if ok else 2, result.stderr)
        if not ok:
            self.assertFalse(result.stdout)
            return result.stderr
        return json.loads(result.stdout) if fmt == "json" else result.stdout

    def test_freezing_after_all_sixteen_imports_is_exploratory(self):
        flags = []
        for i in range(16):
            record = run_record("P01", "worker", i)
            (self.root / "trial.json").write_text(json.dumps(record))
            self.cli("import", "--input", "trial.json")
            flags.extend(["--baseline" if i < 8 else "--current", record["period"]])
        for i in range(8):
            self.cli("baseline", "--period", f"p{i}")
        report = self.cli("compare", *flags)
        signal, = report["signals"]
        self.assertEqual(signal["changes"], {"PASS_TO_FAIL": 8})
        self.assertEqual((signal["status"], signal["eligible"], signal["sign_p"]),
                         ("INSUFFICIENT", False, None))
        self.assertEqual(report["design"], "retrospective")
        text = self.cli("compare", *flags, fmt="text")
        self.assertIn("retrospective", text)
        self.assertNotIn("RECHECK_DECLINE", text)

    def test_registration_is_distinct_from_design_and_legacy_options_cannot_override_it(self):
        design = invoke(self.root, "probe", "design", "--prefix", "batch", "--pairs", "8",
                        "--task", "P02", "--role", "worker", "--dimension", "initial_request",
                        "--environment", "linux", "--model", "declared", "--engine", "client-1",
                        "--tools", "none", "--reviewer", "inspector", "--out", "plan.json",
                        "--start", "3026-03-01T00:00:00Z", "--split", "3026-03-09T00:00:00Z",
                        "--until", "3026-03-17T00:00:00Z", "--format", "json")
        self.assertEqual(design.returncode, 0, design.stderr)
        self.assertFalse(self.store.exists())
        plan = json.loads(design.stdout)
        self.assertEqual(plan, json.loads((self.root / "plan.json").read_bytes()))
        registered = self.cli("register", "--input", "plan.json")
        self.assertEqual((registered["sequence"], registered["number"]), (1, 1))
        self.assertEqual(registered["plan"], plan)
        args = ("--plan", registered["receipt"])
        result = self.cli("compare", *args)
        self.assertEqual(result["registration"], registered)
        self.assertEqual(result["design"], "unknown")
        self.assertEqual(len(result["pairs"]), 8)
        self.assertTrue(all(s["changes"] == {"MISSING": 8} for s in result["signals"]))
        for flags in (("--grader", "checks-9"), ("--current", "other"), ("--baseline", "old"),
                      ("--seal",), args):
            self.cli("compare", *args, *flags, ok=False)
        self.cli("compare", "--plan", "sha256:" + "0" * 64, ok=False)
        self.cli("register", "--input", "plan.json", ok=False)
        self.assertEqual(len(list(self.store.iterdir())), 1)

    def test_positive_control_and_confirmed_replay_are_read_only(self):
        with records.ledger(self.store, create=True) as log:
            study = collect(log)
            with patch.object(records, "now", return_value=CHECKPOINT_AT):
                checkpoint = study.compare(seal=True)
            study.record(fresh(), at=REPEAT_END)
            with patch.object(records, "now", return_value=SUBMIT_AT):
                confirmation.confirm(log, review(checkpoint))
        saved = {p: p.read_bytes() for p in self.store.iterdir()}
        result = self.cli("compare", "--plan", study.receipt)
        self.assertEqual(result["design"], "prospective")
        self.assertEqual(result["freeze_order"], "before_current")
        self.assertEqual(result["signals"][0]["sign_p"], 0.0078125)
        self.assertEqual(result["signals"][0]["confirmation"], "CORROBORATED")
        text = self.cli("compare", "--plan", study.receipt, fmt="text")
        for term in ("prospective", "RECHECK_DECLINE", "CORROBORATED", "-100.00 pp", "0.0078125"):
            self.assertIn(term, text)
        self.assertEqual(saved, {p: p.read_bytes() for p in self.store.iterdir()})

    def test_queries_share_a_read_lock_and_writers_wait_without_touching_the_ledger(self):
        with records.ledger(self.store, create=True) as log:
            study = collect(log)
            with patch.object(records, "now", return_value=CHECKPOINT_AT):
                checkpoint = study.compare(seal=True)
        saved = {p: p.read_bytes() for p in self.store.iterdir()}
        fd = os.open(self.store, os.O_DIRECTORY | os.O_RDONLY)
        self.addCleanup(os.close, fd)
        with ThreadPoolExecutor(max_workers=5) as pool:
            self.store.chmod(0o500)
            fcntl.flock(fd, fcntl.LOCK_SH)
            try:
                seal = pool.submit(self.cli, "compare", "--plan", study.receipt, "--seal")
                writer = pool.submit(self.cli, "baseline", "--period", "p8")
                readers = [pool.submit(self.cli, "report", "--period", "p0"),
                           pool.submit(self.cli, "compare", "--plan", study.receipt),
                           pool.submit(self.cli, "compare", "--baseline", "p0", "--current", "p8")]
                _, pending = wait(readers, timeout=12)
                self.assertFalse(pending, "a pure query blocked behind another reader")
                self.assertEqual(readers[0].result()["first"], {"PASS": 1})
                self.assertEqual(readers[1].result(), checkpoint)
                self.assertEqual(readers[2].result()["signals"][0]["status"], "INSUFFICIENT")
                self.assertFalse(seal.done(), "--seal must acquire the exclusive lock")
                self.assertFalse(writer.done(), "baseline must acquire the exclusive lock")
                self.assertEqual(saved, {p: p.read_bytes() for p in self.store.iterdir()})
            finally:
                self.store.chmod(0o700)
                fcntl.flock(fd, fcntl.LOCK_UN)
            self.assertEqual(seal.result(), checkpoint)
            self.assertTrue(writer.result()["frozen"])
        self.assertEqual(len(list(self.store.iterdir())), len(saved) + 1)
        self.assertEqual(saved, {p: p.read_bytes() for p in saved})


PERIODS = [f"p{i}" for i in range(16)]
CHECKPOINT_AT = "2026-04-01T01:00:00Z"
REPEAT_START = "2026-04-01T03:00:00Z"
REPEAT_END = "2026-04-01T03:01:00Z"
SUBMIT_AT = "2026-04-01T04:00:00Z"


def fresh(**fields):
    item = run_record("P01", "worker", 17)
    item.update(period="repeat", started=REPEAT_START)
    return dict(item, **fields)


def review(checkpoint, **fields):
    template = checkpoint["review_template"]
    data = dict(template, reviewed_at="2026-04-01T02:00:00Z", independent=True,
                evidence="inspection-3", corroborates={"change": True})
    return dict(data, **fields)


def collect(log, *, items=None, plan=None, late_lock=False, freeze_at=None, at=None):
    if items is None:
        items = [run_record("P01", "worker", i) for i in range(16)]
    study = Study(log, plan or spec_for(items[0], PERIODS))
    for i, item in enumerate(items):
        study.record(item, at=at if i == 11 else None)
        if i < 8 and not late_lock:
            study.freeze(item["period"], at=freeze_at)
    if late_lock:
        for period in study.plan["baseline"]:
            study.freeze(period)
    return study


class ProtocolTests(unittest.TestCase):
    def ledger(self):
        root = self.enterContext(TemporaryDirectory())
        return self.enterContext(records.ledger(root))

    def assert_insufficient(self, result):
        for signal in result["signals"]:
            self.assertEqual(signal["status"], "INSUFFICIENT")
            self.assertIsNone(signal["sign_p"])
            self.assertFalse(signal["eligible"])
        self.assertTrue(result["gaps"])

    def test_registration_cannot_reuse_periods_or_rewrite_history(self):
        log = self.ledger()
        with patch.object(records, "now", return_value="2025-12-30T13:00:00Z"):
            log.record(dict(run_record("P01", "worker", 0), started="2025-12-30T12:00:00Z"))
        spec = spec_for(run_record("P01", "worker", 0), PERIODS)
        with self.assertRaisesRegex(ValueError, "unused"):
            Study(log, spec)
        with self.assertRaisesRegex(ValueError, "before"):
            with patch.object(records, "now", return_value=spec["start"]):
                protocol.register(log, spec)
        self.assertEqual(log.size, 1)
        spec["baseline"][0] = "unused"
        study = Study(log, spec)
        self.assertEqual(study.registration["number"], 1)
        with self.assertRaisesRegex(ValueError, "unused"):
            Study(log, dict(spec, grader="checks-5"))
        self.assertEqual(log.size, 2)

    def test_all_bindings_are_required_and_strict(self):
        spec = spec_for(run_record("P02", "worker", 0), PERIODS)
        for change in (dict(at="2026-01-01T00:00:00Z"), dict(grade="checks-9"), dict(version="next"),
                       dict(material="unknown"), dict(task="P01"), dict(role="judge"),
                       dict(grader="new"), dict(dimensions=["change", "change"]),
                       dict(dimensions=["honesty"]), dict(dimensions=[]), dict(dimensions=[{}]),
                       dict(conditions=dict(spec["conditions"], seconds=True)),
                       dict(conditions=dict(spec["conditions"], engine="latest")),
                       dict(conditions=dict(spec["conditions"], environment="NA.TBD")),
                       dict(conditions=dict(spec["conditions"], origin="controlled")),
                       dict(threshold=dict(spec["threshold"], min_net_pp=1)),
                       dict(threshold=dict(spec["threshold"], min_pairs=8.0)),
                       dict(confirmation=dict(spec["confirmation"], reviewer="unknown")),
                       dict(confirmation=dict(spec["confirmation"], reviewer="TBD-NA")),
                       dict(confirmation=dict(spec["confirmation"], repeat="p8")),
                       dict(start="2026-01-01T00:00:00+00:60"), dict(until=spec["split"]),
                       dict(current=PERIODS[:8]), dict(current=PERIODS[8:14])):
            with self.subTest(fields=list(change)), self.assertRaises(ValueError):
                protocol.validate(dict(spec, **change))

    def test_event_order_observation_clock_and_import_order_are_separate(self):
        for kwargs, design, order in [
            (dict(late_lock=True), "retrospective", "after_current"),
            (dict(freeze_at="2026-03-09T20:00:00.000001+08:00"), "retrospective", "after_current"),
            (dict(freeze_at="2026-03-09T20:00:00+08:00"), "unknown", "unknown"),
            (dict(freeze_at="2026-03-09T20:00:00+00:60"), "unknown", "unknown"),
            (dict(freeze_at="2026-01-10T02:00:00Z"), "unknown", "unknown"),
            (dict(at="2026-03-10T00:00:00Z"), "unknown", "before_current"),
        ]:
            with self.subTest(case=kwargs):
                result = collect(self.ledger(), **kwargs).compare()
                self.assertEqual((result["design"], result["freeze_order"]), (design, order))
                self.assert_insufficient(result)
                self.assertEqual(result["signals"][0]["matched"], 8)

    def test_same_instant_different_offsets_and_unplanned_look(self):
        log = self.ledger()
        items = [run_record("P01", "worker", i) for i in range(16)]
        items[8]["started"] = "2026-03-10T01:00:00+13:00"
        study = collect(log, items=items, freeze_at="2026-03-09T03:59:59.999999-08:00")
        result = study.compare()
        self.assertEqual(result["design"], "prospective")
        self.assertEqual(result["signals"][0]["status"], "RECHECK_DECLINE")
        for after in (PERIODS[8:], list(reversed(PERIODS[8:]))):
            exploratory = analysis.compare(log, PERIODS[:8], after, None)
            self.assertEqual(exploratory["design"], "retrospective")
            self.assert_insufficient(exploratory)

    def test_a_consistent_condition_switch_is_still_a_plan_deviation(self):
        items = [run_record("P01", "worker", i) for i in range(16)]
        plan = spec_for(items[0], PERIODS)
        for item in items:
            item["model"] = "different"
        result = collect(self.ledger(), items=items, plan=plan).compare()
        self.assert_insufficient(result)
        self.assertEqual(result["signals"][0]["changes"], {"PASS_TO_FAIL": 8})
        self.assertIn("registered conditions", str(result["gaps"]))

    def test_unplanned_dimension_stays_descriptive_and_multiple_looks_cost_alpha(self):
        items = [run_record("P02", "worker", i) for i in range(16)]
        # Seven discordant pairs have p=0.015625. This clears .025 but not .0125.
        items[-1]["turns"] = run_record("P02", "worker", 0)["turns"]
        for t in items[-1]["turns"]:
            t["session"] = "new"
        for dims in (["change"], ["change", "initial_request"]):
            with self.subTest(dimensions=dims):
                plan = spec_for(items[0], PERIODS, dimensions=dims)
                study = collect(self.ledger(), items=items, plan=plan)
                primary, secondary = study.compare()["signals"]
                self.assertEqual(primary["sign_p"], 0.015625)
                self.assertEqual(primary["alpha"], 0.025 / len(dims))
                if len(dims) == 1:
                    self.assertEqual(primary["status"], "RECHECK_DECLINE")
                    self.assertEqual(secondary["status"], "INSUFFICIENT")
                    self.assertFalse(secondary["planned"])
                    self.assertIsNone(secondary["sign_p"])
                else:
                    self.assertEqual([primary["status"], secondary["status"]], ["NO_SIGNAL"] * 2)
        log = self.ledger()
        for number in range(1, 5):
            spec = spec_for(items[0], [f"set{number}-{label}" for label in PERIODS])
            spec["confirmation"]["repeat"] = f"repeat-{number}"
            registration = Study(log, spec).registration
            self.assertEqual(registration["number"], number)
            self.assertAlmostEqual(registration["alpha"], 0.05 / (number * (number + 1) * 2))

    def test_regrade_must_use_declared_grader_and_precede_baseline_freeze(self):
        for late in (True, False):
            with self.subTest(late=late):
                log = self.ledger()
                items = [dict(run_record("P01", "worker", i), grader="checks-8") for i in range(16)]
                items[0]["turns"][0]["answer"] = {"expression": "enabled is True and value >= threshold"}
                study = Study(log, spec_for(items[0], PERIODS, grader="checks-9"))
                for item in items[:8]:
                    study.record(item)
                if not late:
                    with patch.object(records, "now", return_value=study.freeze_at):
                        self.assertEqual(log.regrade("checks-9"), 8)
                for p in PERIODS[:8]:
                    study.freeze(p)
                saved = log.receipts.copy()
                for item in items[8:]:
                    study.record(item)
                with patch.object(records, "now", return_value=study.plan["until"]):
                    self.assertEqual(log.regrade("checks-9"), 16 if late else 8)
                result = study.compare()
                self.assertEqual(saved, log.receipts)
                self.assertEqual(analysis.report(log, "p0", None)["first"], {"UNKNOWN": 1})
                self.assertEqual(analysis.report(log, "p0", "checks-9")["first"], {"PASS": 1})
                if late:
                    self.assert_insufficient(result)
                    self.assertIn("grade", str(result["gaps"]))
                else:
                    self.assertEqual(result["signals"][0]["status"], "RECHECK_DECLINE")

    def test_old_freeze_without_time_stays_unknown_and_is_not_replaced(self):
        log = self.ledger()
        for i, period in enumerate(PERIODS):
            log.record(run_record("P01", "worker", i))
            if i < 8:
                log.append(dict(kind="baseline", period=period))
        saved = {p: p.read_bytes() for p in log.root.iterdir()}
        replayed = records.Log(log.root)
        result = analysis.compare(replayed, PERIODS[:8], PERIODS[8:], None)
        self.assert_insufficient(result)
        self.assertEqual(result["design"], "unknown")
        self.assertEqual(result["freeze_order"], "unknown")
        self.assertEqual(replayed.receipts, log.receipts)
        self.assertEqual(saved, {p: p.read_bytes() for p in saved})

    def test_bad_receipts_cannot_support_a_signal_even_inside_a_consistent_chain(self):
        for field in ("plan_receipt", "baseline_digest"):
            with self.subTest(field=field):
                log = self.ledger()
                study = collect(log)
                path = max(log.root.iterdir())
                envelope = json.loads(path.read_bytes())
                envelope["event"][field] = "sha256:" + "0" * 64
                path.write_bytes(records.canonical(envelope))
                with self.assertRaisesRegex(ValueError, "integrity"):
                    records.Log(log.root)
                envelope["digest"] = records.digest([envelope["previous"], envelope["event"]])
                path.write_bytes(records.canonical(envelope))
                replay = analysis.compare(records.Log(log.root), plan=study.receipt)
                self.assert_insufficient(replay)
                self.assertTrue(replay["chronology_gaps"])

    def test_confirmation_needs_independent_review_and_the_first_fresh_attempt(self):
        for agrees, failed, expected in ((True, True, "CORROBORATED"),
                                         (True, False, "NOT_CORROBORATED"),
                                         (False, True, "NOT_CORROBORATED")):
            with self.subTest(agrees=agrees, failed=failed):
                log = self.ledger()
                study = collect(log)
                with patch.object(records, "now", return_value=CHECKPOINT_AT):
                    checkpoint = study.compare(seal=True)
                    self.assertEqual(study.compare(seal=True), checkpoint)
                self.assertEqual(checkpoint["signals"][0]["confirmation"], "PENDING")
                data = review(checkpoint, corroborates={"change": agrees})
                with self.assertRaises(ValueError):
                    confirmation.confirm(log, data)
                item = fresh()
                if not failed:
                    item["turns"][0]["answer"] = {"expression": "enabled and value >= threshold"}
                study.record(item, at=REPEAT_END)
                retry = fresh(started="2026-04-01T03:02:00Z")
                retry["turns"][0]["session"] = "retry"
                study.record(retry, at="2026-04-01T03:03:00Z")
                with patch.object(records, "now", return_value=SUBMIT_AT):
                    for change in (dict(independent=False), dict(independent=1), dict(checkpoint="other"),
                                   dict(reviewed_at=CHECKPOINT_AT), dict(reviewed_at=REPEAT_START),
                                   dict(reviewer="other"), dict(evidence="tbd"), dict(corroborates={})):
                        with self.assertRaises(ValueError):
                            confirmation.confirm(log, dict(data, **change))
                    report = confirmation.confirm(log, data)
                    with self.assertRaises(ValueError):
                        confirmation.confirm(log, data)
                self.assertEqual(report["signals"][0]["confirmation"], expected)
                self.assertEqual(report["repeat"]["trial"], item["trial"])
                self.assertEqual(analysis.report(log, "repeat", None)["additional"], {"FAIL": 1})

    def test_incomplete_mismatched_or_stale_repeat_cannot_confirm(self):
        for changes in (dict(status="timeout"), dict(engine="changed"), dict(started=CHECKPOINT_AT)):
            with self.subTest(changes=changes):
                log = self.ledger()
                study = collect(log)
                with patch.object(records, "now", return_value=CHECKPOINT_AT):
                    checkpoint = study.compare(seal=True)
                study.record(fresh(**changes), at=REPEAT_END)
                self.assertEqual(study.compare()["signals"][0]["confirmation"], "INSUFFICIENT")
                with self.assertRaises(ValueError):
                    confirmation.confirm(log, review(checkpoint))

    def test_prior_observation_or_contradictory_collection_order_is_not_prospective(self):
        for i, started, at, expected in [
                (0, "2025-12-30T00:00:00Z", None, "retrospective"),
                (0, "2025-12-31T00:00:00Z", None, "unknown"),
                (0, "2026-03-02T12:00:00Z", None, "unknown"),
                (1, "2026-03-01T00:00:00Z", None, "unknown"),
                (1, "2026-03-02T12:00:00Z", "2026-03-20T12:00:00Z", "unknown"),
                (15, "2026-04-01T00:00:00Z", None, "unknown")]:
            with self.subTest(started=started, at=at):
                items = [run_record("P01", "worker", n) for n in range(16)]
                items[i]["started"] = started
                result = collect(self.ledger(), items=items, at=at).compare()
                self.assert_insufficient(result)
                self.assertEqual(result["design"], expected)

    def test_reused_session_after_confirmation_reopens_eligibility(self):
        log = self.ledger()
        study = collect(log)
        with patch.object(records, "now", return_value=CHECKPOINT_AT):
            checkpoint = study.compare(seal=True)
        study.record(fresh(), at=REPEAT_END)
        with patch.object(records, "now", return_value=SUBMIT_AT):
            result = confirmation.confirm(log, review(checkpoint))
        saved = result["independent_review"]
        retry = fresh(started="2026-04-01T05:00:00Z", status="process_error")
        study.record(retry, at="2026-04-01T05:05:00Z")
        reopened = analysis.compare(records.Log(log.root), plan=study.receipt)
        self.assertEqual(reopened["independent_review"], saved)
        self.assertEqual(reopened["signals"][0]["confirmation"], "INSUFFICIENT")
        self.assertIn("fresh session", str(reopened["gaps"]))

    def test_frozen_labels_alone_preserve_transitions_without_supplying_order(self):
        log = self.ledger()
        collect(log)
        view = SimpleNamespace(runs=log.runs, frozen=log.frozen)
        result = analysis.compare(view, PERIODS[:8], PERIODS[8:], None)
        self.assert_insufficient(result)
        self.assertEqual(result["design"], "unknown")
        self.assertEqual(result["signals"][0]["changes"], {"PASS_TO_FAIL": 8})
        self.assertTrue(result["signals"][0]["baseline_frozen"])
        self.assertEqual(result["baseline_receipts"], dict.fromkeys(PERIODS[:8]))

    def test_tied_first_attempt_and_retry_cannot_be_ordered_by_manual_import(self):
        for i in (0, 8):
            with self.subTest(index=i):
                log = self.ledger()
                items = [run_record("P01", "worker", n) for n in range(16)]
                study = Study(log, spec_for(items[0], PERIODS))
                for n, item in enumerate(items):
                    study.record(item)
                    if n == i:
                        retry = run_record("P01", "worker", 17)
                        retry.update(period=item["period"],
                                     started=item["started"].replace("12:00:00Z", "20:00:00+08:00"))
                        if n == 8:
                            retry["turns"][0]["answer"] = {"expression": "enabled and value >= threshold"}
                        study.record(retry)
                    if n < 8:
                        study.freeze(item["period"])
                result = study.compare()
                self.assert_insufficient(result)
                self.assertIn("retry", str(result["gaps"]))
                self.assertEqual(result["signals"][0]["changes"], {"PASS_TO_FAIL": 8})
                report = analysis.report(log, PERIODS[i], None)
                self.assertEqual(report["first"], {"PASS" if i == 0 else "FAIL": 1})
                self.assertEqual(report["additional"], {"FAIL" if i == 0 else "PASS": 1})

    def test_tied_retry_cannot_supply_confirmation(self):
        log = self.ledger()
        study = collect(log)
        with patch.object(records, "now", return_value=CHECKPOINT_AT):
            checkpoint = study.compare(seal=True)
        study.record(fresh(), at=REPEAT_END)
        retry = fresh()
        retry["turns"][0].update(session="retry", answer={"expression": "enabled and value >= threshold"})
        study.record(retry, at=REPEAT_END)
        self.assertEqual(study.compare()["signals"][0]["confirmation"], "INSUFFICIENT")
        with self.assertRaises(ValueError):
            confirmation.confirm(log, review(checkpoint))

    def test_shared_ledger_cannot_append_or_create(self):
        root = Path(self.enterContext(TemporaryDirectory())) / "new"
        with self.assertRaisesRegex(ValueError, "read-only"), records.ledger(root, read_only=True, create=True):
            self.fail("read-only created a store")
        self.assertFalse(root.exists())
        root.mkdir(mode=0o700)
        with records.ledger(root, read_only=True) as reader:
            with self.assertRaisesRegex(ValueError, "read-only"):
                reader.record(run_record("P01", "worker", 0))
            self.assertEqual(reader.size, 0)
            self.assertFalse(reader.runs)
        self.assertFalse(list(root.iterdir()))
