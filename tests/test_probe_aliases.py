"""An observation window and a session have the same scope across retries."""
from pathlib import Path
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
        self.assertEqual(other["comparison"], "matched-9")

    def test_fullwidth_placeholder_blocks_legacy_grades(self):
        def edit(run, i):
            if i == 0:
                run["turns"][0]["session"] = "ＮＩＬ"
        result = window(edit, grader="checks-7")
        self.assertEqual(result["signals"][0]["status"], "INSUFFICIENT")
        self.assertIn("missing sessions", str(result["gaps"]))

    def test_digest_case_cannot_hide_ownership_by_a_failed_retry(self):
        digest = records.digest(str(SESSION))
        for grader in ("checks-3", "checks-6", "checks-7"):
            for variant in (digest, digest.upper(), "sha256:" + digest[7:].upper()):
                with self.subTest(grader=grader, variant=variant):
                    retry = run_record("P02", "worker", 7)
                    retry.update(attempt=2, status="process_error",
                                 started="2026-03-08T13:00:00Z")
                    for t in retry["turns"]:
                        t["session"] = str(SESSION)

                    def edit(run, i):
                        if i == 10:
                            for t in run["turns"]:
                                t["session"] = variant

                    result = window(edit, "P02", grader=grader, extras=[scored(retry)])
                    self.assertIn("reused", str(result["gaps"]))
                    self.assertEqual({s["status"] for s in result["signals"]}, {"INSUFFICIENT"})
                    self.assertTrue(all(s["sign_p"] is None for s in result["signals"]))

    def test_unreported_comparison_settings_do_not_count_as_matched(self):
        for key in ("engine", "model", "environment"):
            for name in ("not-collected", "not.reported", "NIL", "not_disclosed", "NA.TBD", "pending_na"):
                with self.subTest(key=key, name=name):
                    result = window(lambda run, i: run.update({key: name}), grader="checks-6")
                    self.assertEqual(result["signals"][0]["status"], "INSUFFICIENT")
                    self.assertIn(key, result["pairs"][0]["differences"])

    def test_joined_omissions_are_not_session_keys_for_a_new_comparison(self):
        for label in ("N/A, TBD", "未知、待定", "N/A (not applicable)", "N/A — not available", "NA-TBD",
                      "ctx-unknown-1"):
            with self.subTest(label=label):
                def edit(run, i):
                    if i == 8:
                        run["turns"][0]["session"] = label
                result = window(edit)
                signal, = result["signals"]
                self.assertEqual(result["pairs"][0]["after"]["outcome"], "FAIL")
                if label == "ctx-unknown-1":
                    self.assertEqual(signal["status"], "RECHECK_DECLINE")
                else:
                    self.assertEqual(signal["status"], "INSUFFICIENT")
                    self.assertIn("missing sessions", str(result["gaps"]))
                    self.assertIsNone(signal["sign_p"])

    def test_manual_template_default_is_not_a_provider_version(self):
        for value in ("manual-1", "MANUAL-1", "client-1"):
            with self.subTest(value=value):
                result = window(lambda r, i: r.update(engine=value), grader="checks-7")
                first, = result["signals"]
                if value == "client-1":
                    self.assertEqual(first["status"], "RECHECK_DECLINE")
                    self.assertEqual(first["sign_p"], 0.0078125)
                else:
                    self.assertEqual(first["status"], "INSUFFICIENT")
                    self.assertIsNone(first["sign_p"])
                    self.assertIn("engine", result["pairs"][0]["differences"])

    def test_regular_session_aliases_with_a_digest_like_prefix_remain_case_sensitive(self):
        def edit(run, i):
            if i in (0, 8):
                run["turns"][0]["session"] = "sha256:" + ("CAB" if i else "cab")
        result = window(edit)
        self.assertEqual(result["signals"][0]["status"], "RECHECK_DECLINE")
        self.assertEqual(result["signals"][0]["sign_p"], 0.0078125)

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
            self.assertEqual(tasks.CURRENT, "checks-9")
            for grader in ("checks-6", "checks-7", "checks-8", tasks.CURRENT):
                self.assertEqual(log.regrade(grader), 2)
                self.assertEqual(log.regrade(grader), 0)
        with records.ledger(root) as log:
            for i, (old, new) in enumerate([("RUN_ERROR", "PASS"), ("PASS", "RUN_ERROR")]):
                self.assertEqual(analysis.report(log, f"p{i}", "checks-5")["first"], {old: 1})
                for grader in ("checks-6", "checks-7", "checks-8", tasks.CURRENT):
                    self.assertEqual(analysis.report(log, f"p{i}", grader)["first"], {new: 1})
            first, second = log.runs.values()
            self.assertEqual(first["turns"][0]["session"], SESSION.urn)
            self.assertEqual(second["turns"][1]["session"], UUID(int=0).urn)

    def test_unreported_session_cannot_certify_any_role(self):
        for task in tasks.TASKS:
            for role in tasks.ROLES:
                trial = run_record(task, role, 0)
                for alias in ("not_collected", "ＮＩＬ", "未采集", "Not reported", "TBC"):
                    with self.subTest(task=task, role=role, alias=alias):
                        for step in trial["turns"]:
                            step["session"] = alias
                        old = records.assess(trial, "checks-7")
                        self.assertIn(old["outcome"], ("PASS", "FAIL"))
                        new = records.assess(trial, tasks.CURRENT)
                        self.assertEqual(new, {"outcome": "RUN_ERROR",
                                               "gap": "missing or inconsistent delivery receipt"})

    def test_receipt_digest_case_regrade_preserves_old_grades_and_unrelated_aliases(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        with records.ledger(root) as log:
            for i, labels in enumerate(((str(SESSION), records.digest(str(SESSION)).upper()),
                                        ("not_collected", "not_collected"), ("t1", "T1"))):
                record = run_record("P02", "worker", i)
                record["grader"] = "checks-7"
                for step, alias in zip(record["turns"], labels, strict=True):
                    step["session"] = alias
                log.record(record)
                log.append(dict(kind="baseline", period=record["period"], at=records.now()))
            receipts = log.receipts.copy()
            saved = {p: p.read_bytes() for p in root.iterdir()}
            self.assertEqual(log.regrade(tasks.CURRENT), 3)
        with records.ledger(root) as log:
            self.assertEqual(log.receipts, receipts)
            self.assertEqual(log.regrade(tasks.CURRENT), 0)
            for i, expected in enumerate((("RUN_ERROR", "PASS"), ("PASS", "RUN_ERROR"),
                                          ("RUN_ERROR", "RUN_ERROR"))):
                for grader, outcome in zip(("checks-7", tasks.CURRENT), expected, strict=True):
                    self.assertEqual(analysis.report(log, f"p{i}", grader)["first"], {outcome: 1})
            self.assertEqual(saved, {p: p.read_bytes() for p in saved})

    def test_unresolved_receipts_lose_credit_only_under_new_checks(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        with records.ledger(root) as log:
            for i, alias in enumerate(("not available", "\ufe0f", "未知")):
                trial = run_record("P01", "worker", i)
                trial["grader"] = "checks-6"
                trial["turns"][0]["session"] = alias
                self.assertEqual(log.record(trial)["grades"]["checks-6"]["outcome"], "PASS")
                log.append(dict(kind="baseline", period=trial["period"], at=records.now()))
            receipts = log.receipts.copy()
            saved = {p: p.read_bytes() for p in root.iterdir()}
            self.assertEqual(log.regrade(tasks.CURRENT), 3)
        with records.ledger(root) as log:
            self.assertEqual(log.receipts, receipts)
            self.assertEqual(log.regrade(tasks.CURRENT), 0)
            for period in receipts:
                self.assertEqual(analysis.report(log, period, None)["first"], {"PASS": 1})
                self.assertEqual(analysis.report(log, period, tasks.CURRENT)["first"], {"RUN_ERROR": 1})
            self.assertEqual(saved, {p: p.read_bytes() for p in saved})

    def test_missing_labels_suppress_alerts_even_with_original_grades(self):
        for alias in ("not available", "Not-Available", "\ufe0f", "\u0301", "未知"):
            def edit(run, i):
                if i == 7:
                    run["turns"][0]["session"] = alias
            for grader in ("checks-6", tasks.CURRENT):
                with self.subTest(alias=alias, grader=grader):
                    result = window(edit, grader=grader)
                    signal, = result["signals"]
                    self.assertEqual(signal["status"], "INSUFFICIENT")
                    self.assertIsNone(signal["sign_p"])
                    self.assertIn("missing sessions", str(result["gaps"]))
                    expected = "PASS" if grader == "checks-6" else "RUN_ERROR"
                    self.assertEqual(result["pairs"][7]["before"]["outcome"], expected)

    def test_repeated_unknown_condition_is_incomparable(self):
        for field, value in (("model", "not-available"), ("model", "0" * 40),
                             ("environment", "TBD"), ("runner", "not_known"),
                             ("engine", "Not.Available"), ("tools", "not-available")):
            with self.subTest(field=field, value=value):
                result = window(lambda run, i: run.update({field: value}), grader="checks-6")
                signal, = result["signals"]
                self.assertEqual(signal["status"], "INSUFFICIENT")
                self.assertEqual(signal["changes"], {"INCOMPARABLE": 8})
                self.assertIsNone(signal["sign_p"])
                self.assertEqual(result["pairs"][0]["differences"], [field])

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
    invalid_offset = "2026-03-09T12:00:00+00:60"

    def test_invalid_legacy_offset_blocks_rechecks_including_baseline_retries(self):
        for index in (7, 8, 16):
            with self.subTest(index=index):
                # Recreate a historical ledger. New imports reject this offset.
                root = Path(self.enterContext(TemporaryDirectory()))
                periods = [f"p{i}" for i in range(16)]
                events = []
                for i, period in enumerate(periods):
                    for n in ([7, 16] if i == 7 and index == 16 else [i]):
                        item = dict(run_record("P01", "worker", n), grader="checks-6", period=period)
                        if n == index:
                            item["started"] = self.invalid_offset
                        events.append(dict(kind="import", trial=item["trial"], record=item,
                                           grade=records.assess(item, "checks-6"),
                                           at="2026-03-09T11:30:00Z" if i < 8 else "2026-03-17T00:00:00Z"))
                    if i < 8:
                        events.append(dict(kind="baseline", period=period, at="2026-03-09T11:35:00Z"))
                previous = None
                for n, event in enumerate(events, 1):
                    row = dict(previous=previous, event=event, digest=records.digest([previous, event]))
                    (root / f"{n:08d}.json").write_bytes(records.canonical(row))
                    previous = row["digest"]
                with records.ledger(root) as log:
                    result = analysis.compare(log, periods[:8], periods[8:], None)
                self.assertEqual(result["design"], "unknown")
                signal, = result["signals"]
                self.assertEqual(signal["status"], "INSUFFICIENT")
                self.assertIsNone(signal["sign_p"])
                self.assertIn("timestamp", str(result["gaps"]))
                if index < 16:
                    self.assertEqual(result["pairs"][index % 8]["change"], "INCOMPARABLE")

    def test_older_record_with_invalid_offset_remains_readable_and_regradable(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        trial = dict(run_record("P01", "worker", 0), grader="checks-6", started=self.invalid_offset)
        event = dict(kind="import", trial=trial["trial"], record=trial, at=records.now(),
                     grade=records.assess(trial, "checks-6"))
        original = records.canonical(dict(previous=None, event=event, digest=records.digest([None, event])))
        path = root / "00000001.json"
        path.write_bytes(original)
        with records.ledger(root) as log:
            self.assertEqual(analysis.report(log, "p0", None)["first"], {"PASS": 1})
            self.assertEqual(log.regrade(tasks.CURRENT), 1)
            self.assertEqual(analysis.report(log, "p0", tasks.CURRENT)["first"], {"PASS": 1})
        self.assertEqual(path.read_bytes(), original)
        with records.ledger(root) as log:
            retry = dict(run_record("P01", "worker", 12), period="p0")
            with self.assertRaisesRegex(ValueError, "offset"):
                log.record(retry)
            self.assertEqual(log.size, 2)

    def test_preserve_chronology_of_retries_imported_by_older_interpreters(self):
        for offset, utc in (("+00:60", "11:00:00"), ("-0160", "14:00:00"),
                            ("+00:00:90", "11:58:30")):
            for valid in (True, False):
                with self.subTest(offset=offset, valid=valid):
                    root = Path(self.enterContext(TemporaryDirectory()))
                    previous = None
                    first = "2026-03-09T12:00:00" + offset
                    next_day = "2026-03-09" if valid else "2026-03-08"
                    for n, stamp in enumerate((first, next_day + "T" + utc + "Z"), 1):
                        record = dict(run_record("P01", "worker", n), period="past",
                                      grader="checks-6", started=stamp)
                        event = dict(kind="import", trial=record["trial"], record=record,
                                     at=records.now(), grade=records.assess(record, "checks-6"))
                        row = dict(previous=previous, event=event,
                                   digest=records.digest([previous, event]))
                        (root / f"{n:08d}.json").write_bytes(records.canonical(row))
                        previous = row["digest"]
                    if valid:
                        with records.ledger(root) as log:
                            self.assertEqual(log.size, 2)
                            attempts = analysis.report(log, "past", None)["attempts"]
                            self.assertEqual([a["attempt"] for a in attempts], [1, 2])
                            self.assertEqual(attempts[0]["started"], first)
                    else:
                        with self.assertRaisesRegex(ValueError, "time order"), records.ledger(root):
                            self.fail("accepted a backdated retry")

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
