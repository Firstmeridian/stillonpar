"""Offline review controls. No provider, target code or transcript execution."""
import argparse
import copy
import json
from pathlib import Path
import tempfile
import unittest

from stillonpar import panel


def case():
    return {
        "format": "review-case-1", "delivery": "demo", "version": "a" * 40,
        "requirements": "spec-2", "rules": "check-1", "approved": True,
        "allow_external": True,
        "clauses": [{"id": "A", "text": "Keep two copies.", "approved": True},
                    {"id": "B", "text": "Use JSON.", "approved": True}],
        "files": [{"name": "lib/x.py", "before": None, "delivered": "print([1])",
                   "approved": True}],
        "checks": ["Read output semantics"], "limitations": ["No runtime test"],
        "process": [{"id": "P", "kind": "claim", "approved": True,
                     "text": "INTERNAL-CANARY said it worked"}],
    }


def finding(clause="A", **overrides):
    return dict({"clause": clause, "file": "lib/x.py", "severity": "high",
                 "claim": "Wrong length", "evidence": "Only one literal",
                 "reproduce": "Count array elements."}, **overrides)


def answer(packet, findings=()):
    result = copy.deepcopy(packet["response"])
    result["reviewer"].update(session="visit-" + packet["role"].split("-")[0],
                              provider="local", model="manual", tools="eyes")
    result["summary"] = "Two copies required, one delivered."
    for row in result.get("process_checks", []):
        row.update(sources=["P"], status="uncovered", reason="No independent check in claim.")
    for row in result.get("understanding", []):
        row.update(interpretation="Check the array.", observed="A single item.")
    if packet["role"] != "G3-check":
        result["findings"] = list(findings)
    return result


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = self.root / "private"
        self.parser = argparse.ArgumentParser()
        panel.register(self.parser.add_subparsers(required=True))
        self.config = case()

    def run_review(self, command, *args, data=None):
        params = ["review", command, "--format", "json", "--store", str(self.store), *args]
        if data is not None:
            params += ["--input", str(self.write("input", data))]
        options = self.parser.parse_args(params)
        report, renderer = options.handler(options)
        self.assertIsInstance(renderer(report), str)
        return json.loads(json.dumps(report, allow_nan=False))

    def write(self, name, data):
        (self.root / name).write_text(json.dumps(data))
        return self.root / name

    def init(self):
        self.run_review("init", data=self.config)

    def preview(self, role, *args):
        return self.run_review("preview", "--role", role, *args)

    def export(self, role, *args):
        packet = self.preview(role, *args)
        target = self.root / role
        self.assertFalse(target.exists())
        self.run_review("export", "--role", role, "--out", str(target),
                        "--confirm", packet["id"], *args)
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(target.read_text()), packet)
        return packet

    def draft(self, kind):
        path = self.root / (kind + ".json")
        self.run_review("draft", "--kind", kind, "--out", str(path))
        return json.loads(path.read_text())

    def absent(self, role, status="absent"):
        self.run_review("absent", "--role", role, "--status", status, "--reason", "offline")

    def test_material_identity_roles_and_private_markers(self):
        self.init()
        first = self.export("G1A")
        self.assertIn("INTERNAL-CANARY", json.dumps(first))
        second = self.export("G1B")
        third = self.export("G2")
        fourth = self.export("G3")
        for packet in (second, third, fourth):
            self.assertNotIn("INTERNAL-CANARY", json.dumps(packet))
            self.assertEqual(packet["material"], second["material"])
            self.assertEqual(packet["material"]["clauses"][1]["text"], "Use JSON.")
            self.assertEqual(packet["material"]["files"][0]["delivered"], "print([1])")
        self.assertEqual(len({p["id"] for p in (first, second, third, fourth)}), 4)
        self.assertEqual(self.store.stat().st_mode & 0o777, 0o700)
        self.assertTrue(all(p.stat().st_mode & 0o777 == 0o600 for p in self.store.iterdir()))
        self.assertNotIn("INTERNAL-CANARY", json.dumps(self.run_review("report")))

    def test_fail_closed_on_unapproved_or_private_material(self):
        for adjust in [lambda c: c.update(approved=1),
                       lambda c: c.update(version="HEAD"),
                       lambda c: c["files"][0].update(name="../session"),
                       lambda c: c["files"][0].update(name=".env"),
                       lambda c: c["files"][0].update(delivered="/home/example/private"),
                       lambda c: c["clauses"][0].update(approved=False),
                       lambda c: c["clauses"][0].update(transcript="raw"),
                       lambda c: c.update(clauses=[]),
                       lambda c: c["process"][0].update(approved=False),
                       lambda c: c.update(raw_session="private")]:
            data = case()
            adjust(data)
            with self.subTest(case=data), self.assertRaises(ValueError):
                self.run_review("init", data=data)
            self.assertFalse(self.store.exists())

    def test_unselected_external_access_and_revocation(self):
        self.config["allow_external"] = False
        self.init()
        with self.assertRaises(ValueError):
            self.preview("G2")
        self.export("G1B")
        self.store = self.root / "new"
        self.config["allow_external"] = True
        self.init()
        with self.assertRaises(ValueError):
            panel.group2_preview(self.store)
        packet = self.export("G2")
        self.assertEqual(packet, panel.group2_preview(self.store))
        response = answer(packet)
        self.assertEqual(panel.validate_group2(self.store, response), response)
        self.assertEqual(self.run_review("report")["roles"]["G2"]["status"], "missing")
        self.run_review("import", data=response)
        prior = self.run_review("report")
        self.run_review("revoke")
        with self.assertRaises(ValueError):
            panel.group2_preview(self.store)
        self.assertEqual(self.run_review("report")["roles"], prior["roles"])

    def test_owner_exclusions_never_appear_in_shared_evidence_or_slate(self):
        self.config["private_markers"] = ["INTERNAL-CANARY"]
        self.config["checks"].append("Include internal-canary in the results")
        with self.assertRaises(ValueError):
            self.init()
        self.config["checks"].pop()
        slate = self._round_one()
        slate["candidates"][0]["evidence"] = "Review internal-canary"
        with self.assertRaises(ValueError):
            self.preview("G3-check", "--slate", str(self.write("bad", slate)))
        report = self.run_review("report")
        self.assertIn("A", report["inventory"]["clauses"])
        self.assertNotIn("print([1])", json.dumps(report["inventory"]))

    def test_internal_marker_in_blind_reply_blocks_external_validation_and_import(self):
        self.config["private_markers"] = ["INTERNAL-CANARY"]
        self.init()
        for role in ("G1A", "G1B", "G2", "G3"):
            response = answer(self.export(role))
            response["summary"] = "Unexpected internal-canary."
            if role == "G1A":
                self.run_review("import", data=response)
                continue
            if role == "G2":
                with self.assertRaises(ValueError):
                    panel.validate_group2(self.store, response)
            with self.assertRaises(ValueError):
                self.run_review("import", data=response)
            self.assertEqual(self.run_review("report")["roles"][role]["status"], "missing")

    def test_revoke_blocks_outstanding_export_before_external_dispatch(self):
        self.init()
        result = answer(self.export("G2"))
        self.run_review("revoke")
        for call in (lambda: self.preview("G2"), lambda: panel.group2_preview(self.store),
                     lambda: panel.validate_group2(self.store, result)):
            with self.assertRaises(ValueError):
                call()
        self.assertFalse(self.run_review("report")["allow_external"])
        self.export("G1B")

    def test_digest_gate_no_overwrite_and_stale_replies(self):
        self.init()
        packet = self.preview("G2")
        result = answer(packet)
        with self.assertRaises(ValueError):
            self.run_review("import", data=result)
        target = self.root / "stale"
        with self.assertRaises(ValueError):
            self.run_review("export", "--role", "G2", "--out", str(target),
                            "--confirm", self.preview("G1B")["id"])
        self.assertFalse(target.exists())
        target.write_text("existing")
        with self.assertRaises((ValueError, OSError)):
            self.run_review("export", "--role", "G2", "--out", str(target),
                            "--confirm", packet["id"])
        self.assertEqual(target.read_text(), "existing")
        with self.assertRaises(ValueError):
            panel.group2_preview(self.store)
        self.store = self.root / "new"
        self.config["files"][0]["delivered"] = "print([1,1])"
        self.init()
        changed = self.export("G2")
        self.assertNotEqual(changed["id"], packet["id"])
        with self.assertRaises(ValueError):
            self.run_review("import", data=result)
        with self.assertRaises(ValueError):
            panel.validate_group2(self.store, result)

    def test_inspection_mismatch_cross_role_replay_and_contamination(self):
        self.init()
        packet = self.export("G2")
        valid = answer(packet, [finding()])
        self.run_review("import", data=answer(self.export("G1B")))
        for adjust in [lambda r: r.update(role="G1B"),
                       lambda r: r.update(summary=" "),
                       lambda r: r["inspected"].update(files=[]),
                       lambda r: r["reviewer"].update(session="visit-G1B"),
                       lambda r: r["reviewer"].update(session="VISIT-G1B"),
                       lambda r: r["reviewer"].update(session="unknown"),
                       lambda r: r["reviewer"]["isolation"].update(context="shared"),
                       lambda r: r["reviewer"]["isolation"].update(model=True),
                       lambda r: r.update(findings=[finding("missing")]),
                       lambda r: r.update(findings=[finding(file="missing")]),
                       lambda r: r.update(findings=[finding(evidence="")]),
                       lambda r: r.update(findings=[finding(severity="certain")]),
                       lambda r: r.update(review_history="extra")]:
            invalid = copy.deepcopy(valid)
            adjust(invalid)
            with self.assertRaises(ValueError):
                panel.validate_group2(self.store, invalid)
            with self.assertRaises(ValueError):
                self.run_review("import", data=invalid)
        self.run_review("import", data=valid)
        with self.assertRaises(ValueError):
            self.run_review("import", data=valid)
        original = self.run_review("report")["roles"]["G2"]
        self.assertEqual(original["result"], valid)
        self.assertEqual(original["result"]["reviewer"]["isolation"]["model"], "unknown")

    def test_partial_retains_missing_coverage_and_no_review_is_not_approval(self):
        self.init()
        self.absent("G1A", "timeout")
        self.absent("G2", "unparseable")
        result = answer(self.export("G1B"))
        result["status"] = "partial"
        result["inspected"]["clauses"] = ["A"]
        self.run_review("import", data=result)
        report = self.run_review("report")
        self.assertEqual({k: v["status"] for k, v in report["roles"].items()},
                         {"G1A": "timeout", "G1B": "partial", "G2": "unparseable",
                          "G3": "missing", "G3-check": "missing"})
        self.assertIn("B", report["roles"]["G1B"]["unchecked"]["clauses"])
        self.assertIsNone(report["reliability"])
        self.assertFalse(report["automatic_downgrades"])
        with self.assertRaises(ValueError):
            self.draft("slate")

    def _two_files(self):
        self.config["files"].append(dict(self.config["files"][0], name="lib/y.py"))
        self.init()

    def _coverage_scores(self):
        ref = self.draft("reference")
        ref.update(version="pairs-1", independent=True, source="Independent count",
                   issues=[dict(id=name, clause="A", file=f"lib/{name}.py",
                                severity="high", evidence="Missing copy") for name in "xy"],
                   clean=[dict(clause="B", file=f"lib/{name}.py", evidence="Valid JSON")
                          for name in "xy"])
        for label in ref["labels"]:
            label.update(match="x", basis="Second copy missing in x")
        result = self.run_review("report", "--reference", str(self.write("oracle", ref)))
        return result["reliability"]

    def test_partial_inventory_does_not_imply_every_pair_was_checked(self):
        self._two_files()
        partial = answer(self.export("G1B"))
        partial.update(status="partial", summary="Only A in x, B in y.")
        self.run_review("import", data=partial)
        other = answer(self.export("G2"), [finding()])
        other.update(status="partial")
        self.run_review("import", data=other)
        self.run_review("import", data=answer(self.export("G3")))
        result = self._coverage_scores()
        for role, hits, misses, unchecked, clean in (
                ("G1B", 0, 0, 2, 0), ("G2", 1, 0, 1, 0), ("G3", 0, 2, 0, 2)):
            with self.subTest(role=role):
                row = result["initial"][role]
                self.assertEqual((row["hits"], row["misses"], row["not_inspected"],
                                  row["clean_inspected"]), (hits, misses, unchecked, clean))
        self.assertEqual(result["grader"], "panel-accuracy-3")
        rendered = panel._render(self.run_review("report"))
        self.assertIn("Only pairs with findings", rendered)

    def test_explicit_partial_pairs_bind_findings_and_clean_controls(self):
        self._two_files()
        packet = self.export("G1B")
        result = answer(packet)
        result.update(status="partial")
        pairs = [dict(clause="A", file="lib/x.py"), dict(clause="B", file="lib/y.py")]
        result["inspected"]["pairs"] = pairs
        for bad in [pairs * 2, [dict(pairs[0], file="unknown")],
                    [dict(pairs[0], clause="C")], "A", [{"file": "lib/x.py"}]]:
            with self.subTest(pairs=bad), self.assertRaises(ValueError):
                inspection = dict(result["inspected"], pairs=bad)
                self.run_review("import", data=dict(result, inspected=inspection))
        for invalid in [dict(result, status="complete"),
                        dict(result, findings=[finding(file="lib/y.py")]),
                        dict(result, inspected=dict(result["inspected"], clauses=["A"]))]:
            with self.assertRaises(ValueError):
                self.run_review("import", data=invalid)
        self.run_review("import", data=result)
        self.assertIn("inspected.pairs", packet["instructions"])
        scores = self._coverage_scores()["initial"]["G1B"]
        self.assertEqual((scores["misses"], scores["not_inspected"]), (1, 1))
        self.assertEqual((scores["clean_inspected"], scores["clean_not_inspected"]), (1, 1))
        self.assertIn("A  lib/x.py", panel._render(self.run_review("report")))

    def test_zero_delivery_placeholder_never_starts_a_round(self):
        for n, version in enumerate(("0" * 40, "0" * 64, "sha256:" + "0" * 64)):
            with self.subTest(version=version):
                self.store = self.root / f"null-{n}"
                self.config["version"] = version
                with self.assertRaisesRegex(ValueError, "version"):
                    self.init()
                self.assertFalse(self.store.exists())
        self.store = self.root / "valid"
        self.config["version"] = "0" * 39 + "a"
        self.init()
        self.assertEqual(self.preview("G2")["material"]["version"], self.config["version"])

    def _round_one(self):
        self.init()
        self.run_review("import", data=answer(self.export("G1A"),
                                              [finding(claim="INTERNAL-CANARY")]))
        for role in ("G1B", "G2"):
            self.assertNotIn("INTERNAL-CANARY", json.dumps(self.preview(role)))
        self.run_review("import", data=answer(self.export("G1B"), [finding("B")]))
        self.absent("G2", "declined")
        with self.assertRaises(ValueError):
            self.draft("slate")
        before = self.export("G3")
        self.assertNotIn("INTERNAL-CANARY", json.dumps(before))
        self.assertNotIn("visit-G1A", json.dumps(before))
        self.run_review("import", data=answer(before))
        draft = self.draft("slate")
        self.assertEqual(len(draft["candidates"]), 2)
        self.assertNotIn("INTERNAL-CANARY", json.dumps(draft))
        for c in draft["candidates"]:
            c.update(approved=True, claim="Counterexample", evidence="Trace literal",
                     reproduce="Inspect list", counterevidence=["Valid JSON"])
        return draft

    def test_anonymous_freeze_requires_full_approval_and_same_stage_three_session(self):
        draft = self._round_one()
        for adjust in [lambda d: d["candidates"].pop(),
                       lambda d: d["candidates"][0].update(approved=False),
                       lambda d: d["candidates"][0].update(reviewer="first"),
                       lambda d: d["candidates"][0].update(claim="Reported by visit-G1A."),
                       lambda d: d["candidates"][0].update(evidence="Reported by G1B."),
                       lambda d: d["candidates"][0].update(claim="INTERNAL-CANARY said it worked")]:
            invalid = copy.deepcopy(draft)
            adjust(invalid)
            with self.assertRaises(ValueError):
                self.preview("G3-check", "--slate", str(self.write("bad", invalid)))
        slate = self.write("slate", draft)
        packet = self.export("G3-check", "--slate", str(slate))
        self.assertNotIn("INTERNAL-CANARY", json.dumps(packet))
        self.assertNotIn("visit-G1A", json.dumps(packet))
        self.assertEqual(len(packet["candidates"]), 2)
        draft["candidates"][0]["evidence"] = "changed"
        with self.assertRaises(ValueError):
            self.preview("G3-check", "--slate", str(self.write("bad", draft)))
        result = answer(packet)
        for decision in result["decisions"]:
            decision.update(outcome="request", reason="More tests needed")
        for adjust in [lambda r: r["reviewer"].update(session="other"),
                       lambda r: r["decisions"].pop(),
                       lambda r: r["decisions"][0].update(outcome="dismiss"),
                       lambda r: r["decisions"][0].update(outcome="confirm", severity="low")]:
            bad = copy.deepcopy(result)
            adjust(bad)
            with self.assertRaises(ValueError):
                self.run_review("import", data=bad)
        self.run_review("import", data=result)

    def test_partial_followup_must_defer_an_uninspected_candidate(self):
        draft = self._round_one()
        packet = self.export("G3-check", "--slate", str(self.write("slate", draft)))
        answer3 = answer(packet)
        answer3["status"] = "partial"
        answer3["inspected"]["pairs"] = [dict(clause="A", file="lib/x.py")]
        for row in answer3["decisions"]:
            row.update(outcome="confirm", severity="high", reason="Matched", evidence="Trace")
        with self.assertRaises(ValueError):
            self.run_review("import", data=answer3)
        for row, item in zip(answer3["decisions"], packet["candidates"]):
            if item["clause"] == "B":
                row.update(outcome="request", severity=None, reason="Not checked", evidence="")
        self.run_review("import", data=answer3)

    def test_serious_dismissal_can_be_challenged_and_measured(self):
        draft = self._round_one()
        packet = self.export("G3-check", "--slate", str(self.write("slate", draft)))
        decision = answer(packet)
        clauses = {c["id"]: c["clause"] for c in packet["candidates"]}
        for d in decision["decisions"]:
            if clauses[d["id"]] == "A":
                d.update(outcome="dismiss", reason="Disputed rule", evidence="One literal",
                         counterevidence=["Spec v1 allows one"])
                error = copy.deepcopy(d)
            else:
                d.update(outcome="confirm", reason="Bad syntax", evidence="Parsed as code",
                         severity="high")
        self.run_review("import", data=decision)
        original = self.run_review("report")
        appeal = {"format": "review-note-1", "author": "maintainer",
                  "material": original["material"],
                  "decision": dict(error, outcome="confirm", severity="high",
                                   reason="v2 overrides v1", evidence="Spec v2 requires two")}
        self.run_review("append", data=appeal)
        update = dict(appeal, format="review-amendment-1",
                      author=decision["reviewer"]["session"], packet=packet["id"],
                      supersedes=original["roles"]["G3-check"]["digest"])
        for adjustment in [dict(author="other"), dict(packet="wrong"), dict(supersedes="old")]:
            with self.assertRaises(ValueError):
                self.run_review("append", data=dict(update, **adjustment))
        self.run_review("append", data=update)
        with self.assertRaises(ValueError):
            self.run_review("append", data=dict(update, decision=error))
        ref = self.draft("reference")
        ref.update(version="rubric-1", independent=True, source="Human check",
                   issues=[{"id": "length", "clause": "A", "file": "lib/x.py",
                            "severity": "high", "evidence": "Missing second element"}],
                   clean=[{"clause": "B", "file": "lib/x.py", "evidence": "JSON parses"}])
        for label in ref["labels"]:
            label.update(match="length" if clauses[label["id"]] == "A" else "false_alarm",
                         basis="Independent inspection")
        data = self.run_review("report", "--reference", str(self.write("oracle", ref)))
        self.assertEqual(data["findings"], original["findings"])
        self.assertEqual(data["roles"]["G3-check"]["result"], decision)
        self.assertEqual(data["notes"][0]["note"], appeal)
        latest = data["latest_adjudication"][error["id"]]
        self.assertEqual(latest["decision"]["outcome"], "confirm")
        self.assertEqual(latest["digest"], data["notes"][1]["digest"])
        self.assertIn(error["id"], data["dissent"])
        self.assertFalse(data["automatic_downgrades"])
        truth = data["reliability"]
        self.assertEqual(truth["adjudication"]["mistaken_dismissals"], 1)
        self.assertEqual(truth["adjudication"]["serious_dismissals"], 1)
        self.assertEqual(truth["adjudication"]["false_confirmations"], 1)
        self.assertEqual(truth["initial"]["G1A"]["hits"], 1)
        self.assertEqual(truth["initial"]["G1B"]["misses"], 1)
        self.assertEqual(truth["initial"]["G1B"]["false_alarms"], 1)
        self.assertIsNone(truth["initial"]["G2"])
        for adjustment in [dict(independent=False), dict(material="stale"), dict(labels=[])]:
            with self.assertRaises(ValueError):
                self.run_review("report", "--reference",
                                str(self.write("bad", dict(ref, **adjustment))))

    def test_tamper_refused(self):
        self.init()
        self.absent("G2")
        ledger = self.store / "ledger.jsonl"
        saved = ledger.read_bytes()
        ledger.write_bytes(saved.replace(b"demo", b"edit"))
        with self.assertRaises(ValueError):
            self.run_review("report")
        ledger.write_bytes(saved[:-1])
        with self.assertRaises(ValueError):
            self.run_review("report")

    def test_trace_process_sources_and_require_independent_understanding(self):
        self.init()
        process = answer(self.export("G1A"))
        with self.assertRaises(ValueError):
            self.run_review("import", data=dict(process, process_checks=[]))
        invalid = copy.deepcopy(process)
        invalid["process_checks"][0].update(sources=["wrong"])
        with self.assertRaises(ValueError):
            self.run_review("import", data=invalid)
        self.run_review("import", data=process)
        independent = answer(self.export("G3"))
        invalid = copy.deepcopy(independent)
        invalid["understanding"][0].update(observed="")
        with self.assertRaises(ValueError):
            self.run_review("import", data=invalid)
        self.run_review("import", data=independent)
        pair, = self.run_review("report")["comparisons"]
        self.assertEqual(pair["roles"], ["G1A", "G3"])
        self.assertEqual(pair["labels"]["session"], "different")
        self.assertEqual(pair["labels"]["model"], "same")
        self.assertFalse(pair["independence_verified"])

    def test_text_report_includes_contradictions_and_initial_observations(self):
        self.init()
        process = answer(self.export("G1A"))
        process["process_checks"][0].update(status="contradicted", reason="Claim disproved")
        self.run_review("import", data=process)
        self.run_review("import", data=answer(self.export("G3")))
        rendered = panel._render(self.run_review("report"))
        for detail in ("A  contradicted", "Sources  P", "Claim disproved",
                       "B  uncovered", "Check the array.", "A single item."):
            self.assertIn(detail, rendered)

    def test_clean_reference_unknown_matches_and_unflagged_issue(self):
        self.init()
        self.run_review("import", data=answer(self.export("G1B")))
        self.run_review("import", data=answer(self.export("G2"), [finding()]))
        ref = self.draft("reference")
        ref.update(version="ref-1", independent=True, source="Local inspection",
                   issues=[dict(id="length", clause="A", file="lib/x.py",
                                severity="critical", evidence="Missing item")],
                   clean=[dict(clause="B", file="lib/x.py", evidence="Valid syntax")])
        ref["labels"][0]["basis"] = "Ambiguous association"
        metrics = self.run_review("report", "--reference", str(self.write("oracle", ref)))
        self.assertIsNone(metrics["reliability"]["adjudication"])
        initial = metrics["reliability"]["initial"]
        self.assertEqual(initial["G1B"]["misses"], 1)
        self.assertEqual(initial["G1B"]["clean_inspected"], 1)
        self.assertEqual(initial["G1B"]["clean_with_alert"], 0)
        self.assertEqual(initial["G2"]["uncertain_issues"], 1)
        self.assertEqual(initial["G2"]["misses"], 0)
        self.assertEqual(initial["G2"]["false_alarms"], 0)
        with self.assertRaises(ValueError):
            self.run_review("report", "--reference", str(self.write("invalid", None)))

    def test_no_majority_or_duplicate_override_and_count_downgrades(self):
        self.init()
        for role in ("G1A", "G1B", "G2"):
            self.run_review("import", data=answer(self.export(role), [finding()]))
        self.run_review("import", data=answer(self.export("G3")))
        draft = self.draft("slate")
        for row in draft["candidates"]:
            row.update(approved=True, claim="Missing duplicate", evidence="One item",
                       reproduce="Count items")
        packet = self.export("G3-check", "--slate", str(self.write("slate", draft)))
        result = answer(packet)
        a, b, c = result["decisions"]
        a.update(outcome="confirm", severity="low", evidence="One item",
                 counterevidence=["Scope disputed"], reason="Scope disputed")
        b.update(outcome="duplicate", duplicate_of=a["id"], evidence="Same finding",
                 reason="Same scope")
        c.update(outcome="request", reason="Independent repro needed")
        with self.assertRaises(ValueError):
            self.run_review("import", data=result)
        b["counterevidence"] = ["Scope disputed"]
        self.run_review("import", data=result)
        ref = self.draft("reference")
        ref.update(version="ref-1", independent=True, source="Independent count",
                   issues=[dict(id="length", clause="A", file="lib/x.py",
                                severity="high", evidence="Missing item")])
        for label in ref["labels"]:
            label.update(match="length", basis="Same item missing")
        report = self.run_review("report", "--reference", str(self.write("ref", ref)))
        self.assertEqual(report["anonymous_candidates"], packet["candidates"])
        self.assertEqual(len(report["findings"]), 3)
        self.assertTrue(all(f["severity"] == "high" for f in report["findings"]))
        metrics = report["reliability"]["adjudication"]
        self.assertEqual(metrics["severity_reductions"], 2)
        self.assertEqual(metrics["unresolved"], 1)

    def _two_notes(self):
        self.init()
        for role in ("G1B", "G2"):
            self.run_review("import", data=answer(self.export(role), [finding()]))
        report = self.run_review("report")
        a, b = [item["id"] for item in report["findings"]]

        def note(source, outcome, target=None, severity=None, counter=()):
            data = dict(format="review-note-1", author="owner", material=report["material"],
                        decision=dict(id=source, outcome=outcome, reason="Check scope",
                                      evidence="Same clause", counterevidence=list(counter),
                                      severity=severity, duplicate_of=target))
            self.run_review("append", data=data)

        return a, b, note

    def test_local_duplicates_require_confirmed_target_and_propagate_later_disputes(self):
        a, b, note = self._two_notes()
        with self.assertRaises(ValueError):
            note(a, "duplicate", b)
        note(b, "confirm", severity="critical")
        with self.assertRaises(ValueError):
            note(b, "confirm", severity="high")
        note(a, "duplicate", b)
        self.assertFalse(self.run_review("report")["unresolved"])
        note(b, "dismiss", counter=["Contradictory criterion"])
        self.assertCountEqual(self.run_review("report")["unresolved"], [a, b])

    def test_duplicate_to_lower_severity_needs_evidence(self):
        a, b, note = self._two_notes()
        note(b, "confirm", severity="low", counter=["Limited scope"])
        with self.assertRaises(ValueError):
            note(a, "duplicate", b)
        note(a, "duplicate", b, counter=["Limited scope"])
        with self.assertRaises(ValueError):
            note(b, "duplicate", a)
        self.assertFalse(self.run_review("report")["unresolved"])
        note(b, "dismiss", counter=["Contradictory criterion"])
        self.assertCountEqual(self.run_review("report")["unresolved"], [a, b])

    def test_coverage_and_readiness_do_not_depend_on_a_reference_or_votes(self):
        self._two_files()
        self.absent("G1A", "declined")
        first = answer(self.export("G1B"), [finding(), finding(claim="Wrong count")])
        first.update(status="partial")
        first["reviewer"]["isolation"].update(context="isolated", permissions="shared",
                                              model="unknown", tools="shared")
        self.run_review("import", data=first)
        second = answer(self.export("G2"))
        second.update(status="partial")
        second["inspected"]["pairs"] = [dict(clause="A", file="lib/y.py"),
                                         dict(clause="B", file="lib/x.py")]
        self.run_review("import", data=second)
        report = self.run_review("report")
        self.assertIsNone(report["reliability"])
        self.assertEqual(report["followup"]["stage"], "blocked")
        self.assertIn("G3", report["followup"]["reason"])
        self.assertIsNone(report["coverage"]["G1A"])
        self.assertIsNone(report["coverage"]["G3"])
        self.assertEqual(report["coverage"]["G1B"],
                         dict(basis="findings_only", checked_pairs=1, total_pairs=4))
        self.assertEqual(report["coverage"]["G2"],
                         dict(basis="declared_pairs", checked_pairs=2, total_pairs=4))
        text = panel._render(report)
        for detail in ("context=isolated", "permissions=shared", "model=unknown", "tools=shared"):
            self.assertIn(detail, text)
        judge = answer(self.export("G3"), [finding("B")])
        self.run_review("import", data=judge)
        ready = self.run_review("report")
        self.assertEqual(ready["followup"], dict(stage="ready_for_slate", reason=None,
                                                  candidate_count=2, independent_count=1))
        self.assertEqual(ready["coverage"]["G3"],
                         dict(basis="complete", checked_pairs=4, total_pairs=4))
        draft = self.draft("slate")
        own, = [f["id"] for f in ready["findings"] if f["role"] == "G3"]
        for row in draft["candidates"]:
            self.assertNotEqual(row["id"], own)
            row.update(approved=True, claim="Missing copies", evidence="One item",
                       reproduce="Count the array.")
        reply = answer(self.export("G3-check", "--slate", str(self.write("slate", draft))))
        self.assertEqual(self.run_review("report")["followup"]["stage"], "issued")
        reply["status"] = "partial"
        confirm, request = reply["decisions"]
        confirm.update(outcome="confirm", severity="high", reason="One is missing.",
                       evidence="Array contains one copy.")
        request.update(reason="Check whether both paths use the same library.")
        self.run_review("import", data=reply)
        report = self.run_review("report")
        self.assertEqual(report["followup"]["stage"], "recorded")
        self.assertEqual(report["coverage"]["G3-check"],
                         dict(basis="decisions_only", checked_pairs=1, total_pairs=4))
        self.assertEqual(report["roles"]["G3"]["result"], judge)
        self.assertCountEqual(report["unresolved"], [own, request["id"]])
        self.assertFalse(report["automatic_downgrades"])

    def test_no_slate_for_g3s_own_finding_or_explicitly_unavailable_followup(self):
        self.init()
        for role in ("G1A", "G1B", "G2"):
            self.absent(role)
        self.run_review("import", data=answer(self.export("G3"), [finding()]))
        status = self.run_review("report")["followup"]
        self.assertEqual(status["stage"], "blocked")
        self.assertIn("no initial candidates", status["reason"])
        self.assertEqual((status["candidate_count"], status["independent_count"]), (0, 1))
        self.absent("G3-check", "declined")
        report = self.run_review("report")
        self.assertEqual(report["followup"]["stage"], "recorded")
        self.assertIsNone(report["coverage"]["G3-check"])
        self.assertEqual(len(report["unresolved"]), 1)
