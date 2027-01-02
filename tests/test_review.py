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

    def test_placeholder_observation_provenance_is_a_gap_for_that_stage(self):
        for field in ("checker", "environment"):
            evidence = self.good["observations"]["D"]
            original = evidence[field]
            for value in ("N/A", "unknown", "未采集", "not-reported", "TBD", "\u2800",
                          "not_run", "NOT TESTED", "not-performed", "未运行", "未检查", "未知，待定"):
                with self.subTest(field=field, value=value):
                    evidence[field] = value
                    case, = self.run_review(self.good)["cases"]
                    self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "PASS"})
                    self.assertEqual(case["action"], "RECOVER")
                    self.assertNotIn("D", case["observations"])
                    self.assertTrue(any("D missing checker or environment" in gap for gap in case["gaps"]))
            evidence[field] = original
        case, = self.run_review(self.good)["cases"]
        self.assertEqual(case["action"], "PASS")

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
        for damage in ("empty", "item", "turn", "request", "block", "page"):
            page = json.loads(original)
            turn = page["data"][0]
            item = turn["items"][0]
            if damage == "empty":
                item["content"] = []
            elif damage == "item":
                item["truncated"] = True
            elif damage == "page":
                page["truncated"] = True
            elif damage == "block":
                item["content"][0]["truncated"] = True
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
        # With no source reply, an undated withdrawal in the same coarse
        # second as D has no established ordering against that declaration.
        tied, = self.run_review(self.good)["cases"]
        self.assertEqual(tied["verdicts"], {"D": "UNKNOWN", "N": "UNKNOWN"})
        self.assertEqual(tied["pending"], ["R2"])
        self.good["at"] = "2026-12-29T00:01:11+08:00"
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

    def test_crossing_turn_does_not_supply_future_evidence(self):
        path = self.cwd / "codex/page-1.json"
        original = path.read_text()
        self.addCleanup(path.write_text, original)
        self.good["at"] = "2026-12-28T23:59:45+08:00"  # five seconds into the turn
        for condition in ("undated", "future", "unknown_end", "reversed"):
            page = json.loads(original)
            turn = page["data"][0]
            if condition == "future":
                for i, item in enumerate(turn["items"]):
                    start = turn["startedAt"] + 10 + i * 3
                    item.update(startedAt=start, completedAt=start + 1)
            elif condition == "unknown_end":
                turn.pop("completedAt")
            elif condition == "reversed":
                turn["completedAt"] = turn["startedAt"] - 1
            path.write_text(json.dumps(page))
            with self.subTest(condition=condition):
                case, = self.run_review(self.good)["cases"]
                if condition == "future":
                    # This withdrawal can be placed strictly after D. The
                    # new demand at the same turn remains unavailable.
                    self.assertEqual(case["active"], ["R1", "R2"])
                    self.assertEqual(case["pending"], ["R3"])
                else:
                    self.assertEqual(case["pending"], ["R2", "R3"])
                self.assertEqual(case["withdrawn"], [])
                self.assertIsNone(case["self_check"])
                self.assertFalse(case["edit_after_command"])
                self.assertEqual(case["verdicts"]["D"], "UNKNOWN")
                self.assertTrue(case["gaps"])

    def test_explicit_item_bounds_keep_an_earlier_check_but_not_a_later_edit(self):
        path = self.cwd / "codex/page-1.json"
        original = path.read_text()
        self.addCleanup(path.write_text, original)
        page = json.loads(original)
        turn = page["data"][0]
        self.good["at"] = "2026-12-28T23:59:45+08:00"
        for offset, item in zip((1, 5, 6, 7), turn["items"]):
            item["completedAt"] = turn["startedAt"] + offset
        path.write_text(json.dumps(page))
        # The recorded completion second begins at the declaration, but it
        # can extend past it. Retain the command only at a proven boundary.
        ambiguous, = self.run_review(self.good)["cases"]
        self.assertIsNone(ambiguous["self_check"])
        self.assertIn("test command missing or ambiguous", ambiguous["gaps"])
        turn["items"][1]["completedAtMs"] = turn["items"][1]["completedAt"] * 1000
        path.write_text(json.dumps(page))
        case, = self.run_review(self.good)["cases"]
        self.assertEqual(case["active"], ["R1", "R3"])
        self.assertEqual(case["self_check"]["exit_code"], 0)
        self.assertFalse(case["edit_after_test"])
        self.assertFalse(case["edit_after_command"])
        self.assertTrue(case["gaps"])
        turn["items"][1].pop("completedAtMs")
        turn["items"][1]["completedAt"] += 1
        path.write_text(json.dumps(page))
        case, = self.run_review(self.good)["cases"]
        self.assertIsNone(case["self_check"])

    def test_empty_source_cannot_bind_a_delivery_even_with_prior_instructions(self):
        path = self.cwd / "codex/page-1.json"
        original = path.read_text()
        self.addCleanup(path.write_text, original)
        page = json.loads(original)
        page["data"][0]["items"] = []
        path.write_text(json.dumps(page))
        self.good["requirements"] = self.good["requirements"][:1]
        case, = self.run_review(self.good)["cases"]
        self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "PASS"})
        self.assertIn("delivery source", " ".join(case["gaps"]))

    def test_only_a_visible_response_can_anchor_a_declared_handoff(self):
        path = self.cwd / "codex/page-1.json"
        original = path.read_text()
        self.addCleanup(path.write_text, original)
        for damage in ("future", "truncated", "commentary", "absent"):
            page = json.loads(original)
            turn = page["data"][0]
            answer = turn["items"][-1]
            if damage == "absent":
                turn["items"].pop()
            elif damage == "future":
                for item in turn["items"][:-1]:
                    item["completedAt"] = turn["completedAt"]
                turn["completedAt"] += 1
                answer["completedAt"] = turn["completedAt"]
            elif damage == "truncated":
                answer["truncated"] = True
            else:
                answer["phase"] = "commentary"
            path.write_text(json.dumps(page))
            with self.subTest(damage=damage):
                # A truncated response can still place the withdrawal by
                # local item order. Missing and later replies cannot.
                original_case, = self.run_review(self.good)["cases"]
                self.assertEqual(original_case["verdicts"], {
                    "D": "UNKNOWN", "N": "PASS" if damage == "truncated" else "UNKNOWN"})
                # In the future-reply case the new requirement also has an
                # explicit coarse completion spanning D, with no local witness.
                pending = {"truncated": [], "future": ["R2", "R3"]}.get(damage, ["R2"])
                self.assertEqual(original_case["pending"], pending)
                # Keep the independent positive N control with the withdrawal
                # dated unambiguously before D in all four missing-reply cases.
                turn["items"][0]["completedAt"] = turn["startedAt"] + 1
                path.write_text(json.dumps(page))
                case, = self.run_review(self.good)["cases"]
                self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "PASS"})
                self.assertIn("delivery source", " ".join(case["gaps"]))
