"""Check jointly possible field counts without assuming every gap yields UNKNOWN."""
from itertools import product
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from test_command import ROOT


DRIVER = ROOT / "tools/wsl_trial.py"
trial = runpy.run_path(str(DRIVER))
validate = trial["validate"]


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

    def test_one_unchecked_n_cannot_explain_a_missing_d(self):
        # Use a real installed aggregate on the installed gate. --check reads
        # only this sanitized document, never the histories which produced it.
        command = [sys.executable, "-I", "-B", DRIVER]
        flags = ["--installed"] if os.getenv("STILLONPAR_BIN") else []
        original = json.loads(subprocess.check_output([*command, *flags], timeout=45))
        reasons = dict.fromkeys(original["missing_reasons"], 0)
        one = dict(original, mode="selected", deliveries=1, available_actions=1,
                   mapping_corrections=0, missing_D=1, missing_N=0,
                   missing_reasons=dict(reasons, declared_unknown=1),
                   missing_version_fraction=0.5, missing_observations=1,
                   missing_observation_fraction=1.0, unchecked_verdicts=1)
        both = dict(one, missing_N=1, missing_version_fraction=1.0,
                    missing_reasons=dict(reasons, declared_unknown=1, unmapped=1),
                    missing_observations=0, missing_observation_fraction=None, unchecked_verdicts=0)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "local-only.json"
            for row, unknown, valid in ((one, 0, False), (one, 1, True),
                                        (both, 1, False), (both, 2, True), (both, 0, True)):
                with self.subTest(missing_n=row["missing_N"], unknown=unknown):
                    path.write_text(json.dumps(dict(row, unknown_verdicts=unknown)), encoding="utf-8")
                    p = subprocess.run([*command, "--check", path], cwd=tmp, timeout=15,
                                       capture_output=True, text=True)
                    self.assertEqual(p.returncode, 0 if valid else 2, p.stderr or p.stdout)
                    if valid:
                        checked = json.loads(p.stdout)
                        self.assertTrue(checked["valid"])
                        self.assertEqual(checked["validation"], "schema_only")
                    else:
                        self.assertFalse(p.stdout)
                        self.assertNotIn(path.name, p.stderr)

    def delivery_counts(self):
        """Collect single-delivery possibilities from the audit, not the validator."""
        from stillonpar.review import review

        demo = Path(self.enterContext(TemporaryDirectory())) / "example"
        subprocess.run([sys.executable, "-I", ROOT / "acceptance/demo.py", demo], check=True, timeout=45)
        seed = next(e for e in json.loads((demo / "review.json").read_bytes())["entries"]
                    if e.get("observations"))
        args = SimpleNamespace(index=[demo / "codex/index.json"], repo=demo / "repo",
                               snapshot=[], since=None, until=None, timezone="UTC")
        rule = {"id": "version", "from": seed["turns"][0]["id"], "approved": True,
                "check": "integer_equals", "value": 1, "field": "version"}
        conflict = dict(rule, id="different", value=2)
        other = dict(rule, id="other", field="extra")
        scopes = [[], [rule], [rule, dict(other, approved=False)], [rule, dict(other, check="manual")],
                  [rule, conflict], [rule, conflict, other]]
        states = ("missing", "unchecked", "broken", "matches", "differs")
        entries = {}
        for source, rules, d, n in product((seed["source"], None), scopes, states, states):
            key = f"delivery-{len(entries)}"
            entry = dict(id=key, task=key, kind="delivery", at=seed["at"], turns=seed["turns"],
                         source=source, requirements=rules, versions={}, observations={})
            for stage, state in (("D", d), ("N", n)):
                if state == "missing":
                    continue
                obs = seed["observations"][stage]
                entry["versions"][stage] = dict(kind="commit", id=obs["version"])
                if state != "unchecked":
                    output = {"broken": "{", "matches": '{"version":1,"extra":1}', "differs": "{}"}
                    entry["observations"][stage] = dict(obs, output_json=output[state])
            entries[key] = entry
        data = dict(format="review-1", entries=list(entries.values()))
        report = review(args, data)
        self.assertEqual(len(report["cases"]), len(entries))
        validate(dict(self.report, **trial["coverage"](report, data)))
        outcomes = set()
        for row in report["cases"]:
            totals = trial["coverage"]({"cases": [row]}, {"entries": [entries[row["id"]]]})
            validate(dict(self.report, **totals))
            outcomes.add(tuple(totals[k] for k in self.axes))
        return outcomes

    axes = ("missing_D", "missing_N", "unconfirmed_deliveries", "missing_observations",
            "unknown_verdicts", "unchecked_verdicts")

    def aggregate(self, n, counts):
        d, now, _, absent, _, _ = counts
        missing = d + now
        exact = 2 * n - missing
        reasons = dict.fromkeys(self.report["missing_reasons"], 0)
        return dict(self.report, deliveries=n, available_actions=n, mapping_corrections=0,
                    missing_reasons=dict(reasons, unmapped=missing),
                    missing_version_fraction=missing / (2 * n) if n else None,
                    missing_observation_fraction=absent / exact if exact else None,
                    **dict(zip(self.axes, counts)))

    def test_joint_counts_match_combinations_of_real_audit_rows(self):
        # Add independently generated rows. Project away the two fields
        # not reported by field-1, so any possible completion must pass.
        singles = self.delivery_counts()
        possible = {(0,) * len(self.axes)}
        legacy_keys = (trial["HISTORY"] | trial["AUDIT"] | set(trial["MEASURES"]) |
                       {"mode", "wsl_detected", "seconds_saved", "missing_version_fraction"})
        for n in range(4):
            if n:
                possible = {tuple(a + b for a, b in zip(left, right))
                            for left in possible for right in singles}
            legacy = {(d, now, x, k) for d, now, _, _, x, k in possible}
            observed, old = set(), set()
            for d, now in product(range(n + 1), repeat=2):
                exact = 2 * n - d - now
                for k in range(exact + 1):
                    for x in range(2 * n - k + 1):
                        for u, missing in product(range(n + 1), range(k, exact + 1)):
                            counts = d, now, u, missing, x, k
                            record = self.aggregate(n, counts)
                            try:
                                validate(record)
                            except ValueError:
                                continue
                            observed.add(counts)
                        projected = self.aggregate(n, (d, now, 0, k, x, k))
                        try:
                            validate(dict(format=trial["LEGACY"], **{i: projected[i] for i in legacy_keys}))
                        except ValueError:
                            continue
                        old.add((d, now, x, k))
            with self.subTest(deliveries=n, schema="field-2"):
                self.assertEqual(observed, possible)
            with self.subTest(deliveries=n, schema="field-1"):
                self.assertEqual(old, legacy)
