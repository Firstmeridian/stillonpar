"""Exercise the installed command as an ordinary user with a separate evidence file."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "acceptance/synthetic/evidence.json"


def invoke(cwd, *args, no_tools=False):
    binary = os.getenv("STILLONPAR_BIN")
    env = {"HOME": str(cwd), "PATH": "" if no_tools else os.environ["PATH"],
           "LC_ALL": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
    if binary:
        command = [binary]
    else:
        command = [sys.executable, "-m", "stillonpar"]
        env["PYTHONPATH"] = str(ROOT / "src")
    return subprocess.run([*command, *args], cwd=cwd, env=env, text=True,
                          capture_output=True, timeout=20)


class TestAuditCLI(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.sample = json.loads(INPUT.read_text())

    def audit(self, fmt="json"):
        (self.root / "input.json").write_text(json.dumps(self.sample))
        result = invoke(self.root, "audit", "--input", "input.json", "--format", fmt, no_tools=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(set(self.root.iterdir()), {self.root / "input.json"})
        return json.loads(result.stdout) if fmt == "json" else result.stdout

    def test_delivery_vs_now(self):
        expected = json.loads((ROOT / "acceptance/expected/observations.json").read_text())
        data = self.audit()
        text = self.audit("text")
        self.assertEqual(data["format"], "stillonpar-report-1")
        self.assertEqual(len(data["cases"]), 4)
        for item in data["cases"]:
            d, n = (expected[item["id"]][s] for s in ("D", "N"))
            self.assertEqual(item["verdicts"], {"D": d, "N": n})
            self.assertIn(f"{item['id']}  D={d}  N={n}", text)
        self.assertIn("F01", text.splitlines()[0])
        self.assertNotIn("%", text)
        self.assertNotIn("给 JSON", json.dumps(data, ensure_ascii=False))

    def test_actions_do_not_follow_ids(self):
        self.sample["cases"].reverse()
        for i, case in enumerate(self.sample["cases"]):
            case["id"] = "new-" + str(i)
        report = self.audit()
        self.assertEqual({i["id"]: i["action"] for i in report["cases"]},
                         {"new-3": "FIX", "new-2": "NOT_REPRODUCED",
                          "new-1": "RECOVER", "new-0": "PASS"})

    def test_all_correct_no_invented_problem(self):
        for case in self.sample["cases"]:
            for stage in ("D", "N"):
                case["snapshots"][stage] = case["snapshots"]["T"]
        self.assertEqual(self.audit()["counts"], {"PASS": 4})
        self.assertNotIn("FIX", self.audit("text"))

    def test_bad_inputs_have_no_success_report(self):
        (self.root / "bad").write_text('{"format":"x","format":"example-1"}')
        for filename in ["bad", "nonexistent"]:
            p = invoke(self.root, "audit", "--input", filename)
            self.assertEqual(p.returncode, 2, p.stderr)
            self.assertEqual(p.stdout, "")
            self.assertNotIn("Traceback", p.stderr)
        for data in [{"format": "unsupported"}, {**self.sample, "cases": self.sample["cases"] * 2}]:
            (self.root / "bad").write_text(json.dumps(data))
            self.assertEqual(invoke(self.root, "audit", "--input", "bad").returncode, 2)
