"""Independent controls for staged review, frozen evidence and duplicate judgments."""
import json
from pathlib import Path
import tempfile
import unittest

from stillonpar import panel
from test_panel import answer, case, finding


class PanelCounterexamples(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Path(temp.name) / "review"
        config = dict(case(), private_markers=["INTERNAL-CANARY"])
        with panel._session(self.store, config):
            pass

    def record(self, event, data):
        with panel._session(self.store) as (state, stream):
            panel._apply(stream, state, event, data)

    def export(self, role, slate=None):
        with panel._session(self.store) as (state, stream):
            packet = state.preview(role, slate)
            panel._apply(stream, state, "export", dict(role=role, packet=packet["id"], slate=slate))
            return packet

    def report(self, reference=None):
        with panel._session(self.store) as (state, _):
            return state.report(reference)

    def prepare(self, issue, second="G2"):
        for role in ("G1A", "G1B", "G2", "G3"):
            reported = [issue] if role in ("G1B", second) else []
            self.record("import", answer(self.export(role), reported))
        with panel._session(self.store) as (state, _):
            slate = panel.slate_template(state.material_id, state.candidates())
            ids = {f["role"]: k for k, f in state.found.items()}
        for row in slate["candidates"]:
            row.update(approved=True, claim=issue["claim"], evidence=issue["evidence"],
                       reproduce=issue["reproduce"])
        packet = self.export("G3-check", slate)
        self.first, self.second = ids["G1B"], ids[second]
        self.reply = answer(packet)
        for row in self.reply["decisions"]:
            row.update(reason="Inspect the literal", evidence=issue["evidence"])
            if row["id"] == self.first:
                row.update(outcome="confirm", severity="critical")
            else:
                row.update(outcome="duplicate", duplicate_of=self.first)
        return packet

    def amend(self, ident, outcome, **changes):
        report = self.report()
        prior = report["latest_adjudication"][ident]
        d = dict(prior["decision"], reason="Independent recheck", outcome=outcome,
                 severity=None, duplicate_of=None)
        d.update(changes)
        return dict(format="review-amendment-1", author=self.reply["reviewer"]["session"],
                    packet=self.reply["packet"], material=report["material"],
                    decision=d, supersedes=prior["digest"])

    def test_screen_entire_raw_group2_response_before_replacing_metadata(self):
        with self.assertRaises(ValueError):
            panel.screen_group2(self.store, {})
        result = answer(self.export("G2"))
        panel.screen_group2(self.store, result)
        for hint in ("internal-canary", "INTERNAL-CANARY said it worked"):
            with self.subTest(hint=hint), self.assertRaises(ValueError):
                panel.screen_group2(self.store, dict(result, reviewer=dict(tools=hint)))
        self.record("revoke", {})
        with self.assertRaises(ValueError):
            panel.screen_group2(self.store, result)

    def test_review_excludes_common_assignments_and_codex_rollout_events(self):
        for n, excerpt in enumerate((
            'COPILOT_GITHUB_TOKEN="invented-sample"',
            '{"OPENAI_API_KEY": "invented-sample"}',
            "AWS_SECRET_ACCESS_KEY=invented-sample",
            '{"type":"session_meta","payload":{"id":"invented-id"}}',
            '{"payload":{"type":"user_message","message":"invented"},"type":"event_msg"}',
        )):
            store = self.store.parent / str(n)
            config = case()
            config["files"][0]["delivered"] = excerpt
            with self.subTest(n=n), self.assertRaisesRegex(ValueError, "private"):
                with panel._session(store, config):
                    pass
            self.assertFalse(store.exists())
        config = case()
        config["files"][0]["delivered"] = "def count_tokens(): return 3"
        with panel._session(self.store.parent / "clean", config) as (state, _):
            self.assertEqual(state.preview("G2")["role"], "G2")

    def test_plain_report_explains_downgrade_and_duplicate_link(self):
        self.prepare(finding())
        for d in self.reply["decisions"]:
            if d["outcome"] == "confirm":
                d.update(severity="low", counterevidence=["Optional under section four."])
            else:
                d.update(counterevidence=["The same exception applies."])
        self.record("import", self.reply)
        text = panel._render(self.report())
        self.assertIn("confirm  low", text)
        self.assertIn("duplicate  " + self.first, text)
        self.assertIn("Optional under section four.", text)
        self.assertIn("The same exception applies.", text)

    def test_followup_instructs_prepared_reviewer_to_keep_session(self):
        packet = self.prepare(finding())
        self.assertIn("same session", packet["instructions"])
        self.assertNotIn("unique session", packet["instructions"])
        changed = dict(self.reply, reviewer=dict(self.reply["reviewer"], session="another"))
        with self.assertRaises(ValueError):
            self.record("import", changed)
        self.record("import", self.reply)

    def legacy_round(self, excerpt=None, *, protocol=1, version=None):
        # A v1 ledger has no explicit protocol field in its initial record.
        ledger = self.store / "ledger.jsonl"
        row = json.loads(ledger.read_bytes())
        row["data"].pop("protocol", None)
        if protocol != 1:
            row["data"]["protocol"] = protocol
        if version:
            row["data"]["case"]["version"] = version
        if excerpt:
            row["data"]["case"]["files"][0]["delivered"] = excerpt
        del row["digest"]
        row["digest"] = panel.digest(row)
        ledger.write_bytes(panel.encoded(row) + b"\n")
        return ledger

    def legacy_record(self, ledger, event, data):
        previous = json.loads(ledger.read_bytes().splitlines()[-1])
        row = dict(index=previous["index"] + 1, previous=previous["digest"],
                   at=previous["at"], event=event, data=data)
        row["digest"] = panel.digest(row)
        with ledger.open("ab") as stream:
            stream.write(panel.encoded(row) + b"\n")

    def test_previously_issued_review_remains_replayable(self):
        ledger = self.legacy_round()
        packet = self.prepare(finding())
        self.assertIn("Enter a unique session alias", packet["instructions"])
        self.record("import", self.reply)
        before = ledger.read_bytes()
        self.assertEqual(self.report()["roles"]["G3-check"]["result"], self.reply)
        self.assertEqual(ledger.read_bytes(), before)
        # New writes to an old store use the current rules. Old notes remain
        # inspectable, with unsupported reductions explicitly flagged.
        old = self.amend(self.second, "confirm", severity="high")
        with self.assertRaisesRegex(ValueError, "counterevidence"):
            self.record("append", old)
        self.legacy_record(ledger, "append", old)
        review = self.report()
        self.assertEqual(review["notes"][0]["note"], old)
        self.assertIn(self.second, review["legacy_gaps"])
        self.assertIn(self.second, review["unresolved"])
        self.assertIn("Legacy note needs review", panel._render(review))

    def test_old_packet_can_be_replayed_but_current_checks_block_sharing(self):
        ledger = self.legacy_round("GITHUB_TOKEN=invented-sample")
        data = json.loads(ledger.read_bytes())["data"]
        packet = panel.packet(data["case"], panel.digest(data["nonce"]), "G2", protocol=1)
        self.legacy_record(ledger, "export", dict(role="G2", packet=packet["id"], slate=None))
        self.assertEqual(self.report()["exports"]["G2"], packet["id"])
        with self.assertRaisesRegex(ValueError, "private"):
            panel.group2_preview(self.store)

    def test_protocol_two_null_delivery_retains_evidence_and_blocks_new_sharing(self):
        ledger = self.legacy_round(protocol=2, version="0" * 40)
        data = json.loads(ledger.read_bytes())["data"]
        packet = panel.packet(data["case"], panel.digest(data["nonce"]), "G2", protocol=2)
        self.assertNotIn("inspected.pairs", packet["instructions"])
        self.legacy_record(ledger, "export", dict(role="G2", packet=packet["id"], slate=None))
        other = panel.packet(data["case"], panel.digest(data["nonce"]), "G1B", protocol=2)
        self.legacy_record(ledger, "export", dict(role="G1B", packet=other["id"], slate=None))
        self.legacy_record(ledger, "import", answer(other, [finding()]))
        before = ledger.read_bytes()
        report = self.report()
        self.assertEqual(report["exports"]["G2"], packet["id"])
        self.assertIn("version", report["version_gap"])
        self.assertIn(report["version_gap"], panel._render(report))
        self.assertEqual(report["unresolved"], [report["findings"][0]["id"]])
        with self.assertRaisesRegex(ValueError, "version"):
            panel.group2_preview(self.store)
        self.assertEqual(ledger.read_bytes(), before)

    def test_amendments_respect_high_severity_inherited_from_duplicate(self):
        self.prepare(finding(severity="low"))
        self.record("import", self.reply)
        for ident in (self.first, self.second):
            with self.subTest(ident=ident), self.assertRaisesRegex(ValueError, "counterevidence"):
                self.record("append", self.amend(ident, "confirm", severity="low"))
        update = self.amend(self.second, "confirm", severity="low",
                            counterevidence=["The omitted sample is optional."])
        self.record("append", update)
        report = self.report()
        self.assertEqual(report["roles"]["G3-check"]["result"], self.reply)
        self.assertEqual(report["latest_adjudication"][self.second]["decision"], update["decision"])

    def defer_both(self, pairs):
        self.prepare(finding())
        self.reply["status"] = "partial"
        if pairs is not None:
            self.reply["inspected"]["pairs"] = [
                dict(clause=c, file="lib/x.py") for c in pairs]
        for d in self.reply["decisions"]:
            d.update(outcome="request", severity=None, duplicate_of=None)
        self.record("import", self.reply)

    def test_substantive_correction_requires_the_original_inspected_pair(self):
        self.defer_both(["B"])
        ledger = self.store / "ledger.jsonl"
        before = ledger.read_bytes()
        for update in (self.amend(self.first, "dismiss", counterevidence=["Different format."]),
                       self.amend(self.first, "confirm", severity="high")):
            with self.subTest(decision=update["decision"]["outcome"]):
                with self.assertRaisesRegex(ValueError, "inspected scope"):
                    self.record("append", update)
                self.assertEqual(ledger.read_bytes(), before)
        self.record("append", self.amend(self.first, "conflict"))
        self.assertIn(self.first, self.report()["unresolved"])

    def test_partial_followup_without_pairs_cannot_infer_inspection_from_a_request(self):
        self.defer_both(None)
        with self.assertRaisesRegex(ValueError, "inspected scope"):
            self.record("append", self.amend(self.first, "confirm", severity="high"))

    def test_confirm_an_inspected_pair_after_a_request(self):
        self.defer_both(["A"])
        self.record("append", self.amend(self.first, "confirm", severity="high"))
        self.assertEqual(self.report()["latest_adjudication"][self.first]["decision"]["outcome"],
                         "confirm")
        self.assertFalse(self.report()["legacy_gaps"])

    def test_answered_g3_request_is_history_until_a_real_dispute(self):
        self.defer_both(["A"])
        original = self.report()
        self.assertCountEqual(original["unresolved"], [self.first, self.second])
        self.record("append", self.amend(self.first, "confirm", severity="high"))
        report = self.report()
        self.assertEqual(report["roles"]["G3-check"], original["roles"]["G3-check"])
        self.assertFalse(report["dissent"])
        self.assertEqual(report["unresolved"], [self.second])
        self.record("append", self.amend(self.second, "duplicate", duplicate_of=self.first))
        self.assertFalse(self.report()["unresolved"])
        self.record("append", self.amend(self.first, "dismiss",
                                         counterevidence=["The rule changed before delivery."]))
        disputed = self.report()
        self.assertEqual(disputed["dissent"], [self.first])
        self.assertCountEqual(disputed["unresolved"], [self.first, self.second])

    def test_g3_correction_does_not_answer_an_independent_challenge(self):
        self.defer_both(["A"])
        report = self.report()
        note = dict(format="review-note-1", material=report["material"], author="maintainer",
                    decision=dict(self.amend(self.first, "request")["decision"],
                                  reason="Can you reproduce the input on Linux?"))
        self.record("append", note)
        self.record("append", self.amend(self.first, "confirm", severity="high"))
        self.assertIn(self.first, self.report()["unresolved"])
        self.assertEqual(self.report()["notes"][0]["note"], note)

    def test_legacy_gap_cannot_support_a_new_duplicate(self):
        self.defer_both([])
        old = self.amend(self.first, "confirm", severity="high")
        self.legacy_record(self.store / "ledger.jsonl", "append", old)
        note = dict(format="review-note-1", material=old["material"], author="owner",
                    decision=self.amend(self.second, "duplicate", duplicate_of=self.first)["decision"])
        with self.assertRaises(ValueError):
            self.record("append", note)

    def test_preserve_legacy_out_of_scope_correction_as_unresolved(self):
        self.defer_both([])
        ledger = self.store / "ledger.jsonl"
        old = self.amend(self.first, "dismiss", counterevidence=["Assumed optional."])
        self.legacy_record(ledger, "append", old)
        before = ledger.read_bytes()
        report = self.report()
        self.assertEqual(report["notes"][0]["note"], old)
        self.assertIn(self.first, report["legacy_gaps"])
        self.assertIn(self.first, report["unresolved"])
        self.assertIn("inspected scope", panel._render(report))
        self.assertEqual(ledger.read_bytes(), before)

    def test_g3_cannot_link_to_a_finding_outside_its_frozen_slate(self):
        packet = self.prepare(finding(), second="G3")
        self.assertEqual([c["id"] for c in packet["candidates"]], [self.first])
        self.record("import", self.reply)
        d = dict(self.reply["decisions"][0], id=self.second)
        self.record("append", dict(format="review-note-1", author="owner",
                                   material=self.report()["material"], decision=d))
        changed = self.amend(self.first, "duplicate", duplicate_of=self.second)
        with self.assertRaises(ValueError):
            self.record("append", changed)
        self.assertEqual(self.report()["latest_adjudication"][self.first]["decision"]["outcome"],
                         "confirm")

    def test_duplicate_link_needs_evidence_of_equivalence_to_score(self):
        self.prepare(finding(claim="The outer array is not an object"))
        self.record("import", self.reply)
        with panel._session(self.store) as (state, _):
            ref = panel.reference_template(state.material_id, state.found)
        issue = dict(id="count", clause="A", file="lib/x.py", evidence="One item", severity="high")
        ref.update(version="labels-1", independent=True, source="Manual control", issues=[issue])
        for target, source, errors, unresolved in [
            ("count", "count", 0, 0),
            ("count", "false_alarm", 1, 0),
            ("false_alarm", "count", 1, 0),
            ("false_alarm", "false_alarm", 0, 1),
            ("unknown", "count", 0, 1),
            ("count", "unknown", 0, 1),
        ]:
            with self.subTest(target=target, source=source):
                for label in ref["labels"]:
                    label.update(match=target if label["id"] == self.first else source,
                                 basis="Separate inspection")
                counts = self.report(ref)["reliability"]["adjudication"]
                self.assertEqual(counts["mistaken_duplicates"], errors)
                self.assertEqual(counts["unresolved"], unresolved)
                self.assertEqual(counts["false_confirmations"], int(target == "false_alarm"))
                self.assertEqual(counts["serious_dismissals"],
                                 int(target == "false_alarm" and source == "count"))

    def test_every_new_packet_explains_the_inspection_inventory(self):
        for role in ("G1A", "G1B", "G2", "G3", "G3-check"):
            with self.subTest(role=role):
                args = ([{"id": "one"}],) if role == "G3-check" else ()
                current = panel.packet(case(), "fixture", role, *args)
                old = panel.packet(case(), "fixture", role, *args, protocol=3)
                self.assertNotEqual(current["id"], old["id"])
                self.assertEqual(current["material"], old["material"])
                self.assertIn("inspected.process", current["instructions"])
                self.assertIn("event IDs" if role == "G1A" else "[]", current["instructions"])
                if role == "G3-check":
                    self.assertIn("null", current["instructions"])
                    self.assertIn("same clause", current["instructions"])
        self.assertEqual(self.report()["protocol"], 4)
