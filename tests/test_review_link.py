"""Start a blind review from one approved audit, using the installed CLI."""
from copy import deepcopy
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
