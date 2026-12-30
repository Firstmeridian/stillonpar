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


class UpgradeTests(unittest.TestCase):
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
        attempts = [{"trial": key, "attempt": n, "grader": "checks-3",
                     "evaluated_with": "checks-3", "available": grades, "outcome": "PASS"}
                    for n, key in enumerate(("first", "retry"), 1)]
        old = {"baseline": {"receipt": "frozen", "frozen": True, "attempts": attempts}}
        for grader in grades:
            old[grader] = {"attempts": [dict(a, evaluated_with=grader) for a in attempts]}
        current = deepcopy(old)
        new_grades = ["checks-4", "checks-5", "checks-6", "checks-7", "checks-8", "checks-9"]
        for report in current.values():
            for attempt in report["attempts"]:
                attempt["available"] = grades + new_grades
        for grader in new_grades:
            current[grader] = {
                "frozen": True, "first": {"UNKNOWN": 1}, "additional": {"PASS": 1},
                "attempts": [dict(a, outcome=outcome, evaluated_with=grader,
                                  turns=[{"status": outcome}, {"status": "PASS"}])
                             for a, outcome in zip(current["baseline"]["attempts"], ("UNKNOWN", "PASS"))]}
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

    def test_panel_replay_regrades_without_migrating_or_replacing_evidence(self):
        check = runpy.run_path(str(SCRIPT))["check_panel"]
        old = {"protocol": 2, "events": [{"digest": "old"}], "notes": [{"digest": "appeal"}],
               "reliability": {"grader": "panel-accuracy-2", "issues": 1}}
        current = {**old, "reliability": {"grader": "panel-accuracy-3", "issues": 1}}
        check(old, current)
        for change in ({"protocol": 3}, {"events": [{"digest": "new"}]}, {"notes": []},
                       {"reliability": old["reliability"]},
                       {"reliability": dict(current["reliability"], issues=0)}):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                check(old, {**current, **change})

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
