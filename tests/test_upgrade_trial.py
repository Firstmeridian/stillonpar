"""Check the upgrade verifier without any project history or build tooling."""
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

SCRIPT = Path(__file__).resolve().parents[1] / "tools/upgrade_trial.py"
PANEL_ADDITIONS = {
    "version_gap": None,
    "coverage": {role: {"basis": "complete", "total_pairs": 2, "checked_pairs": 2}
                 for role in ("G1A", "G1B", "G2", "G3", "G3-check")},
    "followup": {"stage": "recorded", "reason": None, "candidate_count": 2, "independent_count": 0},
}


class UpgradeTests(unittest.TestCase):
    def test_rc2_merge_is_pinned_alongside_both_dev_builds_and_rc1(self):
        tool = runpy.run_path(str(SCRIPT))
        ref = "2207f08693554f1297b8aa446c8047422c365ae9"
        self.assertIn(ref, tool["BASES"])
        self.assertEqual(tool["BASES"][ref], (
            "731c614048b8fa4a44a60cc9ba5ecc0f020970bc0784b7a65a5735baf58ef6e5", "0.1.0rc2", "UNKNOWN"))
        self.assertCountEqual([version for _, version, _ in tool["BASES"].values()],
                              ["0.1.0.dev0", "0.1.0.dev0", "0.1.0rc1", "0.1.0rc2"])

        def missing(*args):
            for item in (ref, "acceptance/demo.py", "acceptance/synthetic", "acceptance/panel_demo.py",
                         "acceptance/panel_case.json", "--no-replace-objects", "protocol.allow=never"):
                self.assertIn(item, args)
            raise subprocess.CalledProcessError(1, args)

        with self.assertRaisesRegex(RuntimeError, ref):
            tool["archive"](missing, ref)

    def test_clean_and_upgraded_package_must_equal_source_even_if_version_matches(self):
        check = runpy.run_path(str(SCRIPT))["check_package"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {"src/stillonpar/main.py": b"code", "src/stillonpar/skill/SKILL.md": b"bundle",
                     "LICENSE": b"license"}
            (root / "main.py").write_bytes(b"code")
            (root / "skill").mkdir()
            (root / "skill/SKILL.md").write_bytes(b"bundle")
            (root / "__pycache__").mkdir()
            (root / "__pycache__/main.pyc").write_bytes(b"cache")
            check(root, files)
            for name, data in (("main.py", b"stale"), ("skill/SKILL.md", b"stale"),
                               ("skill/SKILL.md", None), ("old.py", b"obsolete")):
                path = root / name
                original = path.read_bytes() if path.exists() else None
                if data is None:
                    path.unlink()
                else:
                    path.write_bytes(data)
                with self.subTest(name=name, data=data), self.assertRaises(RuntimeError):
                    check(root, files)
                if original is None:
                    path.unlink()
                else:
                    path.write_bytes(original)

    def test_all_four_deliveries_need_the_new_withdrawal_evidence(self):
        check = runpy.run_path(str(SCRIPT))["check_cutoff"]
        withdrawal = {"id": "R2", "from": "U1", "until": "U2", "at_delivery": "before",
                      "relative_to_response": "before", "status": "withdrawn"}
        cases = [{"action": a, "withdrawal_cutoff": "declaration-1",
                  "withdrawal_evidence": [withdrawal]}
                 for a in ("FIX", "RECOVER", "NOT_REPRODUCED", "PASS")]
        cases.insert(2, {"action": "NOT_DELIVERED"})
        check(cases)
        for position, case in enumerate(cases):
            damaged = deepcopy(cases)
            if case["action"] == "NOT_DELIVERED":
                damaged[position]["withdrawal_evidence"] = [withdrawal]
            else:
                del damaged[position]["withdrawal_cutoff"]
            with self.subTest(position=position), self.assertRaises(RuntimeError):
                check(damaged)
        for key in withdrawal:
            damaged = deepcopy(cases)
            damaged[0]["withdrawal_evidence"][0][key] = "changed"
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                check(damaged)

    def test_rc1_archive_pins_the_synthetic_review_driver_and_case(self):
        tool = runpy.run_path(str(SCRIPT))
        ref = "710559d1d062e3983bea31c3d11fc9ebc805b84d"
        self.assertIn(ref, tool["BASES"])

        def missing(*args):
            for item in (ref, "acceptance/panel_demo.py", "acceptance/panel_case.json",
                         "--no-replace-objects", "protocol.allow=never"):
                self.assertIn(item, args)
            raise subprocess.CalledProcessError(1, args)

        with self.assertRaisesRegex(RuntimeError, ref):
            tool["archive"](missing, ref)

    def test_regrading_must_preserve_the_receipt_first_attempt_retry_and_old_grades(self):
        check = runpy.run_path(str(SCRIPT))["check_probe"]
        grades = ["checks-3", "checks-1", "checks-2"]
        attempts = [{"trial": key, "attempt": n, "grader": "checks-3", "elapsed_ms": 100,
                     "turns": [{"status": "UNKNOWN" if n == 1 else "PASS"},
                               {"status": "PASS", "checked": 8, "failed": 0}],
                     "evaluated_with": "checks-3", "available": grades, "outcome": "PASS"}
                    for n, key in enumerate(("first", "retry"), 1)]
        old = {"baseline": {"receipt": "frozen", "frozen": True, "attempts": attempts}}
        for grader in grades:
            old[grader] = {"frozen": True, "first": {"PASS": 1}, "additional": {"PASS": 1},
                           "attempts": [dict(a, evaluated_with=grader) for a in attempts]}
        current = deepcopy(old)
        new_grades = ["checks-4", "checks-5", "checks-6", "checks-7", "checks-8", "checks-9"]
        for report in current.values():
            for attempt in report["attempts"]:
                attempt["available"] = grades + new_grades
        for grader in new_grades:
            current[grader] = {
                "frozen": True, "first": {"UNKNOWN": 1}, "additional": {"PASS": 1},
                "attempts": [dict(a, outcome=outcome, evaluated_with=grader)
                             for a, outcome in zip(current["baseline"]["attempts"], ("UNKNOWN", "PASS"))]}
            current[grader]["attempts"][0]["gap"] = "missing or unassessable initial response"
        # Each report comes from a separate CLI response, so mutations must not alias other reports.
        current = json.loads(json.dumps(current))
        check(old, current)
        damaged = deepcopy(current)
        damaged["baseline"]["receipt"] = "replaced"
        damaged["checks-1"]["attempts"].pop()
        damaged["checks-2"]["attempts"].reverse()
        damaged["checks-3"]["attempts"][0]["outcome"] = "FAIL"
        damaged["checks-4"]["first"] = {"PASS": 1}
        damaged["checks-5"]["attempts"][0]["turns"][0]["status"] = "PASS"
        damaged["checks-6"]["attempts"][1]["turns"][1]["status"] = "UNKNOWN"
        damaged["checks-7"]["additional"] = {"FAIL": 1}
        damaged["checks-8"]["attempts"][1]["turns"][0]["status"] = "FAIL"
        damaged["checks-9"]["attempts"][1]["turns"][1]["status"] = "UNKNOWN"
        for key, report in damaged.items():
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                check(old, {**current, key: report})
        for grader in new_grades:
            missing = deepcopy(current)
            missing[grader]["attempts"][0]["turns"].pop()
            with self.subTest(grader=grader), self.assertRaises(RuntimeError):
                check(old, missing)
            for field in ("available", "elapsed_ms", "gap"):
                missing = deepcopy(current)
                del missing[grader]["attempts"][0][field]
                with self.subTest(grader=grader, field=field), self.assertRaises(RuntimeError):
                    check(old, missing)
            missing = deepcopy(current)
            missing[grader]["attempts"][1]["turns"][1]["checked"] = 7
            with self.subTest(grader=grader, checked=7), self.assertRaises(RuntimeError):
                check(old, missing)

    def test_frozen_rc2_decline_cannot_become_a_prospective_result(self):
        check = runpy.run_path(str(SCRIPT))["check_comparison"]
        receipts = {f"b{i}": {"receipt": f"digest-{i}", "at": "2026-12-01T12:00:00Z", "sequence": 17 + i}
                    for i in range(8)}
        signal = {"task": "P01", "role": "worker", "dimension": "change",
                  "status": "RECHECK_DECLINE", "eligible": True, "sign_p": 0.0078125,
                  "matched": 8, "excluded": 0, "changes": {"PASS_TO_FAIL": 8},
                  "discordant": 8, "baseline_frozen": True}
        pairs = [{"baseline": key, "current": "c" + key[1:], "change": "PASS_TO_FAIL",
                  "before": {"trial": key, "outcome": "PASS"}, "after": {"outcome": "FAIL"}}
                 for key in receipts]
        old = {"comparison": "matched-8", "signals": [signal], "pairs": pairs, "gaps": [], "limits": "old"}
        gaps = ["baseline frozen after current observation or collection",
                "no registered plan selected, exploratory analysis only"]
        new = {**old, "comparison": "matched-9", "design": "retrospective", "freeze_order": "after_current",
               "baseline_receipts": receipts, "plan_receipt": None, "registration": None, "limits": "new",
               "signals": [dict(signal, status="INSUFFICIENT", eligible=False, planned=False,
                                alpha=None, sign_p=None, net_change_pp=-100.0)],
               "gaps": gaps, "chronology_gaps": gaps}
        check(old, new, receipts)
        for key, value in (("comparison", "matched-8"), ("design", "prospective"), ("registration", {}),
                           ("freeze_order", "before_current"), ("plan_receipt", "late"), ("chronology_gaps", []),
                           ("baseline_receipts", {}), ("pairs", pairs[:-1]), ("gaps", [])):
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                check(old, {**new, key: value}, receipts)
        for key, value in (("eligible", True), ("sign_p", signal["sign_p"]), ("planned", True),
                           ("alpha", 0.05), ("net_change_pp", 0), ("status", "RECHECK_DECLINE"),
                           ("matched", 7), ("changes", {"PASS_TO_FAIL": 7}), ("baseline_frozen", 1)):
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                check(old, {**new, "signals": [{**new["signals"][0], key: value}]}, receipts)
        for key in ("receipt", "at", "sequence"):
            damaged = deepcopy(new)
            del damaged["baseline_receipts"]["b7"][key]
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                check(old, damaged, receipts)
        with self.assertRaises(RuntimeError):
            check({**old, "signals": [dict(signal, eligible=False)]}, new, receipts)
        for limits in (True, {}, "", old["limits"]):
            with self.subTest(limits=limits), self.assertRaises(RuntimeError):
                check(old, {**new, "limits": limits}, receipts)
        invented = deepcopy(new)
        invented["pairs"][0]["before_receipts"] = {"start": {"receipt": "backfilled"}}
        with self.assertRaises(RuntimeError):
            check(old, invented, receipts)

    def test_a_freeze_is_never_a_plan_receipt_even_when_sealing(self):
        check = runpy.run_path(str(SCRIPT))["reject_freeze_as_plan"]
        receipt = "sha256:" + "c" * 64

        def run(*args, **options):
            self.assertEqual(args[args.index("--plan") + 1], receipt)
            self.assertIn("--seal", args)
            self.assertEqual(args[args.index("--store") + 1], "ledger")
            if status:
                raise subprocess.CalledProcessError(status, args, stderr=message)
            return b'{"design":"prospective"}'

        message = b"no matching registered plan receipt in this store"
        status = 2
        check(run, "cli", "ledger", receipt)
        for status, message in ((0, b""), (1, message), (2, b"missing ledger")):
            with self.subTest(status=status), self.assertRaises(RuntimeError):
                check(run, "cli", "ledger", receipt)

    def test_panel_replay_regrades_without_migrating_or_replacing_evidence(self):
        check = runpy.run_path(str(SCRIPT))["check_panel"]
        old = {"protocol": 2, "events": [{"digest": "old"}], "notes": [{"digest": "appeal"}],
               "reliability": {"grader": "panel-accuracy-2", "issues": 1}}
        current = {**old, **PANEL_ADDITIONS, "reliability": {"grader": "panel-accuracy-3", "issues": 1}}
        check(old, current)
        for change in ({"protocol": 3}, {"events": [{"digest": "new"}]}, {"notes": []},
                       {"reliability": old["reliability"]},
                       {"reliability": dict(current["reliability"], issues=0)}):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                check(old, {**current, **change})

    def test_rc2_panel_replay_keeps_all_fields_and_checks_new_coverage_and_followup(self):
        check = runpy.run_path(str(SCRIPT))["check_panel"]
        old = {"protocol": 6, "events": [{"digest": "rc2"}], "notes": [{"digest": "appeal"}],
               "reliability": {"grader": "panel-accuracy-3", "issues": 1}, "version_gap": None}
        current = {**old, **PANEL_ADDITIONS}
        check(old, current)
        for change in ({"protocol": 2}, {"events": []}, {"reliability": {"grader": "panel-accuracy-4"}},
                       {"coverage": {}}, {"followup": {}}, {"version_gap": "unknown"}):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                check(old, {**current, **change})
        for role in current["coverage"]:
            damaged = deepcopy(current)
            damaged["coverage"][role]["checked_pairs"] = 1
            with self.subTest(role=role), self.assertRaises(RuntimeError):
                check(old, damaged)
        for key in current["followup"]:
            damaged = deepcopy(current)
            del damaged["followup"][key]
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                check(old, damaged)

    def test_different_installed_skill_must_be_refused_and_left_intact(self):
        install = runpy.run_path(str(SCRIPT))["install_skill"]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            target = root / "stillonpar"
            target.mkdir()
            original = {"SKILL.md": b"one", "SKILL_ZH.md": b"two"}
            candidate = {**original, "SKILL.md": b"updated"}
            for name, data in original.items():
                (target / name).write_bytes(data)

            def run(*args, **options):
                if "--confirm" not in args:
                    return json.dumps({"status": "preview", "id": "new", "directory": str(target),
                                       "files": {k: v.decode() for k, v in candidate.items()}})
                self.assertEqual(args[-1], "new")
                if action == "overwrite":
                    (target / "SKILL.md").write_bytes(candidate["SKILL.md"])
                if action == "accept":
                    return '{"status": "installed"}'
                raise subprocess.CalledProcessError(2, args, stderr=b"existing skill differs")

            action = "refuse"
            install(run, "cli", root, candidate, original)
            for action in ("accept", "overwrite"):
                with self.subTest(action=action), self.assertRaises(RuntimeError):
                    install(run, "cli", root, candidate, original)

    def test_legacy_json_allows_new_keys_but_preserves_existing_values_and_types(self):
        compare = runpy.run_path(str(SCRIPT))["compare"]
        old = {"cases": [{"exit": 1}, {"reason": None}]}
        compare(old, {"cases": [{"exit": 1, "complete": True}, {"reason": None}]})
        for rows in ([{"exit": True}, {"reason": None}], [{"exit": 1}, {}],
                     list(reversed(old["cases"])), old["cases"][:1]):
            with self.subTest(rows=rows), self.assertRaises(RuntimeError):
                compare(old, {"cases": rows})

    def test_incomplete_or_changed_archive_is_rejected_before_building(self):
        tool = runpy.run_path(str(SCRIPT))
        raw = io.BytesIO()
        with zipfile.ZipFile(raw, "w") as package:
            package.writestr("LICENSE", b"changed")
        for ref in tool["BASES"]:
            with self.subTest(ref=ref), self.assertRaisesRegex(RuntimeError, "Unexpected archive"):
                tool["archive"](lambda *args: raw.getvalue(), ref)

    def test_refuses_revision_argument_and_reports_missing_history(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "tools").mkdir()
            script = shutil.copyfile(SCRIPT, root / "tools/upgrade_trial.py")
            env = {"HOME": folder, "PATH": os.defpath, "LC_ALL": "C.UTF-8",
                   "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
            # Avoid finding the real project if the system temp root is in its checkout.
            subprocess.run(["git", "init", "-q", "--template="], cwd=root, env=env, check=True)
            for args, message in [(("HEAD",), "unrecognized arguments"), ((), "f75057c")]:
                with self.subTest(args=args):
                    result = subprocess.run([sys.executable, "-I", script, *args], cwd=root,
                                            env=env, capture_output=True, text=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(message, result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
