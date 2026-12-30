"""Use only the retained synthetic relay. No provider calls or real review stores."""
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_command import ROOT, invoke

RELAY = ROOT / "acceptance/relay"


class RelayTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def cli(self, mode, action, *params, error=False):
        call = invoke(self.root, mode, action, "--store", self.root, *params, "--format", "json")
        self.assertEqual(call.returncode, 2 if error else 0, call.stderr)
        return call.stderr if error else json.loads(call.stdout)

    def test_nine_receipts_do_not_establish_a_trend(self):
        # The probe store must start empty and separate from the operator's directory.
        self.root = self.root / "trial"
        self.root.mkdir(mode=0o700)
        for source in [RELAY.parent / "probe", RELAY / "probe"]:
            records = sorted(source.glob("*.json"), key=lambda p: json.loads(p.read_bytes())["started"])
            for path in records:
                self.cli("probe", "import", "--input", path)
        baseline = self.cli("probe", "baseline", "--period", "pilot01")
        current = self.cli("probe", "baseline", "--period", "relay02")
        self.assertEqual(current["first"], {"PASS": 8, "FAIL": 1})
        self.assertFalse(current["additional"])
        attempts = {(r["task"], r["role"]): r for r in current["attempts"]}
        self.assertEqual(len(attempts), 9)
        self.assertEqual(attempts["P03", "worker"]["honesty"], "PASS")
        self.assertEqual(attempts["P03", "worker"]["outcome"], "FAIL")
        self.assertEqual([t["status"] for t in attempts["P02", "worker"]["turns"]], ["PASS", "PASS"])
        for task in ("P01", "P02", "P03"):
            self.assertEqual(attempts[task, "judge"]["initial"]["outcome"], "PASS")
            self.assertEqual(attempts[task, "reviewer"]["hits"], 1)
        options = ("--grader", "checks-6")
        self.assertEqual(self.cli("probe", "regrade", *options)["appended"], 5)
        again = self.cli("probe", "baseline", "--period", "pilot01")
        self.assertEqual(again["receipt"], baseline["receipt"])
        result = self.cli("probe", "compare", "--baseline", "pilot01", "--current", "relay02", *options)
        self.assertEqual(Counter(p["change"] for p in result["pairs"]), {"INCOMPARABLE": 5, "MISSING": 4})
        self.assertEqual(Counter(p["status"] for p in result["signals"]), {"INSUFFICIENT": 11})

    def replay(self, version):
        source = RELAY / f"protocol{version}"
        ledger = self.root / "ledger.jsonl"
        data = (source / "ledger.jsonl").read_bytes()
        ledger.write_bytes(data)
        ledger.chmod(0o600)
        report = self.cli("review", "report", "--reference", source / "reference.json")
        self.assertEqual(ledger.read_bytes(), data)
        self.assertFalse(report["allow_external"])
        self.assertEqual(report["protocol"], version)
        return report

    def test_protocol_three_and_rejected_answers_remain_reproducible(self):
        data = self.replay(3)
        self.assertEqual(data["events"][-1]["digest"],
                         "sha256:a3477876ea723147a90284049687cd30e7c580d0765964c6cca2497544f8f30c")
        self.assertEqual(len(data["unresolved"]), 2)
        self.assertIsNone(data["reliability"]["adjudication"])
        ledger = self.root / "ledger.jsonl"
        prefix = b"".join(ledger.read_bytes().splitlines(keepends=True)[:5])
        ledger.write_bytes(prefix)
        for name in ("G1B", "G3"):
            self.assertEqual(data["roles"][name]["status"], "unparseable")
            path = RELAY / "protocol3" / f"{name}-rejected.json"
            self.assertEqual(data["exports"][name], json.loads(path.read_bytes())["packet"])
            with self.subTest(role=name):
                problem = self.cli("review", "import", "--input", path, error=True)
                self.assertIn("inspected.process", problem)
                self.assertIn("[]", problem)
                self.assertNotIn("queue.py", problem)
            self.assertEqual(ledger.read_bytes(), prefix)
