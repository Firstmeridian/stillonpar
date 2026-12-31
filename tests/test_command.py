"""Exercise the installed command as an ordinary user with a separate evidence file."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "acceptance/synthetic/evidence.json"


def copy_pages(destination, *, source=ROOT / "acceptance/synthetic/codex"):
    """Copy the flat synthetic export without inheriting read-only archive modes."""
    destination.mkdir(mode=0o700)
    for page in source.iterdir():
        shutil.copyfile(page, destination / page.name)
    return destination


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

    def test_empty_paths_and_history_windows_do_not_widen_scope(self):
        from stillonpar.timeline import window
        for option in ("since", "until"):
            with self.subTest(date=option), self.assertRaises(ValueError):
                window(**{option: ""})
        for command in (
                ("audit", "--input", INPUT, "--since", ""),
                ("audit", "--input", INPUT, "--until", ""),
                ("history", "--index", ROOT / "acceptance/synthetic/codex/index.json", "--until", ""),
                ("history", "--index", ""),
                ("history", "--index", "  "),
                ("prepare", "list", "--index", ""),
                ("probe", "report", "--store", "", "--period", "one"),
                ("probe", "import", "--store", "", "--input", ROOT / "acceptance/probe/worker03.json"),
                ("review", "report", "--store="),
                ("snapshot", "--repo", "", "--file", "a")):
            with self.subTest(command=command), tempfile.TemporaryDirectory() as folder:
                result = invoke(folder, *command, no_tools=True)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("blank", result.stderr)
                self.assertFalse(list(Path(folder).iterdir()))

    def test_single_value_options_cannot_quietly_replace_inputs(self):
        for args in (
                ("prepare", "template", "--repo", ".", "--input", "one", "--input=two", "--out", "out"),
                ("prepare", "observe", "--repo", ".", "--input=one", "--input", "two", "--out", "out",
                 "--observations", "check"),
                ("review", "report", "--reference", "one", "--reference", "two", "--store", "log"),
                ("probe", "import", "--store", "one", "--store", "two", "--input", "record"),
                ("audit", "--input", str(INPUT), "--format=json", "--format", "text")):
            with self.subTest(command=args[:2]):
                result = invoke(self.root, *args)
                self.assertEqual(result.returncode, 2)
                self.assertIn("only once", result.stderr)
                self.assertFalse(result.stdout)
                self.assertEqual(list(self.root.iterdir()), [])

    def test_single_value_tracking_is_local_to_each_parse(self):
        from stillonpar.cli import parser
        p = parser()
        for _ in range(2):
            opts = p.parse_args(["audit", "--input", "one", "--format", "json", "--input=two"])
            self.assertEqual(opts.input, [Path("one"), Path("two")])
            self.assertEqual(opts.format, "json")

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

    def test_conflicting_rules_do_not_prescribe_an_impossible_fix(self):
        self.sample["cases"] = self.sample["cases"][-1:]
        self.sample["requirements"].append(
            dict(self.sample["requirements"][0], id="second", value=2))
        self.assertEqual(self.audit()["counts"], {"CONFLICT": 1})
        report = self.audit("text")
        self.assertIn("CONFLICT", report)
        self.assertIn("$.tags", report)
        self.assertNotIn("FIX", report)

    def test_installed_variants_match_in_both_views(self):
        correct = self.sample["cases"][-1]["snapshots"]["T"]
        self.sample["cases"][0]["snapshots"]["N"] = correct
        self.sample["cases"][1]["snapshots"].pop("D")
        self.sample["cases"][2]["snapshots"]["N"].pop("output_json")
        self.sample["cases"][3]["snapshots"]["N"] = {
            "commit": "changed", "output_json": '{"tags":["a","a","B"],"version":true}'}
        self.sample["requirements"][-1]["value"] = ["Z", "Z", "new"]
        for case in self.sample["cases"]:
            for snap in case["snapshots"].values():
                if snap and "output_json" in snap:
                    parsed = json.loads(snap["output_json"])
                    if parsed.get("tags") == ["a", "a", "B"]:
                        parsed["tags"] = ["Z", "Z", "new"]
                    snap["output_json"] = json.dumps(parsed, indent=5, sort_keys=True)
        self.sample["cases"].reverse()
        expected = [("PASS", "FAIL"), ("UNKNOWN", "UNKNOWN"),
                    ("UNKNOWN", "PASS"), ("FAIL", "PASS")]
        for idx, case in enumerate(self.sample["cases"]):
            case["id"] = str(idx)
        data, text = self.audit(), self.audit("text")
        for entry in data["cases"]:
            d, n = expected[int(entry["id"])]
            self.assertEqual(entry["verdicts"], {"D": d, "N": n})
            self.assertIn(f"{entry['id']}  D={d}  N={n}", text)
        self.sample["requirements"][-1]["check"] = "unsupported"
        self.assertIn("unsupported check", self.audit("text"))
        self.assertIn("unsupported check", json.dumps(self.audit()))

    def test_batched_independent_contracts_preserve_order_and_reject_collisions(self):
        def source(label, expected, value):
            entry = {"format": "example-1", "turns": [{"id": "spec-" + label}],
                     "requirements": [{"id": label, "from": "spec-" + label, "field": "enabled",
                                       "check": "json_equals", "value": expected}],
                     "cases": [{"id": label, "snapshots": {
                         step: {"commit": "release-" + step, "output_json": json.dumps({"enabled": value})}
                         for step in ["D", "N"]}}]}
            (self.root / label).write_text(json.dumps(entry))
        source("one", True, True)
        source("two", False, 0)
        source("three", "yes", "Yes")
        cmd = ["audit", "--input", "one", "--input", "two", "--input", "three", "--format", "json"]
        cp = invoke(self.root, *cmd, no_tools=True)
        self.assertEqual(cp.returncode, 0, cp.stderr)
        data = json.loads(cp.stdout)
        self.assertEqual(data["rules"], "field-checks-2")
        self.assertEqual([c["id"] for c in data["cases"]], ["two", "three", "one"])
        self.assertEqual(data["counts"], {"FIX": 2, "PASS": 1})
        self.assertEqual(data["cases"][0]["checks"][0]["source"], "spec-two")
        duplicate = invoke(self.root, *cmd, "--input", "one")
        self.assertEqual(duplicate.returncode, 2)
        self.assertFalse(duplicate.stdout)
        self.assertIn("duplicate", duplicate.stderr)

    def test_version_identifies_the_installed_distribution(self):
        from importlib.metadata import PackageNotFoundError, version
        cp = invoke(self.root, "--version")
        self.assertEqual(cp.returncode, 0, cp.stderr)
        try:
            expected = version("stillonpar")
        except PackageNotFoundError:
            expected = "source"
        self.assertEqual(cp.stdout.strip(), f"stillonpar {expected}")
