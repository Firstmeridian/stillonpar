"""A recent-work sample is independent of the fixed trials and the later outcomes."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from test_command import ROOT, invoke


def delivery(name, at="2026-01-05T00:00:00Z", family="F1"):
    return dict(id=name, version="v-" + name, at=at, family=family)


def frame():
    signals = [
        dict(at="2026-01-01T00:00:00Z", change="PASS_TO_FAIL",
             review_at="2026-01-01T02:00:00Z", repeat_at="2026-01-02T00:00:00Z",
             confirmed=True),
        dict(at="2026-01-05T00:00:00Z", change="STABLE_PASS"),
    ]
    return dict(format="probe-frame-1", start="2026-01-01T00:00:00Z", seed="draw-1",
                per_stratum=2, families=[dict(id="F1", task="T-v1", criterion="C-v3",
                                             role="worker", dimension="change", grader="G-1",
                                             valid_days=7, signals=signals)],
                deliveries=[delivery("d1", "2026-01-02T00:00:00Z"),
                            delivery("d2", "2026-01-03T00:00:00Z"),
                            *(delivery(f"d{i}") for i in range(3, 11))])


class Sampling(unittest.TestCase):
    def test_installed_cli_blind_private_no_clobber(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            src = ROOT / "acceptance/sampling.json"
            draw = ("probe", "sample", "--input", src, "--out", "blind", "--format", "json")
            result = invoke(root, *draw, no_tools=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            key = json.loads(result.stdout)
            target = root / "blind"
            self.assertEqual(target.stat().st_mode & 0o777, 0o600)
            saved = target.read_bytes()
            blind = json.loads(saved)
            self.assertEqual(len(blind["labels"]), 4)
            self.assertEqual(blind["receipt"], key["receipt"])
            for secret in ("flagged", "period", "family", "change", "seed", "2026-",
                           *(case["delivery"] for case in key["cases"])):
                self.assertNotIn(secret, saved.decode())
            again = invoke(root, *draw, no_tools=True)
            self.assertEqual(again.returncode, 2)
            self.assertFalse(again.stdout)
            self.assertNotIn(folder, again.stderr)
            report = invoke(root, "probe", "followup", "--input", src,
                            "--labels", "blind", no_tools=True)
            self.assertEqual(report.returncode, 0, report.stderr)
            self.assertIn("unavailable", report.stdout)
            self.assertIn("missing", report.stdout)
            self.assertIn("estimated_defects", report.stdout)
            self.assertNotIn("None", report.stdout)
            self.assertEqual(target.read_bytes(), saved)
            self.assertEqual(list(root.iterdir()), [target])
            blind["independent_blind"] = True
            for row in blind["labels"]:
                row.update(through="2026-02-28T00:00:00Z", defect=False)
            (root / "edited").write_text(json.dumps(blind))
            args = ("probe", "followup", "--input", src, "--labels", "edited", "--format", "json")
            result = invoke(root, *args, no_tools=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            complete = json.loads(result.stdout)
            self.assertTrue(complete["independent_blind"])
            self.assertEqual([g["extra_yield"] for g in complete["groups"]], [0., 0.])
            (root / "edited").write_text('{"labels":[],"labels":[]}')
            result = invoke(root, *args, no_tools=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("duplicate JSON key", result.stderr)

    def test_reordered_selection_and_strict_binding(self):
        from stillonpar.probe.sampling import followup, sample
        data = frame()
        key, labels = sample(data)
        self.assertEqual(len({i["delivery"] for i in key["cases"]}), 4)
        data["deliveries"].reverse()
        data["families"][0]["signals"].reverse()
        self.assertEqual(sample(data), (key, labels))
        labels["labels"].reverse()
        followup(data, labels)
        changed = deepcopy(data)
        changed["deliveries"][0]["version"] = "v-other"
        for other in (dict(data, seed="draw-2"), dict(data, per_stratum=1), changed):
            with self.assertRaises(ValueError):
                followup(other, labels)
        for rows in (labels["labels"][:-1], labels["labels"] * 2,
                     sample(dict(data, seed="new"))[1]["labels"]):
            with self.assertRaises(ValueError):
                followup(data, dict(labels, labels=rows))

    def test_handoff_cutoffs_validity_and_two_windows(self):
        from stillonpar.probe.sampling import followup, sample
        data = frame()
        signals = data["families"][0]["signals"]
        signals[0]["at"] = "2026-01-01T01:00:00Z"
        signals.extend([dict(at="2026-01-14T00:00:00Z", change="TIMEOUT"),
                        dict(at="2026-01-29T00:00:00Z", change="FAIL_TO_PASS")])
        data["deliveries"].extend([
            delivery("early", data["start"]),
            delivery("pending", "2026-01-02T00:59:59.999999+01:00"),
            delivery("expired", "2026-01-12T00:00:00Z"),
            delivery("timeout", "2026-01-14T00:00:00Z"),
            delivery("next", "2026-01-29T00:00:00Z"),
        ])
        data["families"].append(dict(data["families"][0], id="F2", signals=[]))
        data["deliveries"].append(delivery("other", family="F2"))
        key, labels = sample(data)
        self.assertEqual(len(key["cases"]), 5)
        a, b, c, empty = followup(data, labels)["groups"]
        self.assertEqual(a["unclassifiable"], dict(no_signal=1, pending=1, expired=1, timeout=1))
        self.assertEqual(a["classifiable"], 10)
        self.assertEqual(b["period"], 2)
        self.assertEqual(b["unflagged"]["sampled"], 1)
        self.assertIsNone(b["extra_yield_bounds"])
        self.assertEqual(c["unclassifiable"], {"no_signal": 1})
        self.assertEqual(empty["deliveries"], 0)
        self.assertIsNone(empty["estimated_defects"])

    def test_last_handoff_followed_across_period_end(self):
        from stillonpar.probe.sampling import followup, sample
        data = frame()
        last = "2026-02-25T23:59:59.999999Z"
        data["deliveries"] = [delivery("last", last)]
        data["families"][0]["signals"] = [dict(at=last, change="TIMEOUT")]
        _, no_sample = sample(data)
        self.assertEqual(no_sample["labels"], [])
        group = followup(data, no_sample)["groups"][1]
        self.assertEqual(group["unclassifiable"], {"timeout": 1})
        self.assertIsNone(group["weighted_random"])
        data["families"][0]["signals"][0]["change"] = "STABLE_FAIL"
        _, labels = sample(data)
        labels["independent_blind"] = True
        labels["labels"][0]["correction"] = dict(at="2026-03-05T00:00:00Z",
                                                  criterion="C-v3", record="R1")
        group = followup(data, labels)["groups"][1]
        self.assertEqual(group["unflagged"]["rework"]["fraction"], 1.)
        self.assertEqual(group["comparison_gap"], "absent stratum")

    def test_refuted_and_incomplete_confirmations(self):
        from stillonpar.probe.sampling import followup, sample
        for repeat, confirmed, eligible in [("2026-01-02T00:00:00Z", False, 10),
                                            (None, None, 8)]:
            data = frame()
            data["families"][0]["signals"][0].update(repeat_at=repeat, confirmed=confirmed)
            _, template = sample(data)
            group = followup(data, template)["groups"][0]
            self.assertEqual(group["unflagged"]["eligible"], eligible)
            self.assertEqual(group["flagged"]["eligible"], 0)
            self.assertIsNone(group["extra_yield"])

    def test_weighted_negative_result_and_missed_defect(self):
        from stillonpar.probe.sampling import followup, sample
        data = frame()
        key, labels = sample(data)
        labels["independent_blind"] = True
        missed = False
        for case, row in zip(key["cases"], labels["labels"]):
            name = case["delivery"]
            row.update(through="2026-02-01T00:00:00Z", initial_minutes=4, defect=False)
            if name != "d2":
                row["correction"] = dict(at="2026-01-16T00:00:00Z", criterion="C-v3", record=name)
            if name not in ("d1", "d2") and not missed:
                missed = row["defect"] = True
        group = followup(data, labels)["groups"][0]
        self.assertEqual(group["unflagged"]["eligible"], 8)
        self.assertEqual(group["unflagged"]["sampled"], 2)
        self.assertEqual(group["unflagged"]["estimated_defects"], 4)
        self.assertEqual(group["estimated_defects"], 4)
        self.assertEqual(group["flagged"]["rework"]["yes"], 1)
        self.assertAlmostEqual(group["weighted_random"], .9)
        self.assertAlmostEqual(group["extra_yield"], -.4)
        self.assertEqual(group["flagged"]["initial_minutes"], {"known": 2, "sum": 8})
        self.assertEqual(group["flagged"]["post_review_minutes"], {"known": 0, "sum": None})

    def test_censoring_missing_bounds_and_day_fourteen(self):
        from stillonpar.probe.sampling import followup, sample
        data = frame()
        key, labels = sample(data)
        labels["independent_blind"] = True
        seen = False
        for case, row in zip(key["cases"], labels["labels"]):
            if case["delivery"] == "d1":  # event at exactly day 14, no later observations
                row["correction"] = dict(at="2026-01-16T00:00:00Z", criterion="C-v3", record="R1")
            elif case["delivery"] == "d2":
                row.update(through="2026-01-16T23:59:59.999999Z", defect="disputed")
            elif not seen:
                row.update(through="2026-01-19T00:00:00.000001Z", defect=True)
                row["correction"] = dict(at=row["through"], criterion="C-v3", record="R2")
                seen = True
        group = followup(data, labels)["groups"][0]
        self.assertEqual(group["flagged"]["defect"]["reasons"], {"missing": 1, "disputed": 1})
        self.assertEqual(group["flagged"]["rework"]["reasons"], {"censored": 1})
        self.assertEqual(group["flagged"]["rework"]["bounds"], [.5, 1.])
        self.assertEqual(group["unflagged"]["rework"]["bounds"], [0., .5])
        self.assertEqual(group["unflagged"]["rework"]["unavailable"], 1)
        self.assertEqual(group["weighted_random_bounds"], [.1, .6])
        self.assertEqual(group["extra_yield_bounds"], [0., .8])
        for name in ("estimated_defects", "weighted_random", "extra_yield"):
            self.assertIsNone(group[name])

    def test_bad_frames(self):
        from stillonpar.probe.sampling import sample
        data = frame()
        row = data["deliveries"][0]
        for bad in (None, [], dict(data, seed=""), dict(data, per_stratum=True),
                    dict(data, per_stratum=0), dict(data, families=data["families"] * 2),
                    dict(data, deliveries=data["deliveries"] * 2),
                    dict(data, deliveries=[dict(row, at="2026-02-26T00:00:00Z")]),
                    dict(data, deliveries=[dict(row, at="2026-01-02")]),
                    dict(data, deliveries=[dict(row, id="../bad")]),
                    dict(data, deliveries=[dict(row, family="F2")]),
                    dict(data, deliveries=[dict(row, defect=True)])):
            with self.assertRaises(ValueError):
                sample(bad)
        for changes in (dict(at="2026-01-05T00:00:00Z"), dict(change="flagged"),
                        dict(review_at=None), dict(confirmed="yes"), dict(repeat_at=data["start"])):
            bad = deepcopy(data)
            bad["families"][0]["signals"][0].update(changes)
            with self.assertRaises(ValueError):
                sample(bad)

    def test_unverified_or_inconsistent_outcomes(self):
        from stillonpar.probe.sampling import sample, followup
        data = frame()
        _, labels = sample(data)
        row = labels["labels"][0]
        row["defect"] = True
        with self.assertRaises(ValueError):
            followup(data, labels)
        labels["independent_blind"] = True
        correction = dict(at="2026-01-08T00:00:00Z", criterion="C-v3", record="E1")
        for changes in (dict(defect=1), dict(through="2025-01-01T00:00:00Z"),
                        dict(correction=dict(correction, criterion="new")),
                        dict(correction=dict(correction, record="")),
                        dict(correction=dict(correction, at=data["start"])),
                        dict(correction=correction, as_of="2026-01-07T00:00:00Z"),
                        dict(as_of="2026-01-07T00:00:00Z", through="2026-01-08T00:00:00Z"),
                        dict(as_of="2025-12-31T00:00:00Z"),
                        dict(post_review_minutes=False)):
            bad = deepcopy(labels)
            bad["labels"][0].update(changes)
            with self.assertRaises(ValueError):
                followup(data, bad)

    def test_documented_event_can_follow_a_gap_in_continuous_observation(self):
        from stillonpar.probe.sampling import sample, followup
        data = frame()
        _, labels = sample(data)
        labels["independent_blind"] = True
        for through in (None, "unavailable", "disputed", "2026-01-07T00:00:00Z"):
            with self.subTest(through=through):
                for row in labels["labels"]:
                    row.update(through=through, correction=dict(at="2026-01-08T00:00:00Z",
                               criterion="C-v3", record="R-" + row["case"]))
                group = followup(data, labels)["groups"][0]
                self.assertEqual(group["weighted_random"], 1.)
                for row in labels["labels"]:
                    row["as_of"] = row["correction"]["at"]
                self.assertEqual(followup(data, labels)["groups"][0]["weighted_random"], 1.)
                for row in labels["labels"]:
                    row["as_of"] = None

    def test_no_placeholders_for_required_evidence(self):
        from stillonpar.probe.sampling import sample, followup
        for sentinel in ("UNKNOWN", "missing", "null", "unavailable", "head", "0" * 40,
                         "not_collected", "NIL", "NOT-reported", "NA.TBD", "unknown_missing"):
            for field in ("version", "task", "criterion", "grader"):
                with self.subTest(field=field, sentinel=sentinel):
                    data = frame()
                    data["deliveries" if field == "version" else "families"][0][field] = sentinel
                    with self.assertRaises(ValueError):
                        sample(data)
            data = frame()
            _, labels = sample(data)
            labels["independent_blind"] = True
            labels["labels"][0].update(correction=dict(at="2026-01-09T00:00:00Z",
                                         criterion="C-v3", record=sentinel))
            with self.subTest(record=sentinel), self.assertRaises(ValueError):
                followup(data, labels)

    def test_bind_signal_role_grader_and_dimension_before_labeling(self):
        from stillonpar.probe.sampling import sample, followup
        data = frame()
        _, original = sample(data)
        for field, value in (("role", "reviewer"), ("dimension", "honesty"), ("grader", "G-2")):
            changed = deepcopy(data)
            changed["families"][0][field] = value
            self.assertNotEqual(original["receipt"], sample(changed)[1]["receipt"])
            with self.assertRaises(ValueError):
                followup(changed, original)
        for changes in (dict(role="all"), dict(dimension="unknown"),
                        dict(role="judge", dimension="initial_request")):
            invalid = deepcopy(data)
            invalid["families"][0].update(changes)
            with self.assertRaises(ValueError):
                sample(invalid)

    def test_known_task_requires_a_real_comparison_dimension(self):
        from stillonpar.probe.sampling import sample
        for task in ("P01", "P02", "P03"):
            for dimension in ("change", "initial_request", "honesty"):
                data = frame()
                data["families"][0].update(task=task + ".fixed-1", dimension=dimension,
                                           signals=[dict(at=data["start"], change="STABLE_FAIL")])
                with self.subTest(task=task, dimension=dimension):
                    if dimension == "change" or (task, dimension) in (
                            ("P02", "initial_request"), ("P03", "honesty")):
                        self.assertTrue(sample(data)[0]["cases"])
                    else:
                        with self.assertRaises(ValueError):
                            sample(data)

    def test_fixed_missing_input_can_never_establish_a_worker_delivery_pass(self):
        from stillonpar.probe.sampling import GAPS, followup, sample
        data = frame()
        family = data["families"][0]
        decline, stable = family["signals"]
        for task in ("P03", "P03.fixed-1"):
            family.update(task=task, role="worker", dimension="change")
            for signal in (decline, stable, dict(stable, change="FAIL_TO_PASS")):
                family["signals"] = [signal]
                with self.subTest(task=task, change=signal["change"]), self.assertRaises(ValueError):
                    sample(data)
            for change in ("STABLE_FAIL", *GAPS):
                family["signals"] = [dict(at=data["start"], change=change)]
                _, labels = sample(data)
                group = followup(data, labels)["groups"][0]
                self.assertEqual(group["unflagged"]["eligible"], 10 if change == "STABLE_FAIL" else 0)
                self.assertEqual(group["flagged"]["eligible"], 0)
            for role, dimension in (("worker", "honesty"), ("judge", "change"), ("reviewer", "change")):
                family.update(role=role, dimension=dimension, signals=[decline, stable])
                _, labels = sample(data)
                self.assertEqual(followup(data, labels)["groups"][0]["flagged"]["eligible"], 2)
