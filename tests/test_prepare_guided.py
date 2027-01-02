"""First-use preparation with no hand editing, on disposable local evidence."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from stillonpar.cli import parser, run
from test_command import ROOT, invoke
from test_prepare import read, write


class GuidedPreparation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.demo = Path(tmp.name) / "demo"
        subprocess.run([sys.executable, "-I", ROOT / "acceptance/demo.py", cls.demo], check=True)
        cls.archive = next(e for e in read(cls.demo / "review.json")["entries"] if e["id"] == "archive")
        cls.d, cls.n = (cls.archive["observations"][s]["version"] for s in "DN")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = shutil.copytree(self.demo, Path(tmp.name) / "private")
        self.files = ["--index", "codex/index.json"]
        self.repo = ["--repo", "repo"]

    def cli(self, *command, error=False):
        p = invoke(self.root, *command, "--format", "json")
        self.assertEqual(p.returncode, 2 if error else 0, p.stderr or p.stdout)
        self.assertNotIn("Traceback", p.stderr)
        if error:
            self.assertFalse(p.stdout)
            self.assertNotIn("private-value", p.stderr)
            return p.stderr
        return json.loads(p.stdout)

    def prepare(self, action, *args, **kwargs):
        return self.cli("prepare", action, *self.repo, *args, **kwargs)

    def approve(self, name="draft", output="approved"):
        options = (*self.files, "--input", name + ".json")
        preview = self.prepare("approve", *options)
        self.assertFalse((self.root / (output + ".json")).exists())
        self.prepare("approve", *options, "--confirm", preview["confirmation"],
                     "--out", output + ".json")
        return preview

    def edit_message(self, page, text):
        path = self.root / "codex" / f"page-{page}.json"
        data = read(path)
        data["data"][0]["items"][0]["content"][0]["text"] = text
        write(path, data)

    def test_context_keeps_a_cross_midnight_support_but_ranks_only_matches(self):
        path = self.root / "codex/index.json"
        first, second = read(path), read(path)
        first["pages"] = first["pages"][1:]
        first["pages"][0]["params"].pop("cursor")
        second["pages"] = second["pages"][:1]
        second["pages"][0]["params"]["threadId"] = "independent"
        write(path, first)
        write(path.with_name("other.json"), second)
        self.files += ["--index", "codex/other.json"]
        self.edit_message(2, "private-value")
        args = (*self.files, "--timezone", "Asia/Taipei", "--since", "2026-12-29",
                "--until", "2026-12-30", "--contains", "tags")
        listing = self.prepare("list", *args, "--context", "--include-text")
        older, newer = listing["turns"]
        self.assertEqual(listing["matches"], 1)
        self.assertFalse(older["matched"])
        self.assertTrue(newer["matched"])
        self.assertNotIn("private-value", json.dumps(listing))
        self.assertTrue(newer["preview"])
        self.assertTrue(newer["candidate_local"].startswith("2026-12-29T00:01:10"))
        self.assertTrue(older["candidate_local"].startswith("2026-12-28T23:55:45"))
        self.assertEqual(listing["git_candidates"][0]["id"], self.d)
        single = self.prepare("list", *args, "--session", newer["session"], "--context")
        self.assertEqual([t["token"] for t in single["turns"]], [newer["token"]])
        old = self.prepare("list", *args, "--session", older["session"], "--context")
        self.assertEqual(old["matches"], 0)
        self.assertEqual(old["git_candidates"], [])
        self.prepare("list", *self.files, "--session", "stale", error=True)
        self.prepare("draft", *self.files, "--turn", older["token"], "--turn", newer["token"],
                     "--manual", "U1", "intent", "--expect", "U2", "tags", '["A","A"]',
                     "--missing", "D", "lost workspace edits", "--out", "draft.json")
        preview, = self.approve()["entries"]
        self.assertEqual(preview["source"], "U2")
        self.assertEqual([t["token"] for t in preview["turns"]], [older["token"], newer["token"]])
        self.assertIsNone(preview["versions"]["D"])
        self.assertNotIn("private-value", json.dumps(preview))

    def test_boolean_and_null_suggestions_are_typed_private_candidates(self):
        self.edit_message(2, "ready=true retired=null ignored=falsehood decimal=1.5")
        self.edit_message(1, "secret_key=true test=false")
        self.prepare("draft", *self.files, "--all-turns", "--suggest", "--out", "draft.json")
        row, = read(self.root / "draft.json")["entries"]
        rules = row["requirements"]
        self.assertEqual([r["field"] for r in rules], ["ready", "retired", "test"])
        for r, value in zip(rules, [True, None, False]):
            self.assertIs(r["value"], value)
            self.assertEqual(r["check"], "json_equals")
            self.assertIs(r["approved"], False)
        self.assertNotIn("secret_key", json.dumps(row))

    def test_preview_never_labels_a_draft_as_approved(self):
        self.prepare("draft", *self.files, "--all-turns", "--expect", "U1", "version", "1",
                     "--out", "draft.json")
        args = ("approve", *self.files, "--input", "draft.json", "--include-text")
        preview = self.prepare(*args)
        self.assertIs(preview["saved"], False)
        self.assertIs(preview["entries"][0]["requirements"][0]["approved"], False)
        display = invoke(self.root, "prepare", *args, *self.repo)
        self.assertIn("Preview only", display.stdout)
        result = self.prepare(*args, "--confirm", preview["confirmation"], "--out", "approved.json")
        self.assertIs(result["saved"], True)
        self.assertIs(result["entries"][0]["requirements"][0]["approved"], True)
        self.assertIs(read(self.root / "draft.json")["entries"][0]["requirements"][0]["approved"], False)

    def test_typed_literals_remain_unapproved_and_retain_manual_gaps(self):
        self.edit_message(2, "ready=true retired=null values=[1,1] old=2")
        self.edit_message(1, "withdraw old. Keep the external check.")
        self.prepare("draft", *self.files, "--all-turns", "--id", "one",
                     "--expect", "U1", "ready", "true", "--expect", "U1", "retired", "null",
                     "--expect", "U1", "values", "[1,1]", "--expect", "U1..U2", "old", "2",
                     "--manual", "U2", "external", "--map", "D=" + self.d,
                     "--missing", "N", "review postponed", "--out", "draft.json")
        candidate, = read(self.root / "draft.json")["entries"]
        self.assertEqual(candidate["kind"], "candidate")
        rules = candidate["requirements"]
        self.assertEqual([r["check"] for r in rules],
                         ["json_equals", "json_equals", "sequence_equals", "integer_equals", "manual"])
        self.assertTrue(all(r["approved"] is False for r in rules))
        self.assertIsNone(rules[1]["value"])
        self.assertEqual(rules[3]["until"], "U2")
        self.assertEqual(candidate["versions"]["N"], {"kind": "unknown", "reason": "review postponed"})
        preview = self.approve()
        self.assertNotIn("retired", json.dumps(preview))
        case, = self.cli("audit", *self.repo, *self.files, "--input", "approved.json")["cases"]
        self.assertEqual(case["withdrawn"], [{"id": "R4", "from": "U1", "until": "U2"}])
        self.assertEqual(case["verdicts"], {"D": "UNCHECKED", "N": "UNKNOWN"})

    def test_invalid_or_duplicate_choices_stop_before_io(self):
        cli = parser()
        draft = ["draft", "--all-turns", "--index", "missing", "--out", "bad"]
        observe = ["observe", "--input", "missing", "--observations", "checks", "--out", "bad",
                   "--checker", "fixture-1", "--environment", "lab"]
        for args in (
                [*draft, "--map", "D=" + self.d, "--missing", "D", "lost edits"],
                [*draft, "--map", "D=" + self.d, "--map", "D=" + self.n],
                [*draft, "--expect", "U1", "ready", "true", "--expect", "U1", "ready", "true"],
                ["draft", "--index", "missing", "--turn", "a", "--turn", "a", "--out", "bad"],
                [*observe, "--result", "one", "D", self.d, "raw", "--result", "one", "D", self.d, "other"],
                [*observe, "--result", "one", "D", self.d, "raw", "--result", "one", "N", self.n, "raw"]):
            with self.subTest(command=args[0]), patch("stillonpar.prepare.load_histories",
                    side_effect=AssertionError), patch("stillonpar.prepare._read", side_effect=AssertionError):
                with self.assertRaisesRegex(ValueError, "duplicate|once"):
                    run(cli.parse_args(["prepare", args[0], *self.repo, *args[1:]]))

    def test_invalid_literal_cannot_be_approved_by_default(self):
        options = (*self.files, "--all-turns", "--out", "bad.json")
        for args in (("--expect", "U1", "x", '{"x":1,"x":1}'), ("--expect", "U1", "x", "1e-999"),
                     ("--expect", "U3", "x", "null"), ("--expect", "U1..U1", "x", "1"),
                     ("--manual", "U2..U3", "x"), ("--suggest", "--manual", "U1", "x"),
                     ("--missing", "D", "N/A"), ("--missing", "D", "N/A + TBD")):
            with self.subTest(args=args):
                self.prepare("draft", *options, *args, error=True)
                self.assertFalse((self.root / "bad.json").exists())

    def test_inline_transcriptions_keep_the_signed_off_order_and_reject_duplicate_values(self):
        options = (*self.files, "--all-turns", "--manual", "U1..U2", "tags",
                   "--expect", "U1", "version", "1")
        self.prepare("draft", *options, "--out", "draft.json")
        entry, = read(self.root / "draft.json")["entries"]
        self.assertEqual([r["field"] for r in entry["requirements"]], ["tags", "version"])
        self.prepare("draft", *options, "--expect", "U1", "version", " 1 ", "--out", "bad.json",
                     error=True)
        self.assertFalse((self.root / "bad.json").exists())

    def test_review_or_template_is_not_an_independent_result(self):
        options = self.raw_inputs()
        (self.root / "copy").hardlink_to(self.root / "approved.json")
        for file in ("approved.json", "checks.json", "copy"):
            with self.subTest(file=file):
                self.prepare(*options, "--result", "one", "D", self.d, file,
                             "--out", file + ".result", error=True)
                self.assertFalse((self.root / (file + ".result")).exists())

    def test_selected_snapshot_is_not_an_independent_result_even_via_a_hard_link(self):
        (self.root / "repo/fixture.txt").write_text("changed\n")
        command = ("snapshot", *self.repo, "--file", "fixture.txt")
        version = self.cli(*command)["id"]
        self.cli(*command, "--confirm", version, "--out", "capture.json")
        capture = self.root / "capture.json"
        original = capture.read_bytes()
        (self.root / "alias.json").hardlink_to(capture)
        snapshots = ("--snapshot", "capture.json")
        self.prepare("draft", *self.files, "--all-turns", "--id", "one", *snapshots,
                     "--map", "D=" + self.d, "--map", "N=" + version,
                     "--expect", "U1", "version", "1", "--out", "draft.json")
        approval = ("approve", *self.files, "--input", "draft.json", *snapshots)
        code = self.prepare(*approval)["confirmation"]
        self.prepare(*approval, "--confirm", code, "--out", "approved.json")
        common = ("--input", "approved.json", *snapshots)
        self.prepare("template", *common, "--out", "checks.json")
        for stage in "DN":
            write(self.root / (stage + ".json"), {"version": 1})
        options = ("observe", *common, "--observations", "checks.json",
                   "--checker", "fixture-1", "--environment", "lab",
                   "--result", "one", "D", self.d, "D.json", "--result", "one", "N", version)
        for file in ("capture.json", "alias.json"):
            with self.subTest(file=file):
                self.prepare(*options, file, "--out", file + ".result", error=True)
                self.assertFalse((self.root / (file + ".result")).exists())
        self.prepare(*options, "N.json", "--out", "ready.json")
        case, = self.cli("audit", *self.repo, *self.files, *snapshots, "--input", "ready.json")["cases"]
        self.assertEqual(case["verdicts"], dict.fromkeys("DN", "PASS"))
        self.assertEqual(capture.read_bytes(), original)

    def test_corrections_retain_provenance_invalidate_approval_and_can_restore_a_map(self):
        draft = ("draft", *self.files, "--all-turns", "--expect", "U1", "version", "1",
                 "--map", "D=" + self.d, "--map", "N=" + self.n, "--out", "draft.json")
        self.prepare(*draft)
        original = (self.root / "draft.json").read_bytes()
        preview = self.approve(output="first")
        changed = self.prepare("correct", "--input", "draft.json", "--map", "D=unknown", "--reason",
                               "lost edits", "--at", "2026-12-31T01:02:03Z", "--out", "unknown.json")
        self.assertEqual((self.root / "draft.json").read_bytes(), original)
        self.assertEqual(changed["correction"]["before"], self.d)
        self.assertIsNone(changed["correction"]["after"])
        self.prepare("approve", *self.files, "--input", "unknown.json", "--confirm",
                     preview["confirmation"], "--out", "stale.json", error=True)
        self.assertFalse((self.root / "stale.json").exists())
        self.approve("unknown", "second")
        result = self.prepare("template", "--input", "second.json", "--out", "n.json")
        self.assertEqual(result["requests"], 1)
        self.assertEqual(result["targets"], [{"entry": "delivery-1", "stage": "N", "version": self.n}])
        restore = ("correct", "--input", "unknown.json", "--map", "D=" + self.d, "--reason", "located export")
        self.prepare(*restore, "--at", "2026-12-31T00:02:03Z", "--out", "backwards.json", error=True)
        self.prepare(*restore, "--at", "2026-12-31T02:00:00Z", "--out", "revised.json")
        self.approve("revised")
        row, = read(self.root / "approved.json")["entries"]
        self.assertEqual(row["versions"]["D"]["id"], self.d)
        self.assertEqual([r["reason"] for r in row["corrections"]], ["lost edits", "located export"])
        self.assertEqual(row["corrections"][0]["ref"], {"kind": "unknown", "reason": "lost edits"})
        self.assertNotEqual(row["approval"], read(self.root / "first.json")["entries"][0]["approval"])
        for file, value, reason in (("approved", self.n, "wrong checkout"), ("draft", "HEAD", "mistake"),
                                    ("draft", "unknown", "not_provided"), ("draft", "unknown", "未提供、待定")):
            with self.subTest(file=file, value=value):
                self.prepare("correct", "--input", file + ".json", "--map", "D=" + value,
                             "--reason", reason, "--out", "bad.json", error=True)
                self.assertFalse((self.root / "bad.json").exists())

    def raw_inputs(self):
        self.prepare("draft", *self.files, "--all-turns", "--id", "one",
                     "--expect", "U1", "version", "1", "--manual", "U1..U2", "tags",
                     "--expect", "U2", "tags", '["a","a","B"]',
                     "--map", "D=" + self.d, "--map", "N=" + self.n, "--out", "draft.json")
        self.approve()
        self.prepare("template", "--input", "approved.json", "--out", "checks.json")
        for stage in "DN":
            raw = self.archive["observations"][stage]["output_json"].replace("\n", "\r\n")
            (self.root / (stage + ".json")).write_bytes(raw.encode())
        return ("observe", "--input", "approved.json", "--observations", "checks.json",
                "--checker", "fixture-1", "--environment", "lab")

    def test_unperformed_check_cannot_supply_provenance_on_either_import_route(self):
        options = self.raw_inputs()
        before = (self.root / "approved.json").read_bytes()
        for key, value in (("checker", "not_run"), ("environment", "未检查"), ("checker", "N/A, TBD")):
            template = read(self.root / "checks.json")
            receipt = template["records"][0]
            receipt.update(checker="fixture-1", environment="lab", output_json='{"version":1}')
            receipt[key] = value
            write(self.root / "edited.json", template)
            raw = [*options, "--result", "one", "D", self.d, "D.json"]
            raw[raw.index("--" + key) + 1] = value
            for route, args in (("direct", raw), ("editable", ("observe", "--input", "approved.json",
                                                               "--observations", "edited.json"))):
                with self.subTest(route=route, key=key, value=value):
                    name = route + key + value.replace("/", "") + ".json"
                    self.prepare(*args, "--out", name, error=True)
                    self.assertFalse((self.root / name).exists())
        self.assertEqual((self.root / "approved.json").read_bytes(), before)

    def test_raw_outputs_keep_bytes_and_do_not_infer_missing_stages(self):
        options = self.raw_inputs()
        template = (self.root / "checks.json").read_bytes()
        d = ("--result", "one", "D", self.d, "D.json")
        self.prepare(*options, *d, "--out", "partial.json")
        partial, = self.cli("audit", *self.repo, *self.files, "--input", "partial.json")["cases"]
        self.assertEqual(partial["verdicts"], {"D": "FAIL", "N": "UNCHECKED"})
        self.prepare(*options, *d, "--result", "one", "N", self.n, "N.json", "--out", "ready.json")
        row, = read(self.root / "ready.json")["entries"]
        for stage, evidence in row["observations"].items():
            self.assertEqual(evidence["output_json"].encode(), (self.root / (stage + ".json")).read_bytes())
            self.assertEqual(evidence["encoding"], "raw_json")
            self.assertTrue(evidence["binding"])
            self.assertTrue(evidence["seal"])
        self.assertEqual((self.root / "checks.json").read_bytes(), template)
        case, = self.cli("audit", *self.repo, *self.files, "--input", "ready.json")["cases"]
        self.assertEqual(case["action"], "NOT_REPRODUCED")

    def test_editable_template_requires_one_json_object_before_sealing_each_result(self):
        self.raw_inputs()
        template = read(self.root / "checks.json")
        original = (self.root / "approved.json").read_bytes()
        for row in template["records"]:
            raw = (self.root / (row["stage"] + ".json")).read_bytes().decode("utf-8")
            row.update(checker="fixture-1", environment="lab", output_json=raw)
        current = template["records"][1]
        valid = current["output_json"]
        for i, bad in enumerate(("", '{"private-value":', '{"nested":{"x":1,"x":2}}',
                                 '{"tags":NaN}', '{"x":0.10000000000000001}', "[]", "null")):
            with self.subTest(output=bad):
                current["output_json"] = bad
                write(self.root / "edited.json", template)
                name = f"bad-{i}.json"
                self.prepare("observe", "--input", "approved.json", "--observations", "edited.json",
                             "--out", name, error=True)
                self.assertFalse((self.root / name).exists())
                self.assertEqual((self.root / "approved.json").read_bytes(), original)

        current["output_json"] = valid
        write(self.root / "edited.json", template)
        self.prepare("observe", "--input", "approved.json", "--observations", "edited.json",
                     "--out", "ready.json")
        entry, = read(self.root / "ready.json")["entries"]
        for row in template["records"]:
            self.assertEqual(entry["observations"][row["stage"]]["output_json"], row["output_json"])

    def test_existing_sealed_malformed_result_stays_readable_and_unknown(self):
        from stillonpar.prepare_bindings import digest

        options = self.raw_inputs()
        self.prepare(*options, "--result", "one", "D", self.d, "D.json", "--out", "partial.json")
        old = read(self.root / "partial.json")
        row = old["entries"][0]["observations"]["D"]
        # Recreate a receipt accepted by the earlier editable-template importer.
        row["output_json"] = '{"version":'
        row["seal"] = digest({k: v for k, v in row.items() if k != "seal"})
        write(self.root / "old.json", old)
        original = (self.root / "old.json").read_bytes()
        case, = self.cli("audit", *self.repo, *self.files, "--input", "old.json")["cases"]
        self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "UNCHECKED"})
        self.assertEqual((self.root / "old.json").read_bytes(), original)

    def test_bad_result_rejects_the_whole_import_even_after_a_valid_row(self):
        options = self.raw_inputs()
        first = ("--result", "one", "D", self.d, "D.json")
        template = read(self.root / "checks.json")
        original = (self.root / "approved.json").read_bytes()
        (self.root / "linked").symlink_to("N.json")
        (self.root / "hardlink").hardlink_to(self.root / "D.json")
        for raw in (b"[]", b'{"x":1,"x":2}', b'{"tags":NaN}', b'"private-value"', b"\xff", b""):
            (self.root / "private-value").write_bytes(raw)
            self.prepare(*options, *first, "--result", "one", "N", self.n, "private-value",
                         "--out", "bad.json", error=True)
        for entry, stage, version, path in (
                ("other", "N", self.n, "N.json"), ("one", "T", self.n, "N.json"),
                ("one", "N", self.d, "N.json"), ("one", "N", self.n, "linked"),
                ("one", "N", self.n, "hardlink"), ("one", "N", self.n, "private-value-missing")):
            with self.subTest(entry=entry, stage=stage, path=path):
                self.prepare(*options, *first, "--result", entry, stage, version, path,
                             "--out", "bad.json", error=True)
        for field, value in (("binding", "stale"), ("version", self.d), ("checker", "previous")):
            damaged = read(self.root / "checks.json")
            damaged["records"][-1][field] = value
            write(self.root / "checks.json", damaged)
            self.prepare(*options, *first, "--out", "bad.json", error=True)
            write(self.root / "checks.json", template)
        self.assertFalse((self.root / "bad.json").exists())
        self.assertEqual((self.root / "approved.json").read_bytes(), original)

    def test_blank_scope_and_duplicate_session_fail_before_reading_evidence(self):
        cli = parser()
        listing = ["list", "--index", "not-read"]
        draft = ["draft", "--repo", "not-read", "--index", "not-read", "--out", "not-written"]
        for args in (
                *([*listing, option, ""] for option in ("--since", "--until", "--contains", "--session")),
                [*listing, "--session", "s1", "--session", "s1"],
                [*draft, "--turn", ""],
                *([*draft, "--all-turns", option, ""] for option in ("--at", "--task", "--test", "--assertion"))):
            with self.subTest(option=args[-2]), patch("stillonpar.prepare.load_histories",
                    side_effect=AssertionError("read despite invalid selection")):
                with self.assertRaisesRegex(ValueError, "empty|duplicate|once"):
                    run(cli.parse_args(["prepare", *args]))

    def test_blank_file_or_target_on_a_raw_check_is_rejected_before_loading_the_review(self):
        cli = parser()
        options = ["prepare", "observe", "--repo", "not-read", "--input", "not-read",
                   "--observations", "template", "--checker", "fixture-1", "--environment", "lab",
                   "--out", "not-written", "--result"]
        for i in (0, 2, 3):
            fields = ["delivery", "D", self.d, "check.json"]
            fields[i] = ""
            with self.subTest(field=i), patch("stillonpar.prepare._read",
                    side_effect=AssertionError("read despite blank evidence selector")):
                with self.assertRaisesRegex(ValueError, "empty"):
                    run(cli.parse_args([*options, *fields]))
