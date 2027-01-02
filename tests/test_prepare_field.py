"""Aggregate field returns have a closed vocabulary and explicit provenance limits."""
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest

from test_command import ROOT
from test_prepare import read, write


class FieldTrial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.base = Path(tmp.name)
        cls.demo = cls.base / "private-marker"
        subprocess.run([sys.executable, "-I", ROOT / "acceptance/demo.py", cls.demo], check=True)
        data = read(cls.demo / "review.json")
        for entry in data["entries"]:
            entry["task"] = "private-marker"
            if entry["id"] == "inventory":
                entry["versions"]["D"]["reason"] = "private-marker"
            if entry["id"] == "archive":
                entry["corrections"][0]["reason"] = "private-marker"
                entry["observations"].pop("N")
            if entry["id"] == "newsletter":
                entry["source"] = None
        write(cls.demo / "review.json", data)
        cls.selected = ["--index", cls.demo / "codex/index.json", "--repo", cls.demo / "repo",
                        "--input", cls.demo / "review.json"]

    def trial(self, *args, error=False, executable=sys.executable):
        proc = subprocess.run([executable, "-I", ROOT / "tools/wsl_trial.py", *args],
                              cwd=self.base, timeout=45, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2 if error else 0, proc.stderr or proc.stdout)
        for private in ("Traceback", "private-marker", "newsletter", "catalog", "archive", str(self.base)):
            self.assertNotIn(private, proc.stdout + proc.stderr)
        if error:
            self.assertEqual(proc.stdout, "")
            return proc.stderr
        return json.loads(proc.stdout)

    def test_preview_does_not_open_the_files_or_claim_a_run(self):
        result = self.trial("--preview", "--index", "private-marker.jsonl", "--repo", "missing",
                            "--input", "unavailable", "--installed", "--require-wsl")
        self.assertEqual(result["mode"], "preview")
        self.assertEqual(result["inputs"], "selected")
        self.assertEqual(result["runtime"], "installed")
        self.assertEqual(result["indexes"], 1)
        self.assertTrue(result["audit"])
        self.assertNotIn("turns", result)
        self.assertEqual(self.trial("--preview")["inputs"], "synthetic")
        wsl = sys.platform == "linux" and "microsoft" in platform.release().lower()
        if wsl:
            self.assertTrue(self.trial("--require-wsl")["wsl_detected"])
        else:
            self.trial("--require-wsl", error=True)

    def test_blank_options_cannot_select_the_working_directory_or_default_scope(self):
        for option in ("--index", "--repo", "--input", "--snapshot", "--since", "--until", "--timezone"):
            args = list(self.selected)
            if option in args:
                start = args.index(option)
                del args[start:start + 2]
            for blank in ((option, ""), (option + "=  ",)):
                with self.subTest(selection=blank):
                    self.trial("--preview", *args, *blank, error=True)

    def test_source_and_clean_venv_wheel_are_explicitly_different(self):
        source = self.trial()
        self.assertEqual(source["runtime"], "source")
        self.assertEqual(source["format"], "stillonpar-field-2")
        self.assertEqual(source["mode"], "synthetic")
        self.assertEqual(source["missing_version_fraction"], 1 / 8)
        self.assertEqual(source["missing_observation_fraction"], 0)
        self.assertIsNone(source["operator"])
        self.assertIsNone(source["independent_control"])
        empty = self.base / "empty"
        subprocess.run([sys.executable, "-I", "-m", "venv", "--without-pip", empty], check=True)
        self.trial("--installed", executable=empty / "bin/python", error=True)
        if os.environ.get("STILLONPAR_BIN"):
            from importlib.metadata import distribution
            installed = self.trial("--installed")
            self.assertEqual(installed["runtime"], "installed")
            self.assertEqual(installed["product_version"], source["product_version"])
            self.assertEqual(installed["missing_D"], source["missing_D"])
            # Exercise a modified copy without writing to the verifier's wheel.
            dist = distribution("stillonpar")
            root = Path(dist.locate_file(""))
            site, = empty.glob("lib/python*/site-packages")
            for source in (root / "stillonpar", *root.glob("stillonpar-*.dist-info")):
                shutil.copytree(source, site / source.name)
            copied = self.trial("--installed", executable=empty / "bin/python")
            self.assertEqual(copied["runtime"], "installed")
            with (site / "stillonpar/review.py").open("a", encoding="utf-8") as stream:
                stream.write("\n# locally edited\n")
            self.trial("--installed", executable=empty / "bin/python", error=True)

    def test_history_only_and_audit_windows_have_distinct_denominators(self):
        history = self.trial(*self.selected[:2])
        self.assertEqual(history["mode"], "selected")
        self.assertIsNone(history["deliveries"])
        self.assertIsNone(history["missing_reasons"])
        self.assertIsNone(history["missing_observations"])
        self.assertIsNone(history["measurement_basis"])
        args = [*self.selected, "--since", "2026-12-29", "--until", "2026-12-30"]
        empty = self.trial(*args, "--timezone", "UTC")
        self.assertEqual(empty["deliveries"], 0)
        self.assertEqual(empty["turns"], 2)
        self.assertIsNone(empty["missing_version_fraction"])
        self.assertIsNone(empty["missing_observation_fraction"])
        actual = self.trial(*args, "--timezone", "Asia/Taipei")
        self.assertEqual(actual["deliveries"], 4)
        self.assertEqual(actual["unconfirmed_deliveries"], 1)
        self.assertEqual(actual["missing_observations"], 2)
        self.assertEqual(actual["missing_observation_fraction"], 2 / 7)
        self.assertEqual(actual["missing_reasons"], {"unmapped": 0, "declared_unknown": 1,
                                                    "range": 0, "unresolved": 0})
        self.assertTrue(actual["windowed"])
        self.assertNotIn("Taipei", json.dumps(actual))
        self.assertNotIn("2026-12", json.dumps(actual))
        self.trial(*self.selected[:2], "--since", "2026-12-29", error=True)

    def test_mismatched_or_invalid_inputs_never_echo_labels(self):
        for args in (
                ("--manual-steps", "3", "--manual-steps=2"),
                ("--repo=private-marker", *self.selected),
                ("--input=private-marker", *self.selected),
                ("--operator", "private-marker"),
                ("--reviewed-actions", "0", "--manual-reviewed-actions", "8"),
                ("--manual-false-alarms", "1"),
                ("--manual-reviewed-actions", "1", "--manual-useful-actions", "1", "--manual-false-alarms", "1"),
                ("--index", self.selected[1], *self.selected[:2]),
                (*self.selected[:2], "--review-seconds", "6", "--manual-total-seconds", "2",
                 "--preparation-seconds", "3", "--independent-control"),
                ("--independent-control", "--manual-total-seconds", "3"),
                ("--preparation-seconds", "3", "--preparation-seconds", "3"),
                ("--manual-s", "3")):
            with self.subTest(option=args[0]):
                self.trial(*args, error=True)

    def test_only_independent_equal_scope_complete_reports_get_a_yield_difference(self):
        args = [*self.selected, "--operator", "human", "--independent-control",
                "--preparation-seconds", "100", "--review-seconds", "60", "--manual-total-seconds", "120",
                "--reviewed-actions", "5", "--useful-actions", "2", "--false-alarms", "1",
                "--manual-useful-actions", "3", "--manual-false-alarms", "0"]
        partial = self.trial(*args, "--manual-reviewed-actions", "4")
        self.assertIsNone(partial["useful_action_difference"])
        full = self.trial(*args, "--manual-reviewed-actions", "5")
        self.assertEqual(full["operator"], "human")
        self.assertEqual(full["measurement_basis"], "self_report")
        self.assertTrue(full["independent_control"])
        self.assertEqual(full["seconds_saved"], -40)
        self.assertEqual(full["useful_action_difference"], -1)
        self.assertEqual(full["mode"], "selected")
        self.assertIsNone(full["manual_steps"])

    def test_rejects_extras_duplicate_keys_wrong_types_and_inconsistent_aggregates(self):
        result = self.trial()
        path = self.base / "private-marker.json"
        write(path, result)
        checked = self.trial("--check", path)
        self.assertTrue(checked["valid"])
        self.assertEqual(checked["validation"], "schema_only")
        for change in (
                {"path": "private-marker"}, {"product_version": "private-marker"},
                {"missing_D": True}, {"incomplete_turns": 9}, {"missing_version_fraction": 1 / 3},
                {"missing_reasons": dict(result["missing_reasons"], note="private-marker")},
                {"missing_reasons": dict(result["missing_reasons"], unresolved=1)},
                {"operator": "private-marker"}, {"manual_steps": -1},
                {"independent_control": 1}, {"useful_action_difference": 1},
                {"reviewed_actions": 6}, {"seconds_saved": 1}, {"mode": "real-wsl"},
                {"windowed": True}, {"unchecked_verdicts": 1}, {"unconfirmed_deliveries": 2}):
            with self.subTest(field=next(iter(change))):
                write(path, dict(result, **change))
                self.trial("--check", path, error=True)
        path.write_text('{"turns":22,' + json.dumps(result)[1:])
        self.trial("--check", path, error=True)
        self.trial("--check", path, *self.selected[:2], error=True)

    def test_legacy_report_does_not_gain_installed_or_human_provenance(self):
        legacy = dict(format="stillonpar-field-1", mode="selected", wsl_detected=True, turns=2,
                      incomplete_turns=0, sessions=1, history_gaps=0, deliveries=4, available_actions=5,
                      missing_D=1, missing_N=0, missing_version_fraction=0.125, unknown_verdicts=1,
                      unchecked_verdicts=0, mapping_corrections=1, processing_ms=120, manual_steps=2,
                      preparation_seconds=4, correction_seconds=None, corrections=None, review_seconds=5,
                      manual_total_seconds=8, reviewed_actions=None, useful_actions=None, false_alarms=None,
                      seconds_saved=-1)
        path = self.base / "private-marker-legacy.json"
        write(path, legacy)
        checked = self.trial("--check", path)
        self.assertTrue(checked["valid"])
        self.assertEqual(checked["format"], legacy["format"])
        self.assertIsNone(checked["runtime"])
        self.assertIsNone(checked["operator"])
        self.assertIsNone(checked["independent_control"])
        write(path, dict(legacy, extra="private-marker"))
        self.trial("--check", path, error=True)
