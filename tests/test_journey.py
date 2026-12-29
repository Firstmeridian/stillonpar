"""T04 end-to-end checks with an independent driver and the installed CLI."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_command import ROOT, invoke


def contents(folder):
    """Include the Git index, refs, source, review and history exports."""
    return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


class JourneyTests(unittest.TestCase):
    def demo(self, language):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name) / language
        subprocess.run([sys.executable, "-I", ROOT / "acceptance/demo.py", root,
                        "--language", language], check=True, timeout=30)
        return root

    def reports(self, root, since="2026-12-29", until="2026-12-30"):
        before = contents(root)
        args = ("audit", "--input", Path("review.json"), "--repo", Path("repo"),
                "--index", Path("codex/index.json"), "--since", since, "--until", until,
                "--timezone", "Asia/Taipei")
        result = invoke(root, *args, "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        terminal = invoke(root, *args, "--format", "text")
        self.assertEqual(terminal.returncode, 0, terminal.stderr)
        self.assertEqual(contents(root), before)
        output = terminal.stdout + json.dumps(report, ensure_ascii=False)
        for private in ("给 JSON", "已完成", "/example/exporter", str(root), "Ran 1 test"):
            self.assertNotIn(private, output)
        self.assertNotIn("%", output)
        for case in report["cases"]:
            d, n = (case["verdicts"][key] for key in ("D", "N"))
            self.assertIn(f"{case['action']}  {case['id']}  D={d}  N={n}", terminal.stdout)
        return report, terminal.stdout

    def test_equivalent_actions_in_both_languages(self):
        expected = {
            "catalog": ("FIX", "FAIL", "FAIL"),
            "archive": ("NOT_REPRODUCED", "FAIL", "PASS"),
            "inventory": ("RECOVER", "UNKNOWN", "PASS"),
            "newsletter": ("PASS", "PASS", "PASS"),
        }
        for language in ("python", "javascript"):
            with self.subTest(language=language):
                root = self.demo(language)
                report, text = self.reports(root)
                cases = {case["id"]: case for case in report["cases"]}
                self.assertEqual(set(cases), {*expected, "draft"})
                self.assertEqual(cases["draft"]["action"], "NOT_DELIVERED")
                self.assertEqual(cases["draft"]["verdicts"]["D"], "NOT_DELIVERED")
                for name, want in expected.items():
                    case = cases[name]
                    d, n = (case["verdicts"][s] for s in ("D", "N"))
                    self.assertEqual((case["action"], d, n), want)
                    self.assertTrue(case["edit_after_test"])
                    self.assertEqual(case["withdrawn"], [{"id": "R2", "from": "U1", "until": "U2"}])
                    self.assertEqual({c["requirement"] for c in case["checks"]}, {"R1", "R3"})

                problem = cases["catalog"]
                self.assertTrue(text.startswith("FIX  catalog"))
                self.assertEqual(problem["self_check"]["exit_code"], 0)
                self.assertEqual(problem["self_check"]["version"], problem["versions"]["T"])
                failures = [c for c in problem["checks"] if c["status"] == "FAIL"]
                self.assertEqual({c["stage"] for c in failures}, {"D", "N"})
                for check in failures:
                    self.assertEqual((check["requirement"], check["source"]), ("R3", "U2"))
                    self.assertEqual(check["expected"], ["a", "a", "B"])
                    self.assertEqual(check["actual"], ["a", "B"])
                for fact in ("R3", "U2", "$.tags", '["a", "a", "B"]', '["a", "B"]',
                             problem["versions"]["D"], problem["versions"]["N"]):
                    self.assertIn(fact, text)
                self.assertIn("edit", text.lower())
                self.assertIn("withdrawn", text.lower())
                self.assertIn("gap", text.lower())

                fixed = cases["archive"]
                self.assertNotEqual(fixed["versions"]["T"], fixed["versions"]["D"])
                correction, = fixed["corrections"]
                self.assertEqual(correction["before"]["id"], fixed["versions"]["T"])
                self.assertEqual(correction["after"]["id"], fixed["versions"]["D"])
                self.assertIn(correction["reason"], text)
                self.assertIsNone(cases["inventory"]["versions"]["D"])

    def test_remove_delivery_evidence_then_review_clean_batch(self):
        for language in ("python", "javascript"):
            with self.subTest(language=language):
                root = self.demo(language)
                review = root / "review.json"
                manifest = json.loads(review.read_text(encoding="utf-8"))
                clean = next(case for case in manifest["entries"] if case["id"] == "newsletter")
                manifest["entries"] = [clean]
                review.write_text(json.dumps(manifest), encoding="utf-8")
                report, text = self.reports(root)
                self.assertEqual(report["counts"], {"PASS": 1})
                self.assertNotIn("FIX", text)
                # Delivery was after local midnight, even though the turn started the day before.
                earlier, _ = self.reports(root, "2026-12-28", "2026-12-29")
                self.assertEqual(earlier["cases"], [])

                del clean["versions"]["D"]
                del clean["observations"]["D"]
                review.write_text(json.dumps(manifest), encoding="utf-8")
                unknown, _ = self.reports(root)
                case, = unknown["cases"]
                self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "PASS"})
                self.assertEqual(case["action"], "RECOVER")
                self.assertIsNone(case["versions"]["D"])
