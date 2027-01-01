"""Check jointly possible field counts without assuming every gap yields UNKNOWN."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from test_command import ROOT


DRIVER = ROOT / "tools/wsl_trial.py"
validate = runpy.run_path(str(DRIVER))["validate"]


class AggregateCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = subprocess.check_output([sys.executable, "-I", "-B", DRIVER], timeout=45)
        cls.report = dict(json.loads(source), mode="selected")

    def test_unconfirmed_delivery_and_unchecked_verdict_need_distinct_slots(self):
        # One missing D can explain one unconfirmed delivery. An exact but
        # unconfirmed D has no attributable check and can never be UNCHECKED.
        data = dict(self.report, missing_observations=1, missing_observation_fraction=1 / 7,
                    unconfirmed_deliveries=1, unchecked_verdicts=1)
        validate(data)
        validate(dict(data, unconfirmed_deliveries=2, unchecked_verdicts=0, unknown_verdicts=2))
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "private-aggregate.json"
            path.write_text(json.dumps(dict(data, unconfirmed_deliveries=2)), encoding="utf-8")
            result = subprocess.run([sys.executable, "-I", "-B", DRIVER, "--check", path],
                                    cwd=tmp, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertFalse(result.stdout)
        self.assertNotIn(path.name, result.stderr)

    def test_no_deliveries_allow_unfinished_actions_but_no_delivery_evidence(self):
        data = dict(self.report, deliveries=0, available_actions=1, mapping_corrections=0,
                    unknown_verdicts=0, missing_D=0, missing_reasons=dict.fromkeys(self.report["missing_reasons"], 0),
                    missing_version_fraction=None, missing_observation_fraction=None)
        validate(data)
        for field in ("mapping_corrections", "pending_clauses"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate(dict(data, **{field: 1}))

    def test_empty_history_cannot_confirm_deliveries_or_support_clauses(self):
        data = dict(self.report, turns=0, sessions=0, unconfirmed_deliveries=4,
                    missing_observations=3, missing_observation_fraction=3 / 7, unknown_verdicts=8)
        validate(data)
        for change in (dict(unconfirmed_deliveries=3), dict(unknown_verdicts=7)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate(dict(data, **change))

    def test_legacy_unchecked_verdicts_also_require_exact_versions(self):
        legacy = dict(format="stillonpar-field-1", mode="selected", wsl_detected=False, turns=1,
                      incomplete_turns=0, sessions=1, history_gaps=0, deliveries=1, available_actions=1,
                      missing_D=1, missing_N=0, missing_version_fraction=0.5, unknown_verdicts=1,
                      unchecked_verdicts=1, mapping_corrections=0, processing_ms=10, manual_steps=None,
                      preparation_seconds=None, correction_seconds=None, corrections=None, review_seconds=None,
                      manual_total_seconds=None, reviewed_actions=None, useful_actions=None, false_alarms=None,
                      seconds_saved=None)
        validate(legacy)
        with self.assertRaises(ValueError):
            validate(dict(legacy, unchecked_verdicts=2, unknown_verdicts=0))
        # With no source turns even an exact D is unconfirmed. Only N can
        # be unchecked, and only when its version is available.
        empty = dict(legacy, turns=0, sessions=0)
        validate(empty)
        with self.assertRaises(ValueError):
            validate(dict(empty, missing_D=0, missing_N=1))
