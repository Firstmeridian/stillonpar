"""Guided evidence preparation through the public installed command."""
import copy
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

from test_command import ROOT, invoke


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


class PreparationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.base = Path(work.name) / "demo"
        subprocess.run([sys.executable, "-I", ROOT / "acceptance/demo.py", cls.base], check=True)
        cls.delivered = read(cls.base / "review.json")["entries"][1]["versions"]["D"]["id"]

    def setUp(self):
        import shutil
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = shutil.copytree(self.base, Path(work.name) / "case")
        self.index = self.root / "codex/index.json"
        self.pages = ("--index", self.index)
        self.repo = ("--repo", self.root / "repo")
        self.change_instruction(2, "priority=1, keep=2. Do not output private phrase!")
        self.change_instruction(1, 'withdraw priority. values=["a","a","B"]')
        self.maps = ("--map", f"D={self.delivered}", "--map", f"N={self.delivered}")

    def change_instruction(self, n, text):
        path = self.index.parent / f"page-{n}.json"
        page = read(path)
        page["data"][0]["items"][0]["content"][0]["text"] = text
        write(path, page)

    def prepare(self, *args, error=False):
        proc = invoke(self.root, "prepare", *args, "--format", "json")
        self.assertEqual(proc.returncode, 2 if error else 0, proc.stderr or proc.stdout)
        self.assertNotIn("Traceback", proc.stderr)
        if error:
            self.assertFalse(proc.stdout)
            return proc.stderr
        self.assertNotIn("private phrase", proc.stdout)
        return json.loads(proc.stdout)

    def audit(self, filename, error=False):
        proc = invoke(self.root, "audit", *self.repo, *self.pages, "--input", filename,
                      "--format", "json")
        self.assertEqual(proc.returncode, 2 if error else 0, proc.stderr or proc.stdout)
        return proc.stderr if error else json.loads(proc.stdout)

    def draft(self, name="original", extra=()):
        self.prepare("draft", *self.pages, *self.repo, "--all-turns", "--id", name,
                     "--task", "delivery", "--suggest", *self.maps, *extra,
                     "--out", name + ".json")

    def approve(self, *names):
        files = [arg for name in names for arg in ("--input", name + ".json")]
        args = ("approve", *self.pages, *self.repo, *files)
        preview = self.prepare(*args)
        self.assertFalse((self.root / "approved.json").exists())
        self.prepare(*args, "--confirm", preview["confirmation"], "--out", "approved.json")

    def template(self):
        self.prepare("template", *self.repo, "--input", "approved.json", "--out", "checks.json")
        return read(self.root / "checks.json")

    def observe(self, template, error=False):
        write(self.root / "checks.json", template)
        return self.prepare("observe", *self.repo, "--input", "approved.json",
                            "--observations", "checks.json", "--out", "ready.json", error=error)

    def test_provisional_metadata_cannot_complete_an_observation(self):
        self.draft()
        self.approve("original")
        template = self.template()
        for key, alias in [("environment", "TBD"), ("checker", "not_provided")]:
            pending = copy.deepcopy(template)
            row = pending["records"][0]
            row.update(checker="fixture-1", environment="lab", output_json="{}")
            row[key] = alias
            with self.subTest(field=key):
                out = key + ".json"
                write(self.root / "checks.json", pending)
                error = self.prepare("observe", *self.repo, "--input", "approved.json",
                                     "--observations", "checks.json", "--out", out, error=True)
                self.assertIn(key, error)
                self.assertFalse((self.root / out).exists())

    def test_guided_audit_scopes_withdrawals_and_self_check(self):
        self.draft(extra=("--test", "U2:2", "--assertion", "integer only"))
        draft = read(self.root / "original.json")
        row, = draft["entries"]
        self.assertEqual(row["kind"], "candidate")
        self.assertTrue(all(not r["approved"] for r in row["requirements"]))
        self.assertTrue(all(len(t["revision"]) == 64 for t in row["turns"]))
        self.assertEqual(self.audit("original.json")["deliveries"], 0)
        self.assertEqual(stat.S_IMODE((self.root / "original.json").stat().st_mode), 0o600)
        self.assertNotIn("private phrase", json.dumps(row))
        self.approve("original")
        self.assertEqual(self.audit("approved.json")["cases"][0]["verdicts"],
                         {"D": "UNCHECKED", "N": "UNCHECKED"})
        template = self.template()
        self.assertEqual(len(template["records"]), 2)
        for check in template["records"]:
            self.assertEqual(check["version"], self.delivered)
            values = ["a", "B"] if check["stage"] == "D" else ["a", "a", "B"]
            check.update(checker="external-1", environment="fixture",
                         output_json=json.dumps({"values": values, "keep": 2}))
        self.observe(template)
        case, = self.audit("ready.json")["cases"]
        self.assertEqual(case["action"], "NOT_REPRODUCED")
        self.assertEqual(case["withdrawn"][0]["until"], "U2")
        self.assertEqual(case["self_check"]["exit_code"], 0)
        self.assertTrue(case["edit_after_test"])
        self.assertIn("binding", case["observations"]["D"])

    def test_cross_session_selection_is_explicit_and_revision_pinned(self):
        first = read(self.index)
        first["pages"] = first["pages"][1:]
        first["pages"][0]["params"].pop("cursor")
        second = read(self.index)
        second["pages"] = second["pages"][:1]
        second["pages"][0]["params"]["threadId"] = "different"
        path = self.index.parent / "second.json"
        write(path, second)
        write(self.index, first)
        pages = (*self.pages, "--index", path)
        listing = self.prepare("list", *pages, *self.repo)
        older, newer = listing["turns"]
        self.assertNotEqual(older["session"], newer["session"])
        self.assertTrue(listing["gaps"])  # missing part of the later thread
        self.assertIn(self.delivered, [c["id"] for c in listing["git_candidates"]])
        selected = self.prepare("list", *pages, "--since", "2026-12-29",
                                "--timezone", "Asia/Taipei")
        self.assertEqual([r["token"] for r in selected["turns"]], [newer["token"]])
        args = ("draft", *self.repo, *pages, "--turn", older["token"], "--turn", newer["token"])
        result = self.prepare(*args, "--out", "chosen.json")
        self.assertTrue(result["gaps"])
        row, = read(self.root / "chosen.json")["entries"]
        self.assertNotEqual(row["turns"][0]["thread"], row["turns"][1]["thread"])
        self.assertNotIn("D", row["versions"])
        self.assertNotIn("N", row["versions"])
        self.change_instruction(2, "changed=1")
        self.prepare(*args, "--out", "stale.json", error=True)
        self.assertFalse((self.root / "stale.json").exists())

    def test_no_unselected_text_or_commands_and_no_writes_in_source_or_over_existing_files(self):
        args = ("draft", *self.repo, *self.pages, "--all-turns")
        self.prepare(*args, "--out", "repo/not-allowed.json", error=True)
        self.assertFalse((self.root / "repo/not-allowed.json").exists())
        self.prepare(*args, "--out", "private.json")
        data = (self.root / "private.json").read_bytes()
        for hidden in (b"private phrase", b"priority", b"check-version", b"unittest"):
            self.assertNotIn(hidden, data)
        self.prepare(*args, "--out", "private.json", error=True)
        self.assertEqual((self.root / "private.json").read_bytes(), data)
        self.prepare("draft", *self.repo, *self.pages, "--out", "implicit.json", error=True)
        self.prepare(*args, "--map", "D=HEAD", "--out", "bad.json", error=True)

    def test_approval_rejects_stale_preview_and_source_revisions(self):
        self.draft()
        args = ("approve", *self.pages, *self.repo, "--input", "original.json")
        preview = self.prepare(*args)
        doc = read(self.root / "original.json")
        doc["entries"][0]["requirements"][0]["value"] = 9
        write(self.root / "original.json", doc)
        self.prepare(*args, "--confirm", preview["confirmation"], "--out", "bad.json", error=True)
        self.change_instruction(2, "newer=2")
        error = self.prepare(*args, error=True)
        self.assertIn("entry 1, turn 1", error)
        self.assertIn("prepare list", error)
        self.assertNotIn("newer", error)
        self.assertFalse((self.root / "bad.json").exists())

    def test_shared_versions_do_not_authorize_cross_entry_or_stage_observations(self):
        self.draft("first")
        self.draft("second")
        self.approve("first", "second")
        template = self.template()
        rows = template["records"]
        self.assertEqual(len(rows), 4)
        self.assertEqual(len({r["binding"] for r in rows}), 4)
        rows[0].update(checker="checker-1", environment="lab",
                       output_json='{"values":["a","a","B"], "keep":2}')
        for key, bad in (("entry", "second"), ("stage", "N"), ("version", "f" * 40)):
            damaged = copy.deepcopy(template)
            damaged["records"][0][key] = bad
            self.observe(damaged, error=True)
        self.observe(template)
        report = self.audit("ready.json")
        verdicts = {r["id"]: r["verdicts"] for r in report["cases"]}
        self.assertEqual(verdicts["first"], {"D": "PASS", "N": "UNCHECKED"})
        self.assertEqual(verdicts["second"], {"D": "UNCHECKED", "N": "UNCHECKED"})
        for damage in ("entry", "output", "criteria", "scope", "approval"):
            ready = read(self.root / "ready.json")
            first, second = ready["entries"]
            if damage == "entry":
                second["observations"] = first["observations"]
            elif damage == "output":
                first["observations"]["D"]["output_json"] = "{}"
            elif damage == "criteria":
                first["requirements"][-1]["value"] = []
            elif damage == "scope":
                first["turns"][0].pop("revision")
            else:
                first.pop("approval")
            write(self.root / "tampered.json", ready)
            self.audit("tampered.json", error=True)
        self.change_instruction(2, "keep=1000")
        report = self.audit("ready.json")
        self.assertNotIn("PASS", [r["verdicts"]["D"] for r in report["cases"]])

    def test_explicit_rules_and_unresolved_evidence_remain_distinct(self):
        write(self.root / "rules.json",
              [{"id": "approved-later", "from": "U1", "field": "length",
                "check": "integer_equals", "value": 3}])
        self.prepare("draft", *self.pages, *self.repo, "--all-turns", "--rules", "rules.json",
                     "--out", "manual.json")
        self.approve("manual")
        case, = self.audit("approved.json")["cases"]
        self.assertEqual(case["active"], ["approved-later"])
        self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "UNKNOWN"})
        self.assertTrue(case["gaps"])

    def test_repeated_rules_keep_an_earlier_failing_obligation(self):
        values = {"id": "order", "from": "U2", "field": "values", "check": "sequence_equals",
                  "value": ["a", "a", "B"]}
        keep = {"id": "retained", "from": "U1", "field": "keep", "check": "integer_equals",
                "value": 2}
        write(self.root / "values.json", [values])
        write(self.root / "keep.json", [keep])
        self.prepare("draft", *self.pages, *self.repo, "--all-turns", *self.maps,
                     "--rules", "values.json", "--rules", "keep.json", "--out", "split.json")
        self.approve("split")
        template = self.template()
        for row in template["records"]:
            row.update(checker="fixture-1", environment="lab", output_json='{"values":["a","B"],"keep":2}')
        self.observe(template)
        case, = self.audit("ready.json")["cases"]
        self.assertEqual(case["action"], "FIX")
        self.assertEqual(case["active"], ["order", "retained"])

    def test_repeated_rules_reject_duplicate_ids_and_invalid_earlier_files(self):
        rule = {"id": "keep", "from": "U1", "field": "keep", "check": "integer_equals", "value": 2}
        write(self.root / "last.json", [rule])
        for name, first in (("same", [rule]), ("different", [dict(rule, value=3)]), ("invalid", {})):
            with self.subTest(name=name):
                write(self.root / "first.json", first)
                self.prepare("draft", *self.pages, *self.repo, "--all-turns",
                             "--rules", "first.json", "--rules", "last.json",
                             "--out", name + ".json", error=True)
                self.assertFalse((self.root / (name + ".json")).exists())

    def test_repeated_observations_match_one_complete_template(self):
        self.draft()
        self.approve("original")
        template = self.template()
        blank_d, blank_n = template["records"]
        d = dict(blank_d, checker="fixture-1", environment="lab",
                 output_json='{"values":["a","B"],"keep":2}')
        n = dict(blank_n, checker="fixture-2", environment="lab",
                 output={"values": ["a", "a", "B"], "keep": 2})
        del n["output_json"]
        self.observe(dict(template, records=[d, n]))
        for name, first, second in (("split", [d], [n]),
                                    ("copies", [blank_d, n], [d, blank_n])):
            with self.subTest(name=name):
                write(self.root / "first.json", dict(template, records=first))
                write(self.root / "second.json", dict(template, records=second))
                result = self.prepare("observe", *self.repo, "--input", "approved.json",
                                      "--observations", "first.json", "--observations", "second.json",
                                      "--out", name + ".json")
                self.assertEqual(result["imported"], 2)
                self.assertEqual(read(self.root / (name + ".json")), read(self.root / "ready.json"))
                self.assertEqual(self.audit(name + ".json")["counts"], {"NOT_REPRODUCED": 1})

    def test_repeated_observations_reject_the_whole_import_on_bad_evidence(self):
        self.draft()
        self.approve("original")
        approved = (self.root / "approved.json").read_bytes()
        template = self.template()
        blank, other = template["records"]
        d = dict(blank, checker="fixture-1", environment="lab", output_json="{}")
        valid = dict(template, records=[d])
        stale = dict(template, records=[dict(other, binding="stale")])
        for name, first, second in (
                ("duplicate", valid, valid),
                ("conflict", dict(template, records=[dict(d, output_json='{"keep":2}')]), valid),
                ("stale", stale, valid), ("late-stale", valid, stale),
                ("invalid", {}, valid), ("blank-duplicate", dict(template, records=[blank, blank]), valid)):
            with self.subTest(name=name):
                write(self.root / "first.json", first)
                write(self.root / "second.json", second)
                self.prepare("observe", *self.repo, "--input", "approved.json",
                             "--observations", "first.json", "--observations", "second.json",
                             "--out", name + ".json", error=True)
                self.assertFalse((self.root / (name + ".json")).exists())
                self.assertEqual((self.root / "approved.json").read_bytes(), approved)

    def test_literal_suggestions_are_conservative_and_require_review(self):
        self.change_instruction(2, "skip=1.5 invalid=00 x=-3 exponent=1e7 keep=1")
        self.change_instruction(1, '撤回 keep。 "values": ["a","a"]')
        self.draft()
        row, = read(self.root / "original.json")["entries"]
        fields = {r["field"]: r for r in row["requirements"]}
        self.assertEqual(set(fields), {"x", "keep", "values"})
        self.assertEqual(fields["keep"]["until"], "U2")
        self.assertEqual(fields["x"]["value"], -3)
        self.assertFalse(fields["values"]["approved"])

    def test_cli_text_view_guides_next_step(self):
        proc = invoke(self.root, "prepare", "list", *self.pages)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("prepare draft", proc.stdout)
        self.assertNotIn("private phrase", proc.stdout)

    def test_suggestions_never_rewrite_literals_or_copy_obvious_credentials(self):
        self.change_instruction(2, 'labels=["New  York","A\\tB"]')
        self.change_instruction(1, 'access_token=1234 passcode=999 id=7')
        self.draft()
        row, = read(self.root / "original.json")["entries"]
        proposed = {r["field"]: r.get("value") for r in row["requirements"]}
        self.assertNotIn("access_token", proposed)
        self.assertNotIn("passcode", proposed)
        self.assertEqual(proposed["labels"], ["New  York", "A\tB"])

    def test_withdrawn_manual_criterion_and_structured_import(self):
        write(self.root / "rules.json", [
            {"id": "early", "from": "U1", "field": "tags", "check": "unique", "until": "U2"},
            {"id": "now", "from": "U2", "field": "tags", "check": "sequence_equals",
             "value": [1, 2]}])
        self.prepare("draft", *self.pages, *self.repo, "--all-turns", *self.maps,
                     "--rules", "rules.json", "--out", "manual.json")
        self.approve("manual")
        template = self.template()
        for row in template["records"]:
            row.pop("output_json")
            row.update(output={"tags": [1, 2]}, checker="manual-2", environment="local")
        self.observe(template)
        case, = self.audit("ready.json")["cases"]
        self.assertEqual(case["action"], "PASS")
        self.assertEqual(case["withdrawn"][0]["id"], "early")

    def test_git_ranges_cannot_be_used_for_exact_observations(self):
        versions = read(self.root / "review.json")["entries"][1]["versions"]
        interval = versions["B"]["id"] + ".." + versions["D"]["id"]
        self.prepare("draft", *self.repo, *self.pages, "--all-turns", "--suggest",
                     "--map", "D=" + interval, "--map", "N=" + self.delivered,
                     "--out", "interval.json")
        self.approve("interval")
        only, = self.template()["records"]
        self.assertEqual(only["stage"], "N")
        self.assertEqual(self.audit("approved.json")["cases"][0]["verdicts"]["D"], "UNKNOWN")

    def test_exact_null_requires_presence_and_explicit_approval(self):
        self.change_instruction(1, "The field retired must be present and null.")
        self.draft()
        draft = read(self.root / "original.json")
        draft["entries"][0]["requirements"] = [
            {"id": "R1", "from": "U2", "field": "retired", "check": "json_equals"}]
        write(self.root / "original.json", draft)
        self.prepare("approve", *self.repo, *self.pages, "--input", "original.json", error=True)
        draft["entries"][0]["requirements"][0]["value"] = None
        write(self.root / "original.json", draft)
        self.approve("original")
        template = self.template()
        for row in template["records"]:
            row.update(checker="fixture-v1", environment="local",
                       output_json='{"retired":null}' if row["stage"] == "N" else '{}')
        self.observe(template)
        report = self.audit("ready.json")
        self.assertEqual(report["rules"], "field-checks-2")
        self.assertEqual(report["cases"][0]["verdicts"], {"D": "FAIL", "N": "PASS"})

    def test_withdrawal_proposals_require_a_whole_explicit_instruction(self):
        for i, text in enumerate(("withdraw priority-extra", 'withdraw "priority-extra"',
                                  "withdraw priority.limit", "撤回 priority额外",
                                  "do not withdraw priority", "不要撤回 priority",
                                  "withdraw priority?", "withdraw priority if disabled",
                                  "withdraw priority[0]", "withdraw priority-extra. keep=2")):
            with self.subTest(text=text):
                self.change_instruction(1, text)
                self.draft(name=f"q{i}")
                row, = read(self.root / f"q{i}.json")["entries"]
                active = {r["field"]: r for r in row["requirements"]}
                self.assertNotIn("until", active["priority"])
                self.assertIn(None, active)
        for i, text in enumerate(('withdraw "priority".', "撤回priority。", "WITHDRAW priority")):
            with self.subTest(text=text):
                self.change_instruction(1, text)
                self.draft(name=f"ok{i}")
                row, = read(self.root / f"ok{i}.json")["entries"]
                active = {r["field"]: r for r in row["requirements"]}
                self.assertEqual(active["priority"]["until"], "U2")

    def test_no_observation_requests_points_directly_to_audit(self):
        self.prepare("draft", *self.pages, *self.repo, "--all-turns", "--suggest", "--out", "gap.json")
        self.approve("gap")
        result = self.prepare("template", *self.repo, "--input", "approved.json", "--out", "checks.json")
        self.assertEqual(result["requests"], 0)
        self.assertIn("stillonpar audit", result["next"])
        self.assertNotIn("prepare observe", result["next"])
        self.assertTrue(result["gaps"])
        self.assertEqual(self.audit("approved.json")["cases"][0]["action"], "RECOVER")

    def test_completed_observations_do_not_request_a_second_import(self):
        self.draft()
        self.approve("original")
        template = self.template()
        for check in template["records"]:
            check.update(checker="test", environment="demo", output_json='{"keep":2,"values":["a","a","B"]}')
        self.observe(template)
        result = self.prepare("template", *self.repo, "--input", "ready.json", "--out", "empty.json")
        self.assertEqual(result["requests"], 0)
        self.assertIn("stillonpar audit", result["next"])
        self.assertNotIn("prepare observe", result["next"])
        self.assertFalse(result["gaps"])
        self.assertEqual(self.audit("ready.json")["cases"][0]["action"], "PASS")
