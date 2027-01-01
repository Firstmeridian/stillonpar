"""Independent checks of timing, provenance, suggested literals and field coverage."""
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from stillonpar.history import load_history
from test_command import ROOT, invoke


def stamp(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat()


def write(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


class PreparationCounterexamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.demo = Path(work.name) / "sample"
        subprocess.run([sys.executable, "-I", ROOT / "acceptance/demo.py", cls.demo], check=True)
        cls.repo = cls.demo / "repo"

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.index = self.root / "index.json"
        self.manifest = json.loads((self.demo / "codex/index.json").read_text())
        self.manifest["pages"] = self.manifest["pages"][:1]
        write(self.index, self.manifest)
        self.page = self.root / "page-1.json"
        self.data = json.loads((self.demo / "codex/page-1.json").read_text())
        self.data["nextCursor"] = None
        self.turn = self.data["data"][0]
        self.items = self.turn["items"]
        self.items[0]["content"][0]["text"] = "version=1"
        write(self.page, self.data)
        data = json.loads((self.demo / "review.json").read_text())
        self.entry = next(e for e in data["entries"] if e["id"] == "newsletter")
        self.entry["turns"] = self.entry["turns"][-1:]
        self.entry["requirements"] = self.entry["requirements"][:1]
        self.entry["requirements"][0]["from"] = "U2"
        self.entry.pop("test")

    def cli(self, *args):
        p = invoke(self.root, *args, "--format", "json")
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def audit(self, *indexes):
        write(self.root / "review.json", {"format": "review-1", "entries": [self.entry]})
        options = [arg for path in indexes for arg in ("--index", path)]
        return self.cli("audit", "--repo", self.repo, "--input", "review.json",
                        *options)["cases"][0]

    def rollout(self, user_time=0.1, **start):
        base = self.turn["completedAt"]
        rows = [{"type": "session_meta", "payload": {"id": "thread", "cli_version": "0.172.0-alpha.2"}}]
        for at, kind, fields in [
            (0, "task_started", dict(turn_id="turn", started_at=base, **start)),
            (user_time, "user_message", dict(message="version=1")),
            (1.9, "agent_message", dict(message="Done", phase="final_answer")),
            (1.95, "task_complete", dict(turn_id="turn", completed_at=base + 1)),
        ]:
            rows.append(dict(timestamp=stamp(base + at), type="event_msg", payload=dict(type=kind, **fields)))
        self.entry["turns"] = [dict(id="U2", thread="thread", turn="turn")]
        path = self.root / "selected.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        return path

    def test_rollout_envelope_times_bound_legacy_messages(self):
        base = self.turn["completedAt"]
        for prompt, now in [(0.1, "PASS"), (1.5, "UNKNOWN")]:
            with self.subTest(prompt=prompt):
                path = self.rollout(prompt)
                self.entry["at"] = stamp(base + 1.25)
                self.assertEqual(self.audit(path)["verdicts"], {"D": "UNKNOWN", "N": now})
        path = self.rollout()
        row, = self.cli("prepare", "list", "--index", path)["turns"]
        self.assertEqual(row["candidate_at"], stamp(base + 1.95))
        self.entry["at"] = row["candidate_at"]
        self.assertEqual(self.audit(path)["action"], "PASS")

    def test_inconsistent_or_incomplete_turn_start_cannot_supply_evidence(self):
        self.entry["at"] = stamp(self.turn["completedAt"] + 2)
        for start in (dict(thread_id="another"), dict(truncated=True)):
            with self.subTest(start=start):
                path = self.rollout(**start)
                self.assertEqual(self.audit(path)["verdicts"], {"D": "UNKNOWN", "N": "UNKNOWN"})

    def test_undated_items_use_latest_known_milliseconds_of_turn(self):
        end = self.turn["completedAt"]
        for field in ("completedAtMs", "startedAtMs"):
            with self.subTest(field=field):
                self.items[1][field] = end * 1000 + 900
                write(self.page, self.data)
                self.entry["at"] = stamp(end + .25)
                self.assertEqual(self.audit(self.index)["verdicts"], {"D": "UNKNOWN", "N": "UNKNOWN"})
                self.entry["at"] = stamp(end + 1)
                self.assertEqual(self.audit(self.index)["action"], "PASS")
                self.items[1].pop(field)

    def test_response_outside_exact_turn_end_is_unavailable(self):
        end = self.turn["completedAt"]
        self.turn["completedAtMs"] = end * 1000 + 250
        self.items[-1]["completedAtMs"] = end * 1000 + 900
        write(self.page, self.data)
        self.entry["at"] = stamp(end + 1)
        self.assertEqual(self.audit(self.index)["verdicts"], {"D": "UNKNOWN", "N": "PASS"})

    def test_complete_evidence_must_come_from_pinned_version(self):
        turn, = load_history(self.index)["turns"]
        self.entry["turns"][0].update(revision=turn["revision"], source_version=turn["source"])
        self.assertEqual(self.audit(self.index)["action"], "PASS")
        other = self.root / "other.json"
        write(other, dict(self.manifest, source="codex-cli 9.8.7"))
        self.manifest["pages"][0]["params"]["itemsView"] = "summary"
        write(self.index, self.manifest)
        for indexes in ((self.index,), (other,), (self.index, other), (other, self.index)):
            with self.subTest(indexes=indexes):
                self.assertEqual(self.audit(*indexes)["verdicts"], {"D": "UNKNOWN", "N": "UNKNOWN"})
        row, = self.cli("prepare", "list", "--index", self.index, "--index", other)["turns"]
        self.assertEqual(row["source"], "codex-cli 9.8.7")

    def test_suggestions_preserve_unicode_and_skip_sensitive_suffixes(self):
        for n, (text, allowed) in enumerate([
                ('tags=["New\u00a0York","a\u200db"]', {"tags": ["New\u00a0York", "a\u200db"]}),
                ("private-key=1234\nversion=1", {"version": 1})]):
            with self.subTest(n=n):
                self.items[0]["content"][0]["text"] = text
                write(self.page, self.data)
                out = self.root / f"draft-{n}.json"
                self.cli("prepare", "draft", "--repo", self.repo, "--index", self.index,
                         "--all-turns", "--suggest", "--out", out)
                entry, = json.loads(out.read_text())["entries"]
                actual = {r["field"]: r.get("value") for r in entry["requirements"]}
                self.assertEqual(actual, allowed)

    def test_field_trial_counts_turn_with_truncated_message_once(self):
        self.items[0]["truncated"] = True
        self.items[1]["outputDeferred"] = True
        write(self.page, self.data)
        result = subprocess.run([sys.executable, "-I", ROOT / "tools/wsl_trial.py",
                                 "--index", self.index], check=True, capture_output=True, text=True)
        self.assertEqual(json.loads(result.stdout)["incomplete_turns"], 1)

    def test_git_ranking_uses_latest_end_even_if_turns_overlap(self):
        end = self.turn["completedAt"]
        self.items[1]["completedAtMs"] = end * 1000 + 900
        other = copy.deepcopy(self.turn)
        other.update(id="other", startedAt=other["startedAt"] + 1, completedAt=end - 17)
        other["items"][1].pop("completedAtMs")
        self.data["data"].insert(0, other)
        write(self.page, self.data)
        rows = self.cli("prepare", "list", "--index", self.index, "--repo", self.repo)
        first = rows["git_candidates"][0]
        self.assertEqual(first["committed_at"] - first["offset_seconds"], end + .9)

    def overlapping(self, command_second=True, timed=True, user_offsets=(1, 4)):
        other = self.root / "second.json"
        before, after = copy.deepcopy(self.turn), copy.deepcopy(self.turn)
        start = before["startedAt"]
        before["completedAt"] = start + 10
        after.update(id="followup", startedAt=start + 1, completedAt=start + 11)
        command, edit = self.items[1:3]
        command.update(id="test")
        if timed:
            command.update(completedAtMs=(start + (3 if command_second else 8)) * 1000)
            edit.update(completedAtMs=(start + (8 if command_second else 3)) * 1000)
        for turn, event, offset, text in (
                (before, edit if command_second else command, user_offsets[0], "version=2"),
                (after, command if command_second else edit, user_offsets[1], "withdraw version")):
            turn["items"][0]["content"][0]["text"] = text
            if offset is not None:
                turn["items"][0]["completedAtMs"] = (start + offset) * 1000
            turn["items"][1:-1] = [event]
        write(self.page, dict(self.data, data=[before]))
        write(self.root / "other-page.json", dict(self.data, data=[after]))
        index = copy.deepcopy(self.manifest)
        index["pages"][0]["file"] = "other-page.json"
        index["pages"][0]["params"]["threadId"] = "second"
        write(other, index)
        self.entry.update(source="U3", at=stamp(start + 12),
                          test=dict(source="U3" if command_second else "U2",
                                    item="test", assertion="version"))
        self.entry["turns"] = self.entry["turns"][:1] + [
            {"thread": "second", "turn": "followup", "id": "U3"}]
        return other

    def test_cross_session_edit_uses_event_time_or_declares_a_gap(self):
        for order, timed, wanted in ((True, True, True), (False, True, False), (False, False, None)):
            with self.subTest(order=order, timed=timed):
                if not timed:
                    for event in self.items[1:3]:
                        event.pop("completedAtMs", None)
                other = self.overlapping(order, timed)
                case = self.audit(self.index, other)
                self.assertIs(case["edit_after_test"], wanted)
                self.assertIs(case["edit_after_command"], wanted)
                if wanted is None:
                    self.assertIn("order", " ".join(case["gaps"]))

    def test_cross_session_withdrawal_needs_ordered_instructions(self):
        self.entry["requirements"][0].update(until="U3", value=2)
        self.entry["requirements"].append(dict(self.entry["requirements"][0],
                                               id="active", field="version", value=1, until=None))
        for i, offsets in enumerate(((1, 4), (7, 2), (2, 2), (None, None))):
            with self.subTest(offsets=offsets):
                other = self.overlapping(user_offsets=offsets)
                case = self.audit(self.index, other)
                self.assertEqual(case["action"], "PASS" if not i else "RECOVER")
                self.assertEqual(len(case["withdrawn"]), int(not i))
                name = f"draft{i}.json"
                self.cli("prepare", "draft", "--repo", self.repo, "--index", self.index,
                         "--index", other, "--all-turns", "--suggest", "--out", name)
                rule = json.loads((self.root / name).read_text())["entries"][0]["requirements"][0]
                self.assertEqual(rule.get("until"), "U2" if not i else None)

    def test_explicit_handoff_may_start_before_overlapping_clarification(self):
        second = self.overlapping(user_offsets=(1, 2))
        path = self.root / "other-page.json"
        page = json.loads(path.read_text())
        clarification = page["data"][0]
        clarification["completedAt"] = self.turn["startedAt"] + 9
        clarification["items"][0]["content"][0]["text"] = "withdraw version. version=1"
        clarification["items"][-1]["phase"] = "commentary"
        write(path, page)
        inputs = ("--repo", self.repo, "--index", self.index, "--index", second)
        handoff, change = self.cli("prepare", "list", *inputs)["turns"]
        obs = self.entry["observations"]
        self.cli("prepare", "draft", *inputs, "--turn", change["token"], "--turn", handoff["token"],
                 "--suggest", "--map", "D=" + obs["D"]["version"], "--map", "N=" + obs["N"]["version"],
                 "--test", "U1:2", "--assertion", "version", "--out", "draft.json")
        draft, = json.loads((self.root / "draft.json").read_text())["entries"]
        self.assertEqual(draft["at"], handoff["candidate_at"])
        self.assertEqual(draft["source"], "U2")
        self.assertEqual(draft["turns"][0]["thread"], "second")
        self.assertEqual(draft["requirements"][1]["until"], "U1")
        approve = ("prepare", "approve", *inputs, "--input", "draft.json")
        preview = self.cli(*approve)
        self.cli(*approve, "--confirm", preview["confirmation"], "--out", "approved.json")
        approved = ("--repo", self.repo, "--input", "approved.json")
        self.cli("prepare", "template", *approved, "--out", "checks.json")
        checks = json.loads((self.root / "checks.json").read_text())
        for row in checks["records"]:
            row.update(obs[row["stage"]])
        write(self.root / "checks.json", checks)
        self.cli("prepare", "observe", *approved, "--observations", "checks.json", "--out", "ready.json")
        case, = self.cli("audit", *inputs, "--input", "ready.json")["cases"]
        self.assertEqual(case["action"], "PASS")
        self.assertEqual(case["withdrawn"], [{"id": "R2", "from": "U2", "until": "U1"}])
        self.assertTrue(case["edit_after_test"])

    def test_bulk_selection_cannot_guess_a_later_tied_or_undated_handoff(self):
        other = self.overlapping()
        start = self.turn["startedAt"]
        for n, end in enumerate((start + 12, start + 11, None)):
            with self.subTest(end=end):
                page = json.loads(self.page.read_text())
                page["data"][0]["completedAt"] = end
                write(self.page, page)
                p = invoke(self.root, "prepare", "draft", "--repo", self.repo, "--index", self.index,
                           "--index", other, "--all-turns", "--at", stamp(start + 12),
                           "--out", f"guess-{n}.json")
                self.assertEqual(p.returncode, 2, p.stderr)
                self.assertIn("--turn", p.stderr)
                self.assertIn("last", p.stderr)
                self.assertFalse((self.root / f"guess-{n}.json").exists())

    def test_legacy_withdrawal_before_its_clause_in_alias_order_needs_event_proof(self):
        self.entry["requirements"][0]["from"] = "U3"
        self.entry["requirements"].append(dict(self.entry["requirements"][0], id="old",
                                               field="size", value=2, until="U2"))
        for offsets, valid in [((8, 2), True), ((2, 8), False), ((2, 2), False), ((None, None), False)]:
            with self.subTest(offsets=offsets):
                other = self.overlapping(user_offsets=offsets)
                for path, text in ((self.page, "withdraw size"),
                                   (self.root / "other-page.json", "size=2, version=1")):
                    page = json.loads(path.read_text())
                    page["data"][0]["items"][0]["content"][0]["text"] = text
                    write(path, page)
                case = self.audit(self.index, other)
                self.assertEqual(case["action"], "PASS" if valid else "RECOVER")
                self.assertEqual(case["pending"], [] if valid else ["old"])
                self.assertEqual(len(case["withdrawn"]), int(valid))

    def test_a_timed_delivery_can_prove_overlap_without_a_turn_end(self):
        other = self.overlapping()
        self.entry["turns"].reverse()
        self.entry["source"] = "U2"
        start = self.turn["startedAt"]
        page = json.loads(self.page.read_text())
        source = page["data"][0]
        source["completedAt"] = None
        reply = source["items"][-1]
        for offset, phase in ((0, "final_answer"), (13, "final_answer"), (10, "commentary")):
            reply.update(completedAtMs=(start + offset) * 1000, phase=phase)
            write(self.page, page)
            write(self.root / "review.json", {"format": "review-1", "entries": [self.entry]})
            p = invoke(self.root, "audit", "--repo", self.repo, "--input", "review.json",
                       "--index", self.index, "--index", other)
            with self.subTest(offset=offset, phase=phase):
                self.assertEqual(p.returncode, 2)
                self.assertIn("chronological order", p.stderr)
        reply.update(completedAtMs=(start + 10) * 1000, phase="final_answer")
        write(self.page, page)
        inputs = ("--repo", self.repo, "--index", self.index, "--index", other)
        with self.subTest(command="audit"):
            self.assertTrue(self.audit(self.index, other)["delivery_confirmed"])
        with self.subTest(command="draft"):
            listing = self.cli("prepare", "list", *inputs)["turns"]
            delivery, change = sorted(listing, key=lambda t: t["candidate_at"] is not None)
            self.assertIsNone(delivery["candidate_at"])
            self.cli("prepare", "draft", *inputs, "--turn", change["token"], "--turn",
                     delivery["token"], "--at", self.entry["at"], "--suggest", "--out", "draft.json")
            draft, = json.loads((self.root / "draft.json").read_text())["entries"]
            self.assertEqual(draft["source"], "U2")
            self.assertEqual(draft["at"], self.entry["at"])

    def test_precise_end_or_event_limits_a_supporting_start_known_only_to_the_second(self):
        self.check_open_source("size=3", False)

    def test_coarse_withdrawal_context_uses_its_own_time_not_source_overlap(self):
        self.check_open_source("withdraw version", True)

    def check_open_source(self, message, withdrawal):
        other = self.overlapping()
        start = self.turn["startedAt"]
        page = json.loads(self.page.read_text())
        source = page["data"][0]
        source["completedAt"] = None
        source["items"] = [source["items"][0], source["items"][-1]]
        source["items"][-1].update(completedAtMs=start * 1000 + 6100, phase="final_answer")
        write(self.page, page)
        path = self.root / "other-page.json"
        page = json.loads(path.read_text())
        support = page["data"][0]
        support.update(startedAt=start + 6, completedAt=start + 6)
        support["items"] = [support["items"][0]]
        support["items"][0]["content"][0]["text"] = message
        inputs = ("--repo", self.repo, "--index", self.index, "--index", other)
        for n, (end, event, ok) in enumerate(((6050, 6030, True), (6050, None, True),
                                              (None, 6030, True), (None, None, False),
                                              (None, 5999, False), (6200, 6101, False))):
            with self.subTest(end=end, event=event):
                # Ordinary support needs an overlap witness. A withdrawal
                # may follow the reply or span it, provided the complete
                # messages establish order before the handoff at +7 s.
                valid_waiver = withdrawal and event != 5999
                support["completedAtMs"] = start * 1000 + end if end else None
                support["items"][0]["completedAtMs"] = start * 1000 + event if event else None
                write(path, page)
                listing = self.cli("prepare", "list", *inputs)["turns"]
                delivery, change = sorted(listing, key=lambda t: t["candidate_at"] is not None)
                out = self.root / f"draft-{n}.json"
                result = invoke(self.root, "prepare", "draft", *inputs,
                                "--turn", change["token"], "--turn", delivery["token"],
                                "--at", stamp(start + 7), "--suggest", "--out", out)
                self.assertEqual(result.returncode, 0 if ok or valid_waiver else 2, result.stderr)
                self.assertEqual(out.exists(), ok or valid_waiver)
                if ok or valid_waiver:
                    entry, = json.loads(out.read_text())["entries"]
                    self.assertEqual(entry["source"], "U2")
                    if valid_waiver:
                        self.assertEqual(entry["requirements"][0]["until"], "U1")
                        preview = self.cli("prepare", "approve", *inputs, "--input", out)
                        waiver, = preview["entries"][0]["withdrawal_evidence"]
                        self.assertEqual(waiver["at_delivery"], "before")
                        self.assertEqual(waiver["status"], "withdrawn")
                        if event == 6101:
                            self.assertEqual(waiver["relative_to_response"], "after")
                else:
                    self.assertIn("chronological order", result.stderr)

    def test_reversed_nonoverlapping_turns_and_example_order_remain_invalid(self):
        other = self.overlapping()
        self.entry["turns"].reverse()
        self.entry["source"] = "U2"
        for end in (self.turn["startedAt"], None):
            with self.subTest(end=end):
                page = json.loads(self.page.read_text())
                page["data"][0]["completedAt"] = end
                write(self.page, page)
                write(self.root / "review.json", {"format": "review-1", "entries": [self.entry]})
                p = invoke(self.root, "audit", "--repo", self.repo, "--input", "review.json",
                           "--index", self.index, "--index", other)
                self.assertEqual(p.returncode, 2)
        write(self.root / "policy.json", {
            "format": "example-1", "turns": [{"id": "U2"}, {"id": "U3"}],
            "requirements": [{"id": "old", "from": "U3", "until": "U2"}], "cases": [{"id": "one"}]})
        p = invoke(self.root, "audit", "--input", "policy.json")
        self.assertEqual(p.returncode, 2)
        self.assertIn("later turn", p.stderr)
