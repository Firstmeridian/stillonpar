"""Exercise the installed CLI from outside the checkout, using no other programs."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


TRIAL = Path(__file__).resolve().parents[1] / "tools" / "rework_trial.py"


class SyntheticRework(unittest.TestCase):
    def test_registered_followup_against_version_and_event_evidence(self):
        with TemporaryDirectory() as tmp:
            result = subprocess.run([sys.executable, "-I", "-B", TRIAL], cwd=tmp, text=True,
                                    env={"PATH": "", "HOME": tmp, "TMPDIR": tmp},
                                    capture_output=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(list(Path(tmp).iterdir()), [])
        report = json.loads(result.stdout)
        self.assertEqual(report["format"], "synthetic-rework-1")
        self.assertEqual(report["basis"], "registered-ledger")
        self.assertEqual(report["assessment"], "simulated-blind")
        self.assertEqual(report["clock"], "synthetic")
        self.assertEqual(report["comparisons"], ["NO_SIGNAL", "CORROBORATED", "NO_SIGNAL", "INSUFFICIENT"])
        for cost in ("initial_minutes", "post_review_minutes", "cost_usd"):
            self.assertIsNone(report[cost])

        first, second = report["periods"]
        # Ties at the deadline and submission, plus a handoff after repeat but
        # before submission. Only the strictly later case inherits the alert.
        self.assertEqual(first["unclassifiable"], {"pending": 3})
        self.assertEqual(first["flagged"]["eligible"], 2)
        self.assertEqual(first["unflagged"]["eligible"], 3)
        self.assertEqual(first["unflagged"]["sampled"], 2)
        # Two defects. One documented correction at 14 days, one 1 us too late.
        self.assertEqual(first["flagged"]["defects"], 2)
        self.assertEqual(first["false_alerts"], 1)
        self.assertEqual(first["missed_corrections"], 2)
        self.assertAlmostEqual(first["weighted_random"], 4 / 5)
        self.assertAlmostEqual(first["extra_yield"], -3 / 10)
        # The unsampled delivery is clean. Sampling error survives even with
        # complete follow-up of all selected cases.
        self.assertEqual(first["estimated_defects"], 5)
        self.assertEqual(first["census"], dict(defects=4, corrections=3, known=5,
                                               weighted_random=0.6, extra_yield=-0.1))

        self.assertEqual(second["unclassifiable"], {"pending": 1, "insufficient": 1})
        self.assertEqual(second["flagged"]["gaps"], {"missing": 1})
        self.assertEqual(second["unflagged"]["gaps"], {"censored": 1})
        self.assertEqual(second["false_alerts"], 0)
        self.assertIsNone(second["weighted_random"])
        self.assertIsNone(second["extra_yield"])
        self.assertEqual(second["weighted_random_bounds"], [0.25, 0.75])
        self.assertEqual(second["extra_yield_bounds"], [0, 0.5])
        self.assertEqual(second["census"]["known"], 2)
        self.assertIsNone(second["census"]["extra_yield"])

    def test_unrelated_edit_and_stale_handoff_do_not_supply_evidence(self):
        trial = runpy.run_path(str(TRIAL))
        at = trial["START"]
        changed = trial["Handoff"](at, "0010", edits=((trial["DAY"], "new-feature", "0110"),))
        self.assertIsNone(trial["correction"](changed))
        case = dict(case="C", delivery="H01", version="v-H02", criterion=trial["CRITERION"], at=at.isoformat())
        with self.assertRaisesRegex(ValueError, "handoff"):
            trial["snapshot"](case)
