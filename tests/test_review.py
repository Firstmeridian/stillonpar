"""Evidence boundaries not covered by the happy-path demo."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_command import ROOT, invoke


class EvidenceBoundaries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.cwd = Path(tmp.name) / "audit"
        subprocess.run([sys.executable, ROOT / "acceptance/demo.py", cls.cwd], check=True)
        cls.base = (cls.cwd / "review.json").read_text()

    def setUp(self):
        self.good = next(e for e in json.loads(self.base)["entries"] if e["id"] == "newsletter")

    def run_review(self, *entries):
        (self.cwd / "selected.json").write_text(json.dumps({"format": "review-1", "entries": entries}))
        p = invoke(self.cwd, "audit", "--input", "selected.json", "--repo", "repo",
                   "--index", "codex/index.json", "--format", "json")
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_missing_approval_retains_valid_checks(self):
        for approval in (False, None, 1):
            self.good["requirements"][-1]["approved"] = approval
            case, = self.run_review(self.good)["cases"]
            self.assertEqual(case["action"], "RECOVER")
            self.assertIn("R3", case["pending"])
            self.assertTrue(any(c["status"] == "PASS" and c["requirement"] == "R1"
                                for c in case["checks"]))

    def test_never_migrate_a_result_to_a_new_version(self):
        self.good["corrections"] = [dict(stage="D", ref=self.good["versions"]["T"],
                                         at="2026-12-30T23:00:00Z", reason="test only")]
        case, = self.run_review(self.good)["cases"]
        self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "PASS"})
        self.assertIn("mismatch", " ".join(case["gaps"]))

    def test_valid_version_without_a_check_is_unchecked(self):
        self.good["observations"].pop("N")
        case, = self.run_review(self.good)["cases"]
        self.assertEqual(case["verdicts"]["N"], "UNCHECKED")
        self.assertEqual(case["action"], "RECOVER")

    def test_unresolved_source_is_not_a_clean_pass(self):
        self.good["turns"][0]["turn"] = "missing"
        case, = self.run_review(self.good)["cases"]
        self.assertEqual(case["action"], "RECOVER")
        self.assertIn("R1", case["pending"])

    def test_cancel_and_candidate_are_not_failures(self):
        result = self.run_review(dict(self.good, kind="cancelled"),
                                 dict(self.good, kind="candidate", id="maybe"))
        self.assertEqual(result["counts"], {"NOT_DELIVERED": 1})
        self.assertEqual(result["deliveries"], 0)
        self.assertEqual(result["cases"][0]["kind"], "cancelled")
        self.assertEqual(result["candidates"][0]["id"], "maybe")

    def test_no_verdict_from_incomplete_user_evidence(self):
        path = self.cwd / "codex/page-1.json"
        original = path.read_text()
        self.addCleanup(path.write_text, original)
        for damage in ("empty", "item", "turn", "request"):
            page = json.loads(original)
            turn = page["data"][0]
            item = turn["items"][0]
            if damage == "empty":
                item["content"] = []
            elif damage == "item":
                item["truncated"] = True
            elif damage == "request":
                item["content"][0]["text"] = "   "
            else:
                turn["truncated"] = True
            path.write_text(json.dumps(page))
            with self.subTest(damage=damage):
                case, = self.run_review(self.good)["cases"]
                self.assertEqual(case["pending"], ["R2", "R3"])
                self.assertEqual(case["active"], ["R1"])
                self.assertEqual(case["action"], "RECOVER")

    def test_instructions_after_delivery_cannot_rewrite_history(self):
        self.good["at"] = "2026-12-28T00:00:00+08:00"
        case, = self.run_review(self.good)["cases"]
        self.assertEqual(case["action"], "RECOVER")
        self.assertEqual(case["active"], [])
        self.assertNotIn("PASS", case["verdicts"].values())
        self.assertIsNone(case["self_check"])

    def test_absent_declaration_source_preserves_the_current_check(self):
        self.good.pop("source")
        case, = self.run_review(self.good)["cases"]
        self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "PASS"})
        self.assertFalse(any(c["stage"] == "D" and c["status"] == "PASS" for c in case["checks"]))

    def test_unavailable_original_ref_retained_when_corrected(self):
        previous = "f" * 40
        replacement = self.good["versions"]["D"]
        self.good["versions"]["D"] = {"kind": "commit", "id": previous}
        self.good["corrections"] = [dict(stage="D", ref=replacement,
                                         at="2026-12-30T23:00:00Z", reason="hand checked")]
        case, = self.run_review(self.good)["cases"]
        before = case["corrections"][0]["before"]
        self.assertIsNone(before["id"])
        self.assertEqual(before["supplied"]["id"], previous)
        self.assertEqual(case["action"], "PASS")
