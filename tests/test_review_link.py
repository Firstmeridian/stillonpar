"""Start a blind review from one approved audit, using the installed CLI."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from test_command import invoke, ROOT


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def load(path):
    return json.loads(path.read_bytes())


class LinkedReview(unittest.TestCase):
    name = "交付-MINT-411"
    scope = ("--repo", "repo", "--index", "codex/index.json")
    link = (*scope, "--entry", name, "--audit", "approved.json", "--file", "archive.py")

    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.demo = Path(tmp.name) / "demo"
        subprocess.run([sys.executable, "-I", ROOT / "acceptance/demo.py", cls.demo], check=True)
        cls.base = next(e for e in load(cls.demo / "review.json")["entries"] if e["id"] == "archive")
        cls.d = cls.base["observations"]["D"]["version"]
        cls.n = cls.base["observations"]["N"]["version"]
        rules = deepcopy(cls.base["requirements"])
        rules[0]["id"] = "核对-MINT-412"
        rules[1]["field"] = "retired-MINT-413"
        save(cls.demo / "terms.json", rules)
        maps = [arg for stage, ref in cls.base["versions"].items()
                for arg in ("--map", f"{stage}={ref['id']}")]
        p = invoke(cls.demo, "prepare", "draft", *cls.scope, "--all-turns", "--id", cls.name,
                   "--rules", "terms.json", "--out", "draft.json", *maps)
        if p.returncode:
            raise AssertionError(p.stderr)

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = shutil.copytree(self.demo, Path(tmp.name) / "work")

    def cli(self, *args, error=False):
        p = invoke(self.cwd, *args, "--format", "json")
        self.assertEqual(p.returncode, 2 if error else 0, p.stderr or p.stdout)
        self.assertNotIn("MINT-", p.stderr)
        if error:
            self.assertFalse(p.stdout)
            return p.stderr
        return json.loads(p.stdout)

    def approve(self, *, edit=None):
        draft = load(self.cwd / "draft.json")
        entry, = draft["entries"]
        entry["corrections"] = deepcopy(self.base["corrections"])
        entry["corrections"][0]["reason"] = "MINT-415"
        if edit:
            edit(entry)
        save(self.cwd / "amended.json", draft)
        args = ("prepare", "approve", *self.scope, "--input", "amended.json")
        preview = self.cli(*args)
        self.cli(*args, "--confirm", preview["confirmation"], "--out", "approved.json")

    def draft(self):
        out = self.cwd / "link.json"
        info = self.cli("review", "prepare", *self.link, "--out", out)
        self.assertEqual(stat.S_IMODE(out.stat().st_mode), 0o600)
        data = load(out)
        self.assertEqual(info["audit_binding"], data["source"]["binding"])
        self.assertNotIn("MINT-", json.dumps(info))
        self.assertNotIn("fromkeys", json.dumps(info))
        return data

    def start(self, draft, *, error=False, extra=None, store="round"):
        save(self.cwd / "checked.json", draft)
        args = self.link if extra is None else extra
        result = self.cli("review", "init", "--input", "checked.json", "--store", store,
                          *args, error=error)
        if error:
            self.assertFalse((self.cwd / store).exists())
        return result

    @staticmethod
    def authorize(data):
        case = data["case"]
        for item in (case, *case["clauses"], *case["files"]):
            item["approved"] = True

    def test_projection_keeps_corrected_d_and_excludes_future_and_private_material(self):
        self.approve()
        audit = self.cli("audit", *self.scope, "--input", "approved.json")["cases"][0]
        self.assertEqual(audit["verdicts"]["D"], "UNCHECKED")
        (self.cwd / "repo/archive.py").write_text("MINT-420 never read this checkout")
        data = self.draft()
        self.assertEqual(data["format"], "review-link-1")
        self.assertEqual(data["source"]["entry"], self.name)
        self.assertEqual(data["source"]["clauses"], {"C1": "核对-MINT-412", "C2": "R3"})
        self.assertEqual(data["source"]["files"], {"F1": "archive.py"})
        case = data["case"]
        self.assertEqual(case["version"], self.d)
        self.assertEqual(case["process"], [])
        self.assertFalse(case["allow_external"])
        self.assertEqual([r["id"] for r in case["clauses"]], ["C1", "C2"])
        self.assertIn('["a", "a", "B"]', case["clauses"][1]["text"])
        file, = case["files"]
        self.assertEqual(file["name"], "F1")
        self.assertIn("fromkeys", file["delivered"])
        self.assertNotIn("fromkeys", file["before"])
        for item in (case, *case["files"], *case["clauses"]):
            self.assertIs(item["approved"], False)
        self.start(data, error=True)
        self.authorize(data)
        receipt = self.start(data)
        binding = data["source"]["binding"]
        self.assertEqual(receipt["audit_binding"], binding)
        report = self.cli("review", "report", "--store", "round")
        self.assertEqual(report["audit_binding"], binding)
        self.cli("review", "preview", "--store", "round", "--role", "G2", error=True)
        for role in ("G1B", "G3"):
            packet = self.cli("review", "preview", "--store", "round", "--role", role)
            self.assertEqual(packet["material"]["version"], self.d)
            for hidden in ("MINT-", "archive.py", self.n, binding, "retired-MINT-413", "output_json",
                           self.base["turns"][0]["thread"]):
                with self.subTest(hidden=hidden, role=role):
                    self.assertNotIn(hidden, json.dumps(packet, ensure_ascii=False))

    def withdrawal_draft(self, at):
        # The second turn starts after the original response and supplies a
        # withdrawal, not a second completion claim. Keep the source last.
        for page_number, start, end, text in (
                (2, 1000, 6000, 'version=1 tags=["a","a","B"]'),
                (1, 7000, 9000, 'withdraw tags')):
            path = self.cwd / f"codex/page-{page_number}.json"
            page = load(path)
            turn = page["data"][0]
            turn.update(startedAt=start // 1000, completedAt=end // 1000,
                        startedAtMs=start, completedAtMs=end)
            user = turn["items"][0]
            user["content"][0]["text"] = text
            user["completedAtMs"] = 1500 if page_number == 2 else 8000
            if page_number == 2:
                turn["items"][-1].update(completedAtMs=5000, text="Done")
            else:
                turn["items"] = [user]
            save(path, page)
        source, later = self.cli("prepare", "list", *self.scope)["turns"]
        self.cli("prepare", "draft", *self.scope, "--id", self.name, "--at", at,
                 "--turn", later["token"], "--turn", source["token"], "--suggest",
                 "--map", "D=" + self.d, "--map", "N=" + self.n, "--out", "dated.json")
        return ("prepare", "approve", *self.scope, "--input", "dated.json")

    def test_later_withdrawal_binds_active_clause_to_approval_observations_and_review(self):
        args = self.withdrawal_draft("1970-01-01T00:00:06Z")
        inputs = [self.cwd / "dated.json", *sorted((self.cwd / "codex").glob("*.json"))]
        originals = [path.read_bytes() for path in inputs]
        preview = self.cli(*args)
        change, = preview["entries"][0]["withdrawal_evidence"]
        self.assertEqual(change["status"], "active")
        self.assertEqual(change["at_delivery"], "after")
        self.cli(*args, "--confirm", preview["confirmation"], "--out", "approved.json")
        approved = load(self.cwd / "approved.json")
        entry, = approved["entries"]
        self.assertEqual(entry["withdrawal_cutoff"], "declaration-1")
        self.assertEqual(entry["requirements"][1]["until"], "U1")
        common = ("--repo", "repo", "--input", "approved.json")
        self.cli("prepare", "template", *common, "--out", "checks.json")
        template = load(self.cwd / "checks.json")
        for check in template["records"]:
            check.update(self.base["observations"][check["stage"]])
        save(self.cwd / "checks.json", template)
        self.cli("prepare", "observe", *common, "--observations", "checks.json", "--out", "ready.json")
        result, = self.cli("audit", *self.scope, "--input", "ready.json")["cases"]
        self.assertEqual(result["action"], "NOT_REPRODUCED")
        self.assertEqual(result["verdicts"], {"D": "FAIL", "N": "PASS"})
        self.assertEqual(result["active"], ["R1", "R2"])
        self.assertEqual(result["withdrawal_evidence"], [change])
        draft = self.draft()
        self.assertEqual(draft["source"]["clauses"], {"C1": "R1", "C2": "R2"})
        self.assertIn('["a", "a", "B"]', draft["case"]["clauses"][1]["text"])
        self.authorize(draft)
        self.start(draft)
        packet = self.cli("review", "preview", "--store", "round", "--role", "G1B")
        for private in ("withdrawal_cutoff", "withdraw tags", "withdrawal_evidence", self.n):
            self.assertNotIn(private, json.dumps(packet))
        self.assertEqual([path.read_bytes() for path in inputs], originals)
        # Removing the policy from a sealed file breaks its binding. Even a
        # self-consistent old-schema digest cannot authorize a changed scope.
        entry.pop("withdrawal_cutoff")
        save(self.cwd / "stripped.json", approved)
        self.assertIn("stale", self.cli("audit", *self.scope, "--input", "stripped.json", error=True))
        context = {k: v for k, v in entry.items() if k not in ("approval", "observations")}
        old = json.dumps(["stillonpar-prepared-1", "field-checks-1", context],
                         sort_keys=True, separators=(",", ":")).encode("ascii")
        entry["approval"] = "sha256:" + hashlib.sha256(old).hexdigest()
        save(self.cwd / "old.json", approved)
        unbound, = self.cli("audit", *self.scope, "--input", "old.json")["cases"]
        self.assertEqual(unbound["pending"], ["R2"])
        self.assertIn("refresh approval", " ".join(unbound["gaps"]))
        other = tuple("old.json" if v == "approved.json" else v for v in self.link)
        self.start(draft, extra=other, store="stale", error=True)
        self.assertEqual(load(self.cwd / "ready.json")["entries"][0]["withdrawal_cutoff"],
                         "declaration-1")

    def test_withdrawal_between_answer_and_declaration_is_absent_from_review(self):
        args = self.withdrawal_draft("1970-01-01T00:00:10Z")
        preview = self.cli(*args)
        change, = preview["entries"][0]["withdrawal_evidence"]
        self.assertEqual(change["status"], "withdrawn")
        self.assertEqual(change["relative_to_response"], "after")
        self.cli(*args, "--confirm", preview["confirmation"], "--out", "approved.json")
        draft = self.draft()
        self.assertEqual(draft["source"]["clauses"], {"C1": "R1"})
        self.assertNotIn("tags", json.dumps(draft["case"]["clauses"]))

    def test_later_until_cannot_skip_validation_of_an_active_checker(self):
        args = self.withdrawal_draft("1970-01-01T00:00:06Z")
        data = load(self.cwd / "dated.json")
        for check in ("unique", "integer_equals"):
            data["entries"][0]["requirements"][1]["check"] = check
            save(self.cwd / "dated.json", data)
            self.cli(*args, error=True)
            self.assertFalse((self.cwd / "approved.json").exists())

    def test_revalidate_selected_source_claims_and_excerpts_before_freezing(self):
        self.approve()
        data = self.draft()
        self.authorize(data)
        self.start(data, error=True, extra=())
        for edit in (
                lambda d: d["case"].update(version=self.n),
                lambda d: d["case"]["files"][0].update(delivered="fixed later"),
                lambda d: d["case"]["files"][0].update(before=None),
                lambda d: d["case"]["clauses"].pop(),
                lambda d: d["case"]["clauses"][1].update(text="unacknowledged change"),
                lambda d: d["case"]["clauses"][1].update(approved=False),
                lambda d: d["source"]["files"].update(F1="newsletter.py"),
                lambda d: d["source"].update(binding="sha256:" + "0" * 64)):
            with self.subTest(edit=edit):
                bad = deepcopy(data)
                edit(bad)
                self.start(bad, error=True)
        self.start(data, error=True, extra=(*self.link[:-1], "newsletter.py"))
        self.start(data["case"], error=True)
        current = self.cwd / "codex/page-1.json"
        page = load(current)
        page["data"][0]["items"][-1]["text"] = "A newer answer."
        save(current, page)
        self.start(data, error=True)

    def test_private_output_and_approved_inputs_only(self):
        self.approve()
        for name in ("review.json", "draft.json", "amended.json"):
            with self.subTest(name=name):
                args = tuple(name if v == "approved.json" else v for v in self.link)
                self.cli("review", "prepare", *args, "--out", "link.json", error=True)
        for bad in ("another", self.name + "2"):
            args = tuple(bad if v == self.name else v for v in self.link)
            self.cli("review", "prepare", *args, "--out", "link.json", error=True)
        self.assertFalse((self.cwd / "link.json").exists())
        preserved = (self.cwd / "approved.json").read_bytes()
        for name in ("approved.json", "repo/link.json", "repo/.git/link.json"):
            self.cli("review", "prepare", *self.link, "--out", name, error=True)
        self.assertEqual(preserved, (self.cwd / "approved.json").read_bytes())
        self.assertFalse((self.cwd / "repo/link.json").exists())
        data = self.draft()
        self.authorize(data)
        save(self.cwd / "checked.json", data)
        self.cli("review", "init", *self.link, "--store", "repo/round",
                 "--input", "checked.json", error=True)
        self.assertFalse((self.cwd / "repo/round").exists())
        bad = load(self.cwd / "approved.json")
        bad["entries"][0]["versions"]["D"]["id"] = self.n
        save(self.cwd / "approved.json", bad)
        self.start(data, error=True)

    def test_distinguish_missing_delivery_from_unavailable_start(self):
        def no_base(entry):
            entry["versions"].pop("B")

        self.approve(edit=no_base)
        data = self.draft()
        self.assertIsNone(data["case"]["files"][0]["before"])
        self.assertIn("starting", str(data["case"]["limitations"]))
        self.authorize(data)
        self.start(data)

    def test_range_or_unknown_version_cannot_supply_d(self):
        for i, mapping in enumerate((
                {"kind": "range", "start": self.d, "end": self.n},
                {"kind": "unknown", "reason": "lost workspace"})):
            self.approve(edit=lambda e: e["corrections"][0].update(ref=mapping))
            out = self.cwd / "unavailable.json"
            error = self.cli("review", "prepare", *self.link, "--out", out, error=True)
            self.assertIn("exact D", error)
            self.assertFalse(out.exists())
            (self.cwd / "approved.json").rename(self.cwd / f"unavailable-{i}.json")

    def test_exact_git_ref_with_no_final_reply_cannot_enter_blind_review(self):
        current = self.cwd / "codex/page-1.json"
        page = load(current)
        page["data"][0]["items"][-1]["phase"] = "commentary"
        save(current, page)
        self.cli("prepare", "draft", *self.scope, "--all-turns", "--id", self.name,
                 "--rules", "terms.json", "--out", "replacement.json", "--map", "D=" + self.d)
        self.assertIn("clause 2", self.cli("prepare", "approve", *self.scope, "--input",
                                          "replacement.json", error=True))
        # Keep withdrawal scope certain while testing the missing final answer.
        turn = page["data"][0]
        turn["items"][0]["completedAt"] = turn["startedAt"] + 1
        save(current, page)
        self.cli("prepare", "draft", *self.scope, "--all-turns", "--id", self.name,
                 "--rules", "terms.json", "--out", "dated.json", "--map", "D=" + self.d)
        (self.cwd / "dated.json").replace(self.cwd / "draft.json")
        self.approve()
        row, = self.cli("audit", *self.scope, "--input", "approved.json")["cases"]
        self.assertEqual(row["versions"]["D"], self.d)
        self.assertEqual(row["pending"], [])
        self.assertIn("response", self.cli("review", "prepare", *self.link, "--out", "link.json",
                                           error=True))

    def test_unresolved_requirement_conflict_cannot_read_as_one_effective_rule(self):
        self.approve(edit=lambda e: e["requirements"].append(dict(
            e["requirements"][0], id="fromAnotherTurn", value=865)))
        self.assertIn("conflict", self.cli("review", "prepare", *self.link,
                                           "--out", "link.json", error=True))

    def test_approved_selection_can_limit_text_and_restate_manual_criteria(self):
        def add_clauses(entry):
            entry["requirements"].extend([
                dict(id="M1", field="labels", check="manual", **{"from": "U2"}),
                dict(id="S1", field="optional", check="json_equals", value=None, **{"from": "U2"})])

        self.approve(edit=add_clauses)
        data = self.draft()
        case = data["case"]
        self.assertEqual(case["clauses"][2]["text"], "")
        self.assertIn("null", case["clauses"][3]["text"])
        self.authorize(data)
        message = self.start(data, error=True)
        self.assertIn("C3", message)
        self.assertIn("limitation", message)
        case["clauses"][2]["text"] = "Preserve the requested labels."
        case["files"][0]["delivered"] = "list(dict.fromkeys(tags))"
        self.start(data, error=True)
        case["limitations"].append("Delivered excerpt only. Manual statement transcribed.")
        case["allow_external"] = True
        case["process"] = [dict(id="I1", kind="claim", text="MINT-417 internal text", approved=True)]
        self.start(data)
        first = self.cli("review", "preview", "--store", "round", "--role", "G1A")
        second = self.cli("review", "preview", "--store", "round", "--role", "G2")
        self.assertEqual(first["material"], second["material"])
        self.assertIn("MINT-417", json.dumps(first))
        self.assertNotIn("MINT-", json.dumps(second))
        self.assertEqual(second["material"]["files"][0]["delivered"], "list(dict.fromkeys(tags))")

    def test_working_snapshot_requires_same_selection_at_freeze(self):
        path = self.cwd / "repo/archive.py"
        raw = "print('delivered')\n"
        path.write_text(raw)
        capture = ("snapshot", "--repo", "repo", "--file", "archive.py")
        preview = self.cli(*capture)
        saved = self.cli(*capture, "--confirm", preview["id"], "--out", "snapshot.json")
        ref = dict(kind="snapshot", id=saved["id"])
        self.approve(edit=lambda e: e["corrections"][0].update(ref=ref))
        path.write_text("print('MINT-426 private new work')")
        self.cli("review", "prepare", *self.link, "--out", "missing.json", error=True)
        args = (*self.link, "--snapshot", "snapshot.json")
        self.cli("review", "prepare", *args, "--out", "linked.json")
        data = load(self.cwd / "linked.json")
        file, = data["case"]["files"]
        self.assertEqual(file["delivered"], raw)
        self.assertEqual(data["case"]["version"], saved["id"])
        self.authorize(data)
        self.start(data, error=True)
        self.start(data, extra=args)

    def test_lost_history_or_stale_observation_never_passes_a_cached_selection(self):
        self.approve()
        data = self.draft()
        self.authorize(data)
        path = self.cwd / "approved.json"
        manifest = load(path)
        manifest["entries"][0]["observations"] = {"D": self.base["observations"]["D"]}
        save(path, manifest)
        self.assertIn("observation", self.start(data, error=True))
        self.assertFalse((self.cwd / "round").exists())

    def test_removing_a_requirement_from_a_fresh_second_approval_changes_the_link(self):
        self.approve()
        linked = self.draft()
        self.authorize(linked)
        (self.cwd / "approved.json").rename(self.cwd / "original.json")
        self.approve(edit=lambda e: e["requirements"].pop())
        self.assertIn("changed", self.start(linked, error=True))

    def test_secret_assignment_in_selected_snapshot_is_never_issued(self):
        path = self.cwd / "repo/archive.py"
        path.write_text("client_secret = 'MINT-415'\nprint('count')\n")
        args = ("snapshot", "--repo", "repo", "--file", "archive.py")
        snap = self.cli(*args)
        self.cli(*args, "--confirm", snap["id"], "--out", "copy.json")
        ref = dict(kind="snapshot", id=snap["id"])
        self.approve(edit=lambda e: e["corrections"][0].update(ref=ref))
        inputs = (*self.link, "--snapshot", "copy.json")
        self.cli("review", "prepare", *inputs, "--out", "linked.json")
        draft = load(self.cwd / "linked.json")
        self.authorize(draft)
        self.start(draft, error=True, extra=inputs)
        draft["case"]["files"][0]["delivered"] = "print('count')"
        draft["case"]["limitations"].append("Only the final output call is included.")
        self.start(draft, extra=inputs)
        packet = self.cli("review", "preview", "--store", "round", "--role", "G1B")
        self.assertNotIn("MINT-", json.dumps(packet))

    def test_sensitive_and_embedded_assignments_require_private_transcription(self):
        def sensitive(entry):
            entry["requirements"].extend(
                {"id": f"new{n}", "from": "U2", "check": "json_equals",
                 "field": field, "value": v}
                for n, (field, v) in enumerate([
                    ("client_secret", "MINT-701"),
                    ("APIKey", "MINT-704"),
                    ("internal", {"Credentials": ["MINT-702"]}),
                    ("settings", [{"访问令牌": "MINT-703"}]),
                    ("reference", "/home/MINT-705"),
                ]))
        self.approve(edit=sensitive)
        draft = self.draft()
        for i, r in enumerate(draft["case"]["clauses"][2:]):
            with self.subTest(clause=i):
                self.assertEqual(r["text"], "")
        self.assertNotIn("MINT-70", json.dumps(draft))
        self.authorize(draft)
        self.start(draft, error=True)

    def test_changed_blind_material_needs_a_distinct_limitation(self):
        self.approve()
        original = self.draft()
        self.authorize(original)
        duplicate = original["case"]["limitations"][0]
        for change in ("excerpt", "reword"):
            draft = deepcopy(original)
            draft["case"]["allow_external"] = True
            args = self.link
            if change == "excerpt":
                side = draft["case"]["files"][0]
                side["delivered"] = side["delivered"][:10]
            else:
                args = (*args, "--reword", "C1")
                draft["case"]["clauses"][0]["text"] = "The integer version must be 1."
            for i, note in enumerate(("N/A", "未知，待定", duplicate, "  ".join(duplicate.upper().split()),
                                      duplicate.rstrip("."), duplicate.rstrip(".") + "。",
                                      "N/A — not available", "Not collected - N/A", "N/A + N/A")):
                edited = deepcopy(draft)
                edited["case"]["limitations"].append(note)
                with self.subTest(change=change, note=i):
                    self.assertIn("limitation", self.start(edited, error=True, extra=args,
                                                           store=f"attempt-{change}-{i}"))
            draft["case"]["limitations"].append(
                "Only the first ten characters are visible." if change == "excerpt"
                else "C1 restates the integer check in words.")
            self.start(draft, extra=args, store=change)
            packet = self.cli("review", "preview", "--store", change, "--role", "G2")
            self.assertEqual(packet["material"]["limitations"], draft["case"]["limitations"])

    def test_no_blank_excerpt_rule_substitution_or_silent_rewording(self):
        self.approve()
        draft = self.draft()
        self.authorize(draft)
        draft["case"]["limitations"].append("Only a subset is shown.")
        mutations = (lambda case: case.update(rules="different-rule-1"),
                     lambda case: case["files"][0].update(delivered="\n"),
                     lambda case: case["clauses"][0].update(text="New meaning, not acknowledged"))
        for i, edit in enumerate(mutations):
            with self.subTest(edit=i):
                altered = deepcopy(draft)
                edit(altered["case"])
                self.start(altered, error=True, store=f"round-{i}")
        draft["case"]["clauses"][0].update(text="The integer version must be 1.")
        self.start(draft, extra=(*self.link, "--reword", "C2"), error=True)
        self.start(draft, extra=(*self.link, "--reword", "C1"))

    def test_supporting_context_must_still_match_even_without_a_rule(self):
        self.approve(edit=lambda e: e.update(requirements=e["requirements"][-1:]))
        data = self.draft()
        self.authorize(data)
        path = self.cwd / "codex/page-2.json"
        page = load(path)
        page["data"][0]["items"][0]["content"][0]["text"] = "Changed context"
        save(path, page)
        error = self.start(data, error=True)
        self.assertIn("turn", error)
