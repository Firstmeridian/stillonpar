"""Independent controls for staged review, frozen evidence and duplicate judgments."""
import json
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from uuid import UUID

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
        with panel._session(self.store, write=True) as (state, stream):
            panel._apply(stream, state, event, data)

    def export(self, role, slate=None):
        with panel._session(self.store, write=True) as (state, stream):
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

    def test_raw_screen_accepts_stubs_but_checks_explicit_blind_context(self):
        result = answer(self.export("G2"))
        for reviewer in (None, [], {"isolation": None}, {"isolation": {"context": "shared"}}):
            with self.subTest(reviewer=reviewer), self.assertRaises(ValueError):
                panel.screen_group2(self.store, dict(result, reviewer=reviewer))
        del result["reviewer"]
        panel.screen_group2(self.store, result)
        for reviewer in ({}, {"session": "unknown"}, {"isolation": {"tools": "shared"}}):
            with self.subTest(reviewer=reviewer):
                panel.screen_group2(self.store, dict(result, reviewer=reviewer))

    def test_report_compares_labels_without_changing_receipts(self):
        first = answer(self.export("G1B"))
        first["reviewer"].update(provider="test-provider", model="model-a", tools="editor")
        self.record("import", first)
        second = answer(self.export("G2"))
        second["reviewer"].update(provider="test-provider ", model="\tModel-A ", tools=" unknown ")
        self.record("import", second)
        report = self.report()
        pair, = report["comparisons"]
        self.assertEqual(pair["labels"], dict(session="different", provider="same", model="same",
                                              tools="unknown"))
        self.assertFalse(pair["independence_verified"])
        self.assertEqual(report["roles"]["G2"]["result"], second)
        self.assertEqual(report["roles"]["G2"]["digest"], panel.digest(second))

    def test_explicit_no_tools_is_meaningful_but_other_placeholders_are_missing(self):
        left, right = (answer(self.export(role)) for role in ("G1B", "G2"))
        left["reviewer"].update(provider="local", model="none", tools="none")
        for placeholder in ("N/A", "not-available", "Ｎ．Ａ．", "未知", "未提供", "N/A, TBD", "未知、待定"):
            right["reviewer"].update(provider=placeholder, model="model", tools=" NONE ")
            with self.subTest(placeholder=placeholder):
                pair, = panel.comparisons({"G1B": left, "G2": right})
                self.assertEqual(pair["labels"], dict(session="different", provider="unknown",
                                                      model="unknown", tools="same"))
        right["reviewer"]["tools"] = "editor"
        pair, = panel.comparisons({"G1B": left, "G2": right})
        self.assertEqual(pair["labels"]["tools"], "different")

    def test_new_session_placeholders_rejected_and_earlier_alias_retained(self):
        self.record("import", answer(self.export("G1B")))
        result = answer(self.export("G2"))
        for session in ("N.A.", "none", "NULL", "not_available", "Un-known", "unavailable",
                        "not_reported", "NIL", "not_collected", "TBD.NA", "NA-TBD"):
            result["reviewer"]["session"] = session
            with self.subTest(session=session), self.assertRaisesRegex(ValueError, "alias"):
                panel.validate_group2(self.store, result)
        ledger = self.store / "ledger.jsonl"
        self.legacy_record(ledger, "import", result)
        before = ledger.read_bytes()
        report = self.report()
        self.assertEqual(report["roles"]["G2"]["result"], result)
        self.assertEqual(report["comparisons"][0]["labels"]["session"], "unknown")
        self.assertIn("G2", report["legacy_gaps"])
        self.assertIn("missing session alias", report["legacy_gaps"]["G2"])
        self.assertIn("missing session alias", panel._render(report))
        self.assertEqual(ledger.read_bytes(), before)

    def uuid_slate(self, reporters=("G1B",)):
        self.external = UUID("aef07cb1-fca1-48bd-aab7-14b2706bd4bf")
        self.internal = UUID("166b3d7b-4e13-47d6-8695-90d435087121")
        for role, session in (("G1A", "first-reader"), ("G1B", str(self.internal)),
                              ("G2", self.external.hex), ("G3", "visit-G3")):
            result = answer(self.export(role), [finding()] if role in reporters else [])
            result["reviewer"]["session"] = session
            self.record("import", result)
        with panel._session(self.store) as (state, _):
            slate = panel.slate_template(state.material_id, state.candidates())
        for row in slate["candidates"]:
            row.update(approved=True, claim="Wrong length", evidence="One item", reproduce="Count")
        return slate

    def test_slate_removes_alternate_uuid_spellings_from_every_prose_field(self):
        slate = self.uuid_slate()
        row, = slate["candidates"]
        for field, alias in (("claim", self.internal.hex), ("evidence", self.internal.hex.upper()),
                             ("reproduce", "{" + str(self.external) + "}"),
                             ("counterevidence", self.external.urn.upper())):
            leaked = f"Reported by {alias}."
            altered = dict(row, **{field: [leaked] if field == "counterevidence" else leaked})
            with self.subTest(field=field), panel._session(self.store) as (state, _):
                with self.assertRaisesRegex(ValueError, "reviewer aliases"):
                    state.preview("G3-check", dict(slate, candidates=[altered]))
        row.update(claim="Check firstreader and first.reader", evidence=self.internal.hex + "a",
                   counterevidence=[str(UUID(int=self.external.int + 1))])
        self.export("G3-check", slate)
        self.assertFalse(self.report()["legacy_gaps"])

    def test_legacy_exposed_slate_replays_but_cannot_be_issued_again(self):
        slate = self.uuid_slate()
        row, = slate["candidates"]
        row["claim"] = "Reported by " + self.internal.hex
        with panel._session(self.store) as (state, _):
            original = state.candidates()[row["id"]]
            candidate = {key: value for key, value in row.items() if key != "approved"}
            candidate.update({key: original[key] for key in ("clause", "file", "severity")})
            packet = panel.packet(state.case, panel.digest(state.nonce), "G3-check", [candidate])
        ledger = self.store / "ledger.jsonl"
        self.legacy_record(ledger, "export",
                           dict(role="G3-check", packet=packet["id"], slate=slate))
        before = ledger.read_bytes()
        with self.subTest("reissue"), panel._session(self.store) as (state, _):
            with self.assertRaisesRegex(ValueError, "reviewer aliases"):
                state.preview("G3-check")
        self.assertEqual(ledger.read_bytes(), before)
        reply = answer(packet)
        reply["decisions"][0].update(outcome="confirm", severity="high",
                                     reason="Count", evidence="One")
        self.legacy_record(ledger, "import", reply)
        before = ledger.read_bytes()
        report = self.report()
        self.assertEqual(report["exports"]["G3-check"], packet["id"])
        self.assertEqual(report["roles"]["G3-check"]["result"], reply)
        self.assertIn(row["id"], report["legacy_gaps"])
        self.assertIn("alias", report["legacy_gaps"][row["id"]])
        self.assertIn("alias", panel._render(report))
        self.assertIn(row["id"], report["unresolved"])
        self.assertEqual(ledger.read_bytes(), before)

    def test_dependent_duplicates_inherit_a_gap_on_their_confirmation(self):
        slate = self.uuid_slate(("G1A", "G1B", "G2"))
        target = slate["candidates"][0]
        target["claim"] += " reported by " + self.external.urn
        with panel._session(self.store) as (state, _):
            packet = state.preview("G3-check", slate, replay=True)
        ledger = self.store / "ledger.jsonl"
        self.legacy_record(ledger, "export",
                           dict(role="G3-check", packet=packet["id"], slate=slate))
        self.reply = reply = answer(packet)
        for d in reply["decisions"]:
            d.update(reason="Inspect list", evidence="One element")
            if d["id"] == target["id"]:
                d.update(outcome="confirm", severity="high")
            else:
                d.update(outcome="duplicate", duplicate_of=target["id"])
        self.legacy_record(ledger, "import", reply)
        before = ledger.read_bytes()
        report = self.report()
        self.assertEqual(list(report["legacy_gaps"]), [target["id"]])
        dependency = next(d for d in reply["decisions"] if d["outcome"] == "duplicate")
        local = dict(format="review-note-1", author="owner", material=report["material"],
                     decision=dict(dependency, reason="Another check"))
        with self.subTest("prior dispositions"):
            self.assertCountEqual(report["unresolved"], [r["id"] for r in slate["candidates"]])
        with self.subTest("new local link"), self.assertRaisesRegex(ValueError, "unresolved"):
            self.record("append", local)
        with self.subTest("new linked amendment"), self.assertRaisesRegex(ValueError, "unresolved"):
            self.record("append", self.amend(dependency["id"], "duplicate",
                                             duplicate_of=target["id"]))
        self.assertEqual(ledger.read_bytes(), before)
        self.legacy_record(ledger, "append", local)
        after = self.report()
        self.assertEqual(after["unresolved"], report["unresolved"])
        self.assertEqual(after["notes"][0]["note"], local)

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

    def legacy_round(self, excerpt=None, *, protocol=1, version=None, process=None):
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
        if process:
            row["data"]["case"]["process"][0]["text"] = process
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
        packet = panel.packet(data["case"], panel.digest(data["nonce"]), "G2",
                              protocol=1, replay=True)
        self.legacy_record(ledger, "export", dict(role="G2", packet=packet["id"], slate=None))
        self.assertEqual(self.report()["exports"]["G2"], packet["id"])
        with self.assertRaisesRegex(ValueError, "private"):
            panel.group2_preview(self.store)
        self.assertFalse(self.report()["allow_external"])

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

    def test_historical_amendment_cannot_close_a_request_with_internal_material(self):
        excerpt = "A previous draft required a single copy."
        ledger = self.legacy_round(protocol=6, process=excerpt)
        self.defer_both(["A"])
        correction = self.amend(self.first, "dismiss", counterevidence=[excerpt.upper()])
        with self.assertRaisesRegex(ValueError, "internal process"):
            self.record("append", correction)
        self.legacy_record(ledger, "append", correction)
        before = ledger.read_bytes()
        report = self.report()
        self.assertEqual(report["roles"]["G3-check"]["result"], self.reply)
        self.assertEqual(report["latest_adjudication"][self.first]["decision"], correction["decision"])
        self.assertIn(self.first, report["unresolved"])
        self.assertIn("internal process", report["legacy_gaps"][self.first])
        self.assertEqual(ledger.read_bytes(), before)

    def test_copy_in_a_historical_confirmation_reopens_dependent_duplicates(self):
        excerpt = "A previous draft required a single copy."
        ledger = self.legacy_round(protocol=6, process=excerpt)
        self.defer_both(["A"])
        copied = self.amend(self.first, "confirm", severity="high", evidence=excerpt.replace(" ", "  "))
        self.legacy_record(ledger, "append", copied)
        link = self.amend(self.second, "duplicate", duplicate_of=self.first)
        pending = ledger.read_bytes()
        with self.assertRaisesRegex(ValueError, "unresolved evidence"):
            self.record("append", link)
        self.assertEqual(ledger.read_bytes(), pending)
        self.legacy_record(ledger, "append", link)
        before = ledger.read_bytes()
        report = self.report()
        self.assertEqual(set(report["unresolved"]), {self.first, self.second})
        self.assertNotIn("evidence_gaps", report)
        self.assertEqual(report["roles"]["G3-check"]["result"], self.reply)
        self.assertEqual(ledger.read_bytes(), before)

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

    def test_new_material_requires_an_effective_rule_but_keeps_literal_source(self):
        for key in ("requirements", "rules", "clauses", "checks"):
            source = case()
            if key == "clauses":
                source["clauses"][0]["text"] = "TBD"
            elif key == "checks":
                source["checks"] = ["unknown"]
            else:
                source[key] = "NIL"
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "placeholder"):
                panel.material(source)
        source = case()
        source["files"][0]["delivered"] = "null"
        source["checks"] = []
        self.assertEqual(panel.material(source)["files"][0]["delivered"], "null")

    def test_process_excerpts_need_context_before_starting_a_round(self):
        config = case()
        for i, marker in enumerate(("TBD", "N/A", "not\ncollected", "未记录", "\u2800")):
            with self.subTest(marker=marker):
                store = self.store.parent / f"draft-{i}"
                config["process"][0]["text"] = marker
                with self.assertRaisesRegex(ValueError, "placeholder"), panel._session(store, config):
                    pass
                self.assertFalse(store.exists())
        config["process"][0]["text"] = 'The tool printed the literal "N/A".'
        with panel._session(self.store.parent / "valid", config) as (state, _):
            self.assertEqual(state.preview("G1A")["process"], config["process"])
            self.assertEqual(state.material_id, self.report()["material"])
            self.assertFalse(state.evidence_gaps)

    def test_absence_requires_an_explanation_without_filling_the_slot_on_error(self):
        ledger = self.store / "ledger.jsonl"
        before = ledger.read_bytes()
        for role, reason in zip(panel.ROLES, ("N/A", "TBD", "未记录", "not_collected", "\u2800")):
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, "placeholder"):
                self.record("absent", dict(role=role, status="declined", reason=reason))
        self.assertEqual(ledger.read_bytes(), before)
        reason = 'The reviewer declined and returned only "N/A".'
        self.record("absent", dict(role="G2", status="declined", reason=reason))
        report = self.report()
        self.assertEqual(report["roles"]["G2"]["reason"], reason)
        self.assertIsNone(report["coverage"]["G2"])
        self.assertNotIn("evidence_gaps", report)

    def test_replay_retains_old_process_and_absence_placeholders_with_warnings(self):
        ledger = self.store / "ledger.jsonl"
        original = ledger.read_bytes()
        material = self.report()["material"]
        for protocol in range(1, panel.CURRENT_PROTOCOL + 1):
            with self.subTest(protocol=protocol):
                ledger.write_bytes(original)
                self.legacy_round(protocol=protocol, process="TBD")
                data = json.loads(ledger.read_bytes())["data"]
                packet = panel.packet(data["case"], panel.digest(data["nonce"]), "G1A",
                                      protocol=protocol, replay=True)
                self.legacy_record(ledger, "export", dict(role="G1A", packet=packet["id"], slate=None))
                reply = answer(packet, [finding()])
                self.legacy_record(ledger, "import", reply)
                self.legacy_record(ledger, "absent", dict(role="G2", status="declined", reason="N/A"))
                before = ledger.read_bytes()
                report = self.report()
                self.assertEqual(report["material"], material)
                self.assertEqual(report["exports"]["G1A"], packet["id"])
                self.assertEqual(report["roles"]["G1A"]["result"], reply)
                self.assertEqual(report["roles"]["G2"]["reason"], "N/A")
                self.assertIsNone(report["coverage"]["G2"])
                self.assertEqual(set(report.get("evidence_gaps", {})), {"process", "G2"})
                self.assertIn("placeholder", panel._render(report))
                self.assertFalse(report["allow_external"])
                with self.assertRaisesRegex(ValueError, "incomplete evidence"):
                    self.export("G1B")
                self.assertEqual(ledger.read_bytes(), before)

    def test_incomplete_first_reading_cannot_unlock_candidates(self):
        for role in ("G1A", "G1B", "G2", "G3"):
            result = answer(self.export(role), [finding()] if role == "G1B" else [])
            fields = [("summary",)]
            if role == "G3":
                fields += [("understanding", 1, k) for k in ("interpretation", "observed")]
            if role == "G1A":
                fields.append(("process_checks", 0, "reason"))
            if role == "G1B":
                fields += [("findings", 0, k) for k in ("evidence", "claim", "reproduce")]
            for path in fields:
                for gap in ("N/A", "未采集", "\u2800", "not_collected"):
                    with self.subTest(role=role, field=path, gap=gap):
                        bad = deepcopy(result)
                        row = bad
                        for part in path[:-1]:
                            row = row[part]
                        row[path[-1]] = gap
                        with self.assertRaises(ValueError):
                            self.record("import", bad)
                        self.assertEqual(self.report()["roles"][role]["status"], "missing")
            result["summary"] = "数组\n  one item\t[1]"
            result["reviewer"].update(model="unknown", tools="none")
            self.record("import", result)
        with panel._session(self.store) as (state, _):
            self.assertEqual(len(state.candidates()), 1)

    def test_missing_slate_evidence_and_placeholders_in_decisions(self):
        slate = self.uuid_slate()
        row, = slate["candidates"]
        for key in ("claim", "evidence", "reproduce", "counterevidence"):
            bad = dict(row, **{key: ["N/A"] if key == "counterevidence" else "N/A"})
            with self.subTest(key=key), panel._session(self.store) as (state, _):
                with self.assertRaises(ValueError):
                    state.preview("G3-check", dict(slate, candidates=[bad]))
        reply = answer(self.export("G3-check", slate))
        d, = reply["decisions"]
        d.update(outcome="dismiss", reason="Earlier rule", evidence="Array output",
                 counterevidence=["Initial draft said one copy"])
        for key in ("reason", "evidence", "counterevidence"):
            for gap in ("Ｎ．Ａ．", "未报告", "\u2800", "not\ncollected"):
                with self.subTest(key=key, gap=gap):
                    bad = dict(d, **{key: [gap] if key == "counterevidence" else gap})
                    with self.assertRaises(ValueError):
                        self.record("import", dict(reply, decisions=[bad]))
        d.update(outcome="request", reason="Need the effective draft", evidence="", counterevidence=[])
        self.record("import", reply)
        self.assertEqual(self.report()["unresolved"], [d["id"]])

    def test_joined_placeholders_cannot_support_a_serious_dismissal(self):
        slate = self.uuid_slate()
        reply = answer(self.export("G3-check", slate))
        decision, = reply["decisions"]
        decision.update(outcome="dismiss", reason="Earlier rule", evidence="Inspect the returned array")
        ledger = self.store / "ledger.jsonl"
        before = ledger.read_bytes()
        for joined in ("N/A, TBD", "N/A / N/A", "未知，待定", "未报告、TBD", "N/A | TBD",
                       "N/A (not collected)", "N/A (not applicable)", "N/A or TBD",
                       "N/A: not collected", "未采集（待定）",
                       "N/A — not available", "Not collected - N/A", "N/A + N/A",
                       "not collected; pending", "N/A\tTBD", "TBD\nN/A, N/A"):
            with self.subTest(joined=joined):
                decision["counterevidence"] = [joined]
                with panel._session(self.store) as (state, _), self.assertRaisesRegex(ValueError, "placeholder"):
                    state.check_reply("G3-check", reply)
                self.assertEqual(ledger.read_bytes(), before)
        decision["counterevidence"] = ['The returned array contains the literals "N/A, TBD".']
        self.record("import", reply)
        self.assertEqual(self.report()["unresolved"], [])

    def test_old_grouped_dismissal_keeps_the_original_finding_open(self):
        ledger = self.store / "ledger.jsonl"
        slate = self.uuid_slate()
        reply = answer(self.export("G3-check", slate))
        decision, = reply["decisions"]
        decision.update(outcome="dismiss", reason="Earlier rule", evidence="Verify the count",
                        counterevidence=["N/A, TBD"])
        self.legacy_record(ledger, "import", reply)
        before = ledger.read_bytes()
        report = self.report()
        self.assertEqual(report["roles"]["G3-check"]["result"], reply)
        self.assertEqual(report["unresolved"], [decision["id"]])
        self.assertIn("G3-check", report["evidence_gaps"])
        self.assertIsNone(self.report({"format": "invalid"})["reliability"])
        self.assertEqual(ledger.read_bytes(), before)

    def test_old_joined_material_is_readable_but_cannot_supply_a_new_packet(self):
        ledger = self.store / "ledger.jsonl"
        row = json.loads(ledger.read_bytes())
        old = row["data"]["case"]
        old["checks"] = ["未提供，待定"]
        del row["digest"]
        ledger.write_bytes(panel.encoded(dict(row, digest=panel.digest(row))) + b"\n")
        before = ledger.read_bytes()
        self.assertIn("material", self.report().get("evidence_gaps", {}))
        self.assertFalse(self.report()["allow_external"])
        with self.assertRaisesRegex(ValueError, "evidence"):
            self.export("G2")
        self.assertEqual(ledger.read_bytes(), before)
        with self.assertRaisesRegex(ValueError, "placeholder"):
            panel.material(old)
        # Protocol 6 already refused a single placeholder in public checks.
        old["checks"] = ["N/A"]
        with self.assertRaisesRegex(ValueError, "placeholder"):
            panel.material(old, protocol=6, replay=True)

    def test_placeholder_cannot_amend_or_add_a_note(self):
        self.prepare(finding())
        self.record("import", self.reply)
        amendment = self.amend(self.first, "dismiss", counterevidence=["not_collected"])
        note = dict(format="review-note-1", author="local", material=amendment["material"],
                    decision=amendment["decision"])
        for record in (amendment, note):
            with self.subTest(fmt=record["format"]), self.assertRaises(ValueError):
                self.record("append", record)
        self.assertFalse(self.report()["notes"])

    def test_legacy_amendment_gap_is_separate_from_first_result(self):
        ledger = self.legacy_round(protocol=5)
        self.prepare(finding())
        self.record("import", self.reply)
        old = self.report()["roles"]["G3-check"]
        amendment = self.amend(self.first, "confirm", severity="critical", reason="N/A")
        self.legacy_record(ledger, "append", amendment)
        before = ledger.read_bytes()
        report = self.report()
        self.assertEqual(report["roles"]["G3-check"], old)
        self.assertEqual(set(report["unresolved"]), {self.first, self.second})
        self.assertIn("placeholder", report["legacy_gaps"][self.first])
        linked = self.amend(self.second, "duplicate", duplicate_of=self.first, reason="Same issue")
        with self.assertRaisesRegex(ValueError, "unresolved evidence"):
            self.record("append", linked)
        self.assertEqual(ledger.read_bytes(), before)

    def test_legacy_missing_g3_reading_never_unlocks_a_new_slate(self):
        ledger = self.legacy_round(protocol=5)
        for role in ("G1A", "G1B", "G2"):
            self.record("import", answer(self.export(role), [finding()] if role == "G1B" else []))
        old = answer(self.export("G3"))
        old["understanding"][0]["interpretation"] = "N/A"
        self.legacy_record(ledger, "import", old)
        before = ledger.read_bytes()
        with panel._session(self.store) as (state, _), self.assertRaisesRegex(ValueError, "evidence"):
            state.candidates()
        self.assertIn("G3", self.report()["evidence_gaps"])
        self.assertFalse(self.report()["allow_external"])
        self.assertEqual(ledger.read_bytes(), before)

    def test_placeholder_reference_cannot_score_supported_or_clean_sites(self):
        self.prepare(finding())
        self.record("import", self.reply)
        with panel._session(self.store) as (state, _):
            ref = panel.reference_template(state.material_id, state.found)
        loc = dict(file="lib/x.py", evidence="One value\n[1]")
        ref.update(version="v1", source="Inspection", independent=True,
                   issues=[dict(id="count", clause="A", severity="high", **loc)],
                   clean=[dict(clause="B", file=loc["file"], evidence="Valid JSON")])
        for label in ref["labels"]:
            label.update(basis="Count in the literal", match="count")
        for version in (1, 2):
            if version == 2:
                ref.update(format="review-reference-2", issues=[
                    dict(id="count", clause="A", severity="high", locations=[loc])])
            self.assertEqual(self.report(ref)["reliability"]["initial"]["G1B"]["hits"], 1)
            for section, key in [(ref, "source"), (ref, "version"), (ref["labels"][0], "basis"),
                                 (ref["clean"][0], "evidence"),
                                 (ref["issues"][0] if version == 1 else loc, "evidence")]:
                original = section[key]
                for value in ("not_collected", "N/A, TBD", "未知、待定", "N/A (not applicable)"):
                    section[key] = value
                    with self.subTest(version=version, key=key, value=value), self.assertRaises(ValueError):
                        self.report(ref)
                section[key] = original

    def test_previously_missing_evidence_is_retained_and_reopens_dependent_findings(self):
        ledger = self.legacy_round(protocol=5)
        self.prepare(finding())
        target, = [d for d in self.reply["decisions"] if d["id"] == self.first]
        target["evidence"] = "N/A"
        self.legacy_record(ledger, "import", self.reply)
        original = ledger.read_bytes()
        report = self.report()
        self.assertEqual(report["roles"]["G3-check"]["result"], self.reply)
        self.assertEqual(set(report["unresolved"]), {self.first, self.second})
        self.assertIn("G3-check", report["evidence_gaps"])
        self.assertIn("placeholder", panel._render(report))
        self.assertIsNone(self.report({"format": "invalid"})["reliability"])
        self.assertEqual(ledger.read_bytes(), original)

    def test_every_new_packet_explains_the_inspection_inventory(self):
        for role in ("G1A", "G1B", "G2", "G3", "G3-check"):
            with self.subTest(role=role):
                args = ([{"id": "one"}],) if role == "G3-check" else ()
                current = panel.packet(case(), "fixture", role, *args)
                old = panel.packet(case(), "fixture", role, *args, protocol=3)
                prior = panel.packet(case(), "fixture", role, *args, protocol=4)
                latest = panel.packet(case(), "fixture", role, *args, protocol=5)
                self.assertNotEqual(latest["id"], current["id"])
                self.assertIn("N/A", current["instructions"])
                self.assertNotIn("N/A", latest["instructions"])
                self.assertEqual(current["material"], prior["material"])
                self.assertNotEqual(prior["id"], current["id"])
                self.assertIn("ASCII", current["instructions"])
                self.assertIn("unknown", current["instructions"])
                if role != "G1A":
                    self.assertIn("shared context", current["instructions"])
                self.assertNotEqual(current["id"], old["id"])
                self.assertEqual(current["material"], old["material"])
                self.assertIn("inspected.process", current["instructions"])
                self.assertIn("event IDs" if role == "G1A" else "[]", current["instructions"])
                if role == "G3-check":
                    self.assertIn("null", current["instructions"])
                    self.assertIn("same clause", current["instructions"])
        self.assertEqual(self.report()["protocol"], 6)

    def test_process_only_excerpts_stay_out_of_common_material_and_blind_replies(self):
        for index, (internal, leaked) in enumerate((
                ("The reserved code was blue", "THE RESERVED CODE WAS BLUE"),
                ("The reserved code was blue", "I saw the reserved  CODE\nwas blue."),
                ("XQ-94", "XQ-94"),
                ("XQ-94", "ＸＱ-94"))):
            with self.subTest(index=index):
                config = case()
                config["process"][0]["text"] = internal
                config["clauses"][0]["text"] = leaked
                store = self.store.parent / f"unsafe-{index}"
                with self.assertRaisesRegex(ValueError, "internal"):
                    with panel._session(store, config):
                        pass
                self.assertFalse(store.exists())
                config["clauses"][0]["text"] = "Keep both items."
                self.store = self.store.parent / f"private-{index}"
                with panel._session(self.store, config):
                    pass
                self.assertEqual(self.export("G1A")["process"][0]["text"], internal)
                response = answer(self.export("G2"))
                exposed = dict(response, summary=leaked)
                with self.assertRaises(ValueError):
                    panel.screen_group2(self.store, exposed)
                with self.assertRaises(ValueError):
                    self.record("import", exposed)
                self.record("import", response)
                self.assertEqual(self.report()["roles"]["G2"]["result"], response)

    def test_raw_group2_invalid_metadata_cannot_disappear_in_adapter_projection(self):
        self.export("G2")
        original = self.report()
        for metadata in ({"session": []}, {"session": False}, {"extra": "discarded"},
                         {"isolation": {"permission": "shared"}},
                         {"isolation": {"tools": " Shared "}},
                         {"isolation": {"model": True}},
                         {"isolation": {"permissions": None}}):
            with self.subTest(metadata=metadata), self.assertRaises(ValueError):
                panel.screen_group2(self.store, {"reviewer": metadata})
        for key in ("permissions", "model", "tools"):
            panel.screen_group2(self.store, {"reviewer": {"isolation": {key: "shared"}}})
        self.assertEqual(self.report(), original)

    def test_anonymous_slate_cannot_name_roles_or_include_a_folded_private_marker(self):
        slate = self.uuid_slate()
        row, = slate["candidates"]
        for key, leak in (("claim", "Group 1A"), ("evidence", "group 2"),
                          ("claim", "Ｇ１Ｂ"), ("reproduce", "Ｇ３"),
                          ("evidence", "ＩＮＴＥＲＮＡＬ-CANARY"),
                          ("counterevidence", str(self.external).replace("a", "ａ"))):
            exposed = "Reported by " + leak
            edited = dict(row, **{key: [exposed] if key == "counterevidence" else exposed})
            with self.subTest(key=key, leak=leak), panel._session(self.store) as (state, _):
                with self.assertRaises(ValueError):
                    state.preview("G3-check", dict(slate, candidates=[edited]))
        row["counterevidence"] = ["Grouping by count could explain the first value."]
        self.assertEqual(self.export("G3-check", slate)["candidates"][0]["counterevidence"],
                         row["counterevidence"])

    def test_reused_session_on_old_ledger_blocks_new_slate_and_independent_credit(self):
        ledger = self.legacy_round(protocol=3)
        shared = UUID("970b2fc9-c59d-4883-ba3b-ec81d497fe1d")
        for role in ("G1A", "G1B", "G3", "G2"):
            response = answer(self.export(role), [finding()] if role == "G2" else [])
            if role == "G1B":
                response["reviewer"]["session"] = str(shared)
            if role == "G2":
                response["reviewer"]["session"] = shared.hex
                self.legacy_record(ledger, "import", response)
            else:
                self.record("import", response)
        before = ledger.read_bytes()
        with panel._session(self.store) as (state, _):
            ref = panel.reference_template(state.material_id, state.found)
            ref.update(version="ref-1", source="Independent count", independent=True, issues=[
                dict(id="count", clause="A", file="lib/x.py", severity="high", evidence="One item")])
            ref["labels"][0].update(match="count", basis="Only one item.")
            with self.subTest("new slate"), self.assertRaises(ValueError):
                state.candidates()
            # Simulate an old operator continuing the round under the previous rules.
            slate = panel.slate_template(state.material_id, state.candidates(replay=True))
            slate["candidates"][0].update(approved=True, claim="Count", evidence="One item",
                                           reproduce="Check the array.")
            packet = state.preview("G3-check", slate, replay=True)
        report = self.report(ref)
        self.assertEqual(report["roles"]["G2"]["result"], response)
        self.assertIn("G2", report["legacy_gaps"])
        with self.subTest("no independent credit"):
            self.assertIsNone(report["reliability"])
        with self.subTest("no sharing"):
            self.assertFalse(report["allow_external"])
        self.assertEqual(before, ledger.read_bytes())
        self.legacy_record(ledger, "export",
                           dict(role="G3-check", packet=packet["id"], slate=slate))
        decision = answer(packet)
        decision["decisions"][0].update(outcome="confirm", severity="high",
                                         evidence="One item", reason="Count is too low.")
        self.legacy_record(ledger, "import", decision)
        before = ledger.read_bytes()
        retained = self.report(ref)
        self.assertEqual(retained["roles"]["G3-check"]["result"], decision)
        self.assertEqual(retained["unresolved"], [decision["decisions"][0]["id"]])
        self.assertIsNone(retained["reliability"])
        self.assertEqual(before, ledger.read_bytes())

    def test_historical_role_disclosure_cannot_earn_blind_adjudication_credit(self):
        ledger = self.legacy_round(protocol=4)
        slate = self.uuid_slate()
        row, = slate["candidates"]
        row["counterevidence"] = ["Group 1B could have misread the count."]
        with panel._session(self.store) as (state, _):
            packet = state.preview("G3-check", slate, replay=True)
            ref = panel.reference_template(state.material_id, state.found)
        self.legacy_record(ledger, "export",
                           dict(role="G3-check", packet=packet["id"], slate=slate))
        reply = answer(packet)
        reply["decisions"][0].update(outcome="confirm", severity="high", reason="Missing copy.",
                                      evidence="The array length is one.")
        self.legacy_record(ledger, "import", reply)
        ref.update(version="ref-1", source="Independent count", independent=True, issues=[
            dict(id="count", clause="A", file="lib/x.py", severity="high", evidence="One item")])
        ref["labels"][0].update(match="count", basis="Only one item.")
        before = ledger.read_bytes()
        report = self.report(ref)
        self.assertEqual(report["roles"]["G3-check"]["result"], reply)
        self.assertEqual(report["reliability"]["initial"]["G1B"]["hits"], 1)
        self.assertIsNone(report["reliability"]["adjudication"])
        self.assertIn(row["id"], report["legacy_gaps"])
        self.assertIn(row["id"], report["unresolved"])
        self.assertEqual(ledger.read_bytes(), before)

    def test_packet_builder_obeys_case_permission_and_common_material_controls(self):
        config = case()
        config["allow_external"] = False
        with self.subTest("permission"), self.assertRaisesRegex(ValueError, "external"):
            panel.packet(config, "scope", "G2")
        self.assertEqual(panel.packet(config, "scope", "G1B")["role"], "G1B")
        config["allow_external"] = True
        self.assertEqual(panel.packet(config, "scope", "G2")["material"],
                         panel.packet(config, "scope", "G1B")["material"])
        config["files"][0]["delivered"] = "INTERNAL-CANARY said it WORKED"
        for role in ("G1A", "G1B", "G2", "G3"):
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, "internal"):
                panel.packet(config, "scope", role)
        config["files"][0]["delivered"] = "client_secret='example'"
        with self.assertRaisesRegex(ValueError, "private"):
            panel.packet(config, "scope", "G2")

    def test_previous_private_overlap_can_be_read_but_never_reissued(self):
        ledger = self.legacy_round("ＩＮＴＥＲＮＡＬ-CANARY said it WORKED", protocol=5)
        with panel._session(self.store) as (state, _):
            old = state.preview("G2", replay=True)
        self.legacy_record(ledger, "export", dict(role="G2", packet=old["id"], slate=None))
        before = ledger.read_bytes()
        report = self.report()
        self.assertEqual(report["exports"]["G2"], old["id"])
        self.assertFalse(report["allow_external"])
        self.assertIn("material", report["evidence_gaps"])
        with self.assertRaises(ValueError):
            panel.group2_preview(self.store)
        self.assertEqual(ledger.read_bytes(), before)
