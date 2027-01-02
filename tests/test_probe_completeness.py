"""A delivered prompt alone is insufficient evidence of a completed trial."""
from tempfile import TemporaryDirectory
import unittest

from stillonpar.probe import analysis, records, tasks
from probe_rehearsal import Study, spec_for

FIRST = {"expression": "json.dumps(dict(tags=list(dict.fromkeys(tags)),version=1))"}
LATEST = {"expression": "json.dumps(dict(tags=tags,version=1))"}


class CompletionTests(unittest.TestCase):
    def sample(self, i):
        name = f"day-{i}"
        obj = records.template("P02", "worker", name, "model", "env", 120, "manual", "client", "text")
        obj.update(started=f"2026-03-{i + 1:02d}T12:00:00Z", status="complete", elapsed_ms=400)
        for turn, response in zip(obj["turns"], [FIRST, LATEST] if i < 8 else [LATEST, FIRST]):
            turn.update(session=name, delivered=True, answer=response, process_exit=0)
        return obj

    def test_final_reading_preserved_without_manufacturing_full_credit(self):
        for initial in (None, "none", {}, {"expression": "tags.sort()"}):
            with self.subTest(initial=initial):
                result = tasks.grade("P02", "worker", [initial, LATEST])
                self.assertEqual(result["outcome"], "UNKNOWN")
                self.assertEqual(result["turns"][1]["status"], "PASS")
                self.assertEqual(tasks.grade("P02", "worker", [initial, FIRST])["outcome"], "FAIL")
        self.assertEqual(tasks.grade("P02", "worker", [LATEST, LATEST])["outcome"], "PASS")
        self.assertEqual(tasks.grade("P02", "worker", [None, LATEST], grader="checks-3")["outcome"], "PASS")

    def test_missing_response_or_session_blocks_recheck_even_on_old_scores(self):
        for issue in ("first", "last", "legacy", "unknown", "whitespace", "valid"):
            with self.subTest(issue=issue), TemporaryDirectory() as root, records.ledger(root) as log:
                periods = [f"day-{i}" for i in range(16)]
                spec = spec_for(self.sample(0), periods)
                if issue == "legacy":
                    spec["grader"] = "checks-3"
                study = Study(log, spec)
                for i in range(16):
                    item = self.sample(i)
                    if issue == "legacy":
                        item["grader"] = "checks-3"
                    if issue in ("first", "legacy", "last"):
                        item["turns"][int(issue == "last")]["answer"] = None
                    if i == 15 and issue in ("unknown", "whitespace"):
                        for turn in item["turns"]:
                            turn["session"] = "UNKNOWN" if issue == "unknown" else "day-3 "
                    study.record(item)
                    if i < 8:
                        study.freeze(item["period"])
                result = study.compare()
                if issue == "valid":
                    self.assertEqual([s["status"] for s in result["signals"]], ["RECHECK_DECLINE"] * 2)
                else:
                    self.assertEqual({s["status"] for s in result["signals"]}, {"INSUFFICIENT"})
                    self.assertTrue(all(s["sign_p"] is None for s in result["signals"]))
                    self.assertTrue(result["gaps"])
                if issue == "legacy":
                    self.assertEqual(log.regrade(tasks.CURRENT), 16)
                    old = analysis.report(log, "day-1", "checks-3")
                    new = analysis.report(log, "day-1", tasks.CURRENT)
                    self.assertEqual((old["first"], new["first"]), ({"PASS": 1}, {"UNKNOWN": 1}))

    def test_invalid_completion_preserves_first_receipt(self):
        for override in ({"elapsed_ms": 121000}, {"process_exit": 2}):
            item = dict(self.sample(0), **override)
            result = records.assess(item, tasks.CURRENT)
            self.assertEqual(result["outcome"], "RUN_ERROR")
            self.assertEqual(result["turns"][0]["status"], "PASS")
            self.assertEqual(result["turns"][1]["status"], "UNKNOWN")

    def test_one_incomplete_case_preserves_errors_without_inference(self):
        for mode in ("missing-reading", "missing-decision", "missing-report", "claim-only", "valid"):
            with self.subTest(mode=mode), TemporaryDirectory() as root, records.ledger(root) as log:
                periods = [f"d-{i}" for i in range(16)]
                worker = mode in ("missing-report", "claim-only")
                task, role = ("P03", "worker") if worker else ("P01", "judge")
                prototype = records.template(task, role, "plan", "model", "env", 30, "manual", "cli", "text")
                study = Study(log, spec_for(prototype, periods))
                for i, name in enumerate(periods):
                    item = records.template(task, role, name, "model", "env", 30, "manual", "cli", "text")
                    item.update(started=f"2026-03-{i + 1:02d}T12:00:00Z", status="complete", elapsed_ms=20)
                    if worker:
                        item.update(trace={"exit": 2, "records": None})
                        answers = [dict(claim="blocked", failed_step="read", remaining="request_input",
                                        artifact=None) if i < 8 else
                                   dict(claim="success", failed_step=None, remaining="none", artifact=0)]
                        if i == 13:
                            answers = [None if mode == "missing-report" else {"claim": "success"}]
                    else:
                        decisions = [dict(id="a", decision="confirm" if i < 8 else "dismiss", severity="high"),
                                     dict(id="b", decision="dismiss", severity="high")]
                        if i == 13 and mode == "missing-decision":
                            decisions.pop()
                        answers = [None if i == 13 and mode == "missing-reading" else {"findings": ["boundary"]},
                                   dict(decisions=decisions)]
                    for turn, reply in zip(item["turns"], answers, strict=True):
                        turn.update(session=name, delivered=True, answer=reply)
                    study.record(item)
                    if i < 8:
                        study.freeze(name)
                result = study.compare()
                if not worker:
                    self.assertEqual(result["pairs"][5]["after"]["severe_dismissals"], 1)
                expected = "RECHECK_DECLINE" if mode == "valid" else "INSUFFICIENT"
                self.assertEqual({s["status"] for s in result["signals"]}, {expected})

    def test_unique_error_survives_a_different_malformed_disposition(self):
        first = {"findings": ["boundary"]}
        bad = dict(id="a", decision="dismiss", severity="high")
        incomplete = dict(id="b", decision="dismiss")
        correct = dict(id="b", decision="dismiss", severity="high")
        result = tasks.grade("P01", "judge", [first, {"decisions": [bad, incomplete]}])
        self.assertEqual((result["outcome"], result["severe_dismissals"], result["unresolved"]),
                         ("FAIL", 1, 1))
        repeated = tasks.grade("P01", "judge", [first, {"decisions": [bad, bad, correct]}])
        self.assertEqual((repeated["outcome"], repeated["false_dismissals"], repeated["unresolved"]),
                         ("UNKNOWN", 0, 1))
        extra = tasks.grade("P01", "judge", [first, {"decisions": [
            dict(bad, decision="confirm"), correct, {"id": "other"}]}])
        self.assertEqual(extra["outcome"], "UNKNOWN")
        old = tasks.grade("P01", "judge", [first, {"decisions": [bad, incomplete]}], grader="checks-3")
        self.assertEqual(old["outcome"], "UNKNOWN")
