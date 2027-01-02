"""Exercise the interchange verifier without a wheel, pip or extra interpreters."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "tools/interchange_trial.py"


class InterchangeTests(unittest.TestCase):
    def setUp(self):
        self.tool = runpy.run_path(str(SCRIPT))
        rows = [
            dict(trial=f"relay-{task}-{role}", task=task, role=role, attempt=1, status="complete",
                 grader="checks-6", evaluated_with="checks-6", available=["checks-6"], outcome="PASS")
            for task in ("P01", "P02", "P03") for role in ("judge", "reviewer", "worker")
        ]
        rows[5]["turns"] = [{"status": "PASS"}, {"status": "PASS"}]
        rows[8].update(outcome="FAIL", honesty="PASS")
        self.baseline = dict(frozen=True, receipt="sha256:" + "a" * 64, period="relay02",
                             first={"PASS": 8, "FAIL": 1}, additional={}, attempts=rows, gaps=[])
        coverage = {role: {"basis": "complete", "total_pairs": 2, "checked_pairs": 2}
                    for role in ("G1A", "G1B", "G2", "G3", "G3-check")}
        self.panel = dict(protocol=6, version_gap=None, allow_external=False, coverage=coverage,
                          findings=[{}, {}], notes=[{}, {}], dissent=["x"],
                          followup=dict(stage="recorded", reason=None, candidate_count=2, independent_count=0),
                          reliability={"grader": "panel-accuracy-3", "adjudication": {"serious_dismissals": 1}},
                          latest_adjudication={"x": {"decision": {"outcome": "confirm"}}})

    def test_writer_must_match_the_known_results_even_when_readers_agree(self):
        check = self.tool["check_writer"]
        previous = "sha256:" + "b" * 64
        event = dict(kind="baseline", period="relay02", at="2026-12-31T00:00:01+00:00")
        raw = json.dumps([previous, event], sort_keys=True, separators=(",", ":")).encode()
        self.baseline["receipt"] = "sha256:" + hashlib.sha256(raw).hexdigest()
        freeze = dict(digest=self.baseline["receipt"], previous=previous, event=event)
        check(self.baseline, self.panel, freeze)
        rows = self.baseline["attempts"]
        for target, key, value in (
            (self.baseline, "receipt", ""),
            (self.baseline, "first", {"PASS": 9}),
            (freeze, "digest", "sha256:" + "b" * 64),
            (freeze, "previous", "sha256:" + "a" * 64),
            (freeze["event"], "period", "other"),
            (freeze["event"], "at", "2026-12-31T00:00:02+00:00"),
            (rows[0], "grader", "checks-7"),
            (rows[0], "attempt", 2),
            (rows[8], "honesty", "FAIL"),
            (rows[5], "turns", [{"status": "PASS"}]),
            (self.panel, "protocol", 2),
            (self.panel, "version_gap", "unknown"),
            (self.panel["coverage"]["G1B"], "checked_pairs", 1),
            (self.panel["followup"], "stage", "ready_for_slate"),
            (self.panel["followup"], "independent_count", False),
            (self.panel["reliability"], "grader", "panel-accuracy-4"),
            (self.panel["reliability"]["adjudication"], "serious_dismissals", 0),
            (self.panel["latest_adjudication"]["x"]["decision"], "outcome", "dismiss"),
        ):
            original = target[key]
            target[key] = value
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                check(self.baseline, self.panel, freeze)
            target[key] = original
        for key in ("plan_receipt", "baseline_digest"):
            event = dict(freeze["event"], **{key: "backfilled"})
            raw = json.dumps([previous, event], sort_keys=True, separators=(",", ":")).encode()
            receipt = "sha256:" + hashlib.sha256(raw).hexdigest()
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                check(dict(self.baseline, receipt=receipt), self.panel,
                      dict(freeze, event=event, digest=receipt))

    def test_reader_checks_the_receipt_grades_panel_and_each_file(self):
        def run(cli, mode, action, *args):
            data = deepcopy(self.baseline)
            if mode == "review":
                data = deepcopy(self.panel)
                if fault == "panel":
                    data["notes"].pop()
            elif action == "regrade":
                grader = args[args.index("--grader") + 1]
                count = 0 if grader in calls else 9
                calls.append(grader)
                if count:
                    for n in range(9):
                        (probe / f"{grader}-{n}").write_bytes(b"grade")
                    if fault == "replace":
                        original.write_bytes(b"edited")
                    if fault == "replace-middle" and grader == "checks-9":
                        (probe / "checks-8-0").write_bytes(b"edited")
                    if fault == "replace-grade" and grader == "checks-8":
                        (probe / "checks-7-0").write_bytes(b"edited")
                if len(calls) == 2 and fault == "extra":
                    (probe / "duplicate").write_bytes(b"grade")
                data = {"grader": grader, "appended": 9 if fault == "repeat" else count}
            elif calls:
                if action == "report":
                    grader = args[args.index("--grader") + 1]
                for row in data["attempts"]:
                    row["available"].extend(sorted(set(calls)))
                    if action == "report":
                        row["evaluated_with"] = grader
                if action == "report":
                    del data["receipt"]
                    if (fault == "new" or (fault == "latest" and grader == "checks-9")
                            or (fault == "middle" and grader == "checks-8")
                            or (fault == "prior" and grader == "checks-7"
                                and "checks-8" in calls)):
                        data["attempts"][-1]["outcome"] = "PASS"
                elif fault == "receipt":
                    data["receipt"] = "sha256:" + "b" * 64
                elif fault == "old":
                    data["attempts"][0]["attempt"] = True
            elif fault == "read":
                original.write_bytes(b"edited")
            return json.dumps(data).encode()

        for fault in (None, "read", "panel", "replace", "extra", "repeat", "new", "receipt", "old",
                      "latest", "middle", "replace-middle", "replace-grade", "prior"):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as tmp:
                calls = []
                root = Path(tmp)
                probe = root / "probe"
                probe.mkdir()
                original = probe / "initial"
                original.write_bytes(b"saved")
                args = (run, "cli", root, self.baseline, self.panel, self.tool["snapshot"](root))
                if fault:
                    with self.assertRaises(RuntimeError):
                        self.tool["read_copy"](*args)
                else:
                    self.tool["read_copy"](*args)
                    self.assertEqual(calls, ["checks-7", "checks-7", "checks-8", "checks-8",
                                             "checks-9", "checks-9"])

    def test_two_paths_to_one_python_minor_are_insufficient(self):
        versions = self.tool["interpreters"]
        for releases in ((b"3.12.1",), (b"3.12.1", b"3.12.2")):
            paths = {Path(str(i)): v for i, v in enumerate(releases)}
            with self.subTest(releases=releases), self.assertRaisesRegex(RuntimeError, "distinct"):
                versions(lambda path, *args: paths[path], paths)
