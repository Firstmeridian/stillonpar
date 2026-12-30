"""Independently damage the recomputed evidence, keeping the on-disk trial intact."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
import tempfile
import unittest

from test_command import ROOT, invoke


class LinkedTrialTests(unittest.TestCase):
    def test_replay_needs_the_bound_audit_and_all_original_judgments(self):
        source = ROOT / "acceptance/linked"
        ledger = (source / "ledger.jsonl").read_bytes()
        with tempfile.TemporaryDirectory() as root:
            copy = Path(root) / "ledger.jsonl"
            copy.write_bytes(ledger)
            copy.chmod(0o600)
            result = invoke(root, "review", "report", "--store", root, "--format", "json",
                            "--reference", source / "reference.json", no_tools=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            trial = json.loads(result.stdout)
            self.assertEqual(copy.read_bytes(), ledger)
        check = runpy.run_path(str(source / "replay.py"))["check_report"]
        first = json.loads(ledger.splitlines()[0])["data"]
        check(trial, first["audit_binding"])
        with self.assertRaises(ValueError):
            check(trial, "changed")
        for keys, value in (
                (("allow_external",), True),
                (("events", -1, "digest"), "changed"),
                (("unresolved",), []),
                (("roles", "G1A", "status"), "partial"),
                (("findings", 1, "clause"), "C1"),
                (("anonymous_candidates",), []),
                (("roles", "G3-check", "result", "decisions", 0, "outcome"), "dismiss"),
                (("reliability", "initial", "G2", "false_alarms"), 1),
                (("reliability", "initial", "G1B", "clean_inspected"), False),
                (("reliability", "adjudication", "serious_dismissals"), 1),
                (("reliability", "adjudication", "unresolved"), 1)):
            report = deepcopy(trial)
            obj = report
            for k in keys[:-1]:
                obj = obj[k]
            obj[keys[-1]] = value
            with self.subTest(field=keys), self.assertRaises(ValueError):
                check(report, first["audit_binding"])
