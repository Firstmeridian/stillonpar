"""An explicit declaration may follow the last response of its source."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_command import invoke


class ResponseCutoff(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        git = ["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.org"]
        env = {"PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
        for args in (["init", "-q", "repo"], ["-C", "repo", "commit", "--allow-empty", "-qm", "test"],
                     ["-C", "repo", "rev-parse", "HEAD"]):
            result = subprocess.check_output(git + args, cwd=self.root, env=env)
        oid = result.decode().strip()
        self.entry = {
            "id": "delivery", "task": "example", "kind": "delivery", "at": "1970-01-01T00:00:10Z",
            "source": "A", "turns": [dict(id=t, thread=t, turn="one") for t in ("B", "A")],
            "requirements": [
                {"id": "size", "from": "A", "approved": True, "field": "size",
                 "check": "integer_equals", "value": 1},
                {"id": "items", "from": "A", "until": "B", "approved": True, "field": "items",
                 "check": "integer_equals", "value": 3}],
            "versions": {s: dict(kind="commit", id=oid) for s in "DN"},
            "observations": {s: dict(version=oid, checker="fixture-1", environment="offline",
                                     output_json='{"size":1,"items":2}') for s in "DN"},
        }

    def page(self, thread, text, at, *, answer=None, end=9000):
        items = [dict(id="prompt", type="userMessage", completedAtMs=at,
                      content=[dict(type="text", text=text)])]
        if answer is not None:
            items.append(dict(id="reply", type="agentMessage", phase="final_answer", text="Done",
                              completedAtMs=answer))
        turn = dict(id="one", itemsView="full", items=items, status="completed",
                    startedAtMs=1000 if thread == "A" else 2000, completedAtMs=end)
        name = f"{thread}-page.json"
        (self.root / name).write_text(json.dumps(dict(data=[turn], nextCursor=None)))
        params = dict(threadId=thread, sortDirection="asc", itemsView="full")
        index = dict(format="stillonpar-codex-pages-1", method="thread/turns/list",
                     source="codex-cli 0.172.0-alpha.2", pages=[dict(file=name, params=params)])
        (self.root / f"{thread}.json").write_text(json.dumps(index))

    def audit(self, ext="json"):
        data = {"format": "review-1", "entries": [self.entry]}
        (self.root / "review.json").write_text(json.dumps(data))
        result = invoke(self.root, "audit", "--input", "review.json", "--repo", "repo",
                        "--index", f"A.{ext}", "--index", f"B.{ext}", "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)["cases"][0]

    def modify_turn(self, thread, change):
        path = self.root / f"{thread}-page.json"
        page = json.loads(path.read_text())
        change(page["data"][0])
        path.write_text(json.dumps(page))

    def test_reply_content_and_temporal_evidence_are_separate(self):
        for what, mode, when, late in (
                ("new", "truncated", 4000, False), ("withdraw", "truncated", 5000, False),
                ("new", "truncated", 5001, True), ("withdraw", "truncated", 8000, True),
                ("new", "empty", 5500, True), ("withdraw", "missing", 6000, False),
                ("new", "missing", 6001, True), ("withdraw", "commentary", 8000, True),
                ("new", "commentary", 5500, False), ("new", "conflict", 8000, True)):
            with self.subTest(what=what, mode=mode, when=when):
                rule = self.entry["requirements"][1]
                rule["from"] = "A" if what == "withdraw" else "B"
                rule["until"] = "B" if what == "withdraw" else None
                self.page("A", "size=1 items=3" if what == "withdraw" else "size=1",
                          1500, answer=None if mode == "missing" else 5000, end=6000)
                self.page("B", "withdraw items" if what == "withdraw" else "items=3", when)
                if mode != "missing":
                    changes = {"empty": {"text": ""}, "commentary": {"phase": "commentary"},
                               "truncated": {"truncated": True}, "conflict": {"completedAt": 4}}
                    self.modify_turn("A", lambda t: t["items"][-1].update(changes[mode]))
                case = self.audit()
                self.assertEqual(case["verdicts"]["D"], "UNKNOWN")
                self.assertEqual(case["verdicts"]["N"], "UNKNOWN" if late else
                                 "PASS" if what == "withdraw" else "FAIL")
                self.assertEqual(case["pending"], ["items"] if late else [])
                self.assertEqual(bool(case["withdrawn"]), what == "withdraw" and not late)
                self.assertEqual(case["action"], "FIX" if what == "new" and not late else "RECOVER")

    def test_unusable_reply_cannot_restore_an_earlier_delivery(self):
        self.page("B", "withdraw items", 3000)
        for at, expected in ((6500, "PASS"), (None, "UNKNOWN"), (11000, "PASS")):
            with self.subTest(at=at):
                self.page("A", "size=1 items=3", 1500, answer=5000, end=12000)
                self.modify_turn("A", lambda t: t["items"].append(
                    dict(t["items"][-1], id="replacement", completedAtMs=at)))
                self.assertEqual(self.audit()["verdicts"]["D"], expected)

    def test_completion_evidence_precedes_array_order_for_multiple_answers(self):
        self.page("B", "withdraw items", 5500)
        for reverse in (False, True):
            for damaged in ("early", "late", None):
                with self.subTest(reverse=reverse, damaged=damaged):
                    self.page("A", "size=1 items=3", 1500, answer=5000, end=8000)
                    def add_reply(turn):
                        proto = turn["items"].pop()
                        a = dict(proto, id="early", truncated=damaged == "early")
                        b = dict(proto, id="late", completedAtMs=6000, truncated=damaged == "late")
                        turn["items"].extend([b, a] if reverse else [a, b])
                    self.modify_turn("A", add_reply)
                    row = self.audit()
                    self.assertEqual(row["verdicts"]["D"], "UNKNOWN" if damaged == "late" else "PASS")
                    self.assertEqual(row["verdicts"]["N"], "PASS")
                    self.assertEqual(row["pending"], [])
                    self.assertEqual(len(row["withdrawn"]), 1)

    def test_tied_final_answers_retain_local_order_but_order_cycles_cannot_support_d(self):
        self.page("B", "withdraw items", 3000)
        for times, damaged, expected in (
                ([5000, 5000], 0, "PASS"), ([5000, 5000], 1, "UNKNOWN"),
                ([6000, None, 4000], None, "UNKNOWN"),
                ([6000, None, 4000, 7000], None, "PASS")):
            with self.subTest(times=times, damaged=damaged):
                self.page("A", "size=1 items=3", 1500, answer=5000, end=8000)
                def answers(turn):
                    proto = turn["items"].pop()
                    turn["items"].extend(dict(proto, id=str(i), completedAtMs=t,
                                              truncated=i == damaged) for i, t in enumerate(times))
                self.modify_turn("A", answers)
                self.assertEqual(self.audit()["verdicts"]["D"], expected)

    def test_guided_approval_stops_an_instruction_after_a_truncated_reply(self):
        self.page("A", "size=1", 1500, answer=5000, end=6000)
        self.modify_turn("A", lambda t: t["items"][-1].update(truncated=True))
        self.page("B", "items=3", 5500)
        common = ("--repo", "repo", "--index", "A.json", "--index", "B.json")
        listing = invoke(self.root, "prepare", "list", *common, "--format", "json")
        source, support = json.loads(listing.stdout)["turns"]
        oid = self.entry["versions"]["N"]["id"]
        draft = invoke(self.root, "prepare", "draft", *common, "--turn", support["token"],
                       "--turn", source["token"], "--suggest", "--at", self.entry["at"],
                       "--map", "D=" + oid, "--map", "N=" + oid, "--out", "draft.json")
        self.assertEqual(draft.returncode, 0, draft.stderr)
        preview = invoke(self.root, "prepare", "approve", *common, "--input", "draft.json")
        self.assertEqual(preview.returncode, 2, preview.stderr)
        self.assertIn("clause 1 needs review", preview.stderr)
        self.assertNotIn("items=3", preview.stderr)

    def test_named_later_test_is_retained_but_cannot_support_the_earlier_response(self):
        self.entry["test"] = dict(source="B", item="check", assertion="size")
        self.page("A", "size=1 items=3", 1500, answer=5000, end=6000)
        for when in (4000, 5000, 5001, 8000):
            with self.subTest(when=when):
                self.page("B", "withdraw items", 2500)
                self.modify_turn("B", lambda t: t["items"].append(dict(
                    id="check", type="commandExecution", command="recorded", completedAtMs=when,
                    status="completed", exitCode=0)))
                case = self.audit()
                self.assertEqual(case["self_check"]["exit_code"], 0)
                self.assertEqual(case["action"], "PASS")
                self.assertEqual("self-check after" in " ".join(case["gaps"]), when > 5000)

    def test_withdrawal_after_the_final_reply_cannot_clear_a_requirement(self):
        for end, when in ((6000, 4000), (6000, 8000), (9000, 8000)):
            with self.subTest(end=end, when=when):
                self.page("A", "size=1 items=3", 1500, answer=5000, end=end)
                self.page("B", "withdraw items", when)
                case = self.audit()
                if when == 4000:
                    self.assertEqual(case["action"], "PASS")
                    self.assertEqual([w["id"] for w in case["withdrawn"]], ["items"])
                else:
                    self.assertEqual(case["action"], "RECOVER")
                    self.assertEqual(case["pending"], ["items"])
                    self.assertEqual(case["withdrawn"], [])
                    self.assertEqual(case["active"], ["size"])
                    self.assertIn("after the delivery response", " ".join(case["gaps"]))

    def test_new_instructions_cannot_create_a_failure_after_the_reply(self):
        rule = self.entry["requirements"][1]
        rule.pop("until")
        rule["from"] = "B"
        self.page("A", "size=1", 1500, answer=5000)
        for when in (4000, 5000, None, 8000):
            with self.subTest(when=when):
                self.page("B", "items=3", when)
                case = self.audit()
                # A tie or an overlapping undated turn cannot establish lateness.
                self.assertEqual(case["action"], "RECOVER" if when == 8000 else "FIX")
                self.assertEqual(case["pending"], ["items"] if when == 8000 else [])

    def test_prepare_requires_correction_before_approving_a_late_withdrawal(self):
        self.page("A", "size=1 items=3", 1500, answer=5000, end=6000)
        common = ("--repo", "repo", "--index", "A.json", "--index", "B.json")
        for when in (4000, 8000):
            with self.subTest(when=when):
                self.page("B", "withdraw items", when)
                listing = invoke(self.root, "prepare", "list", *common, "--format", "json")
                source, support = json.loads(listing.stdout)["turns"]
                name = f"draft{when}.json"
                draft = invoke(self.root, "prepare", "draft", *common, "--turn", support["token"],
                               "--turn", source["token"], "--suggest", "--at", self.entry["at"],
                               "--out", name)
                self.assertEqual(draft.returncode, 0, draft.stderr)
                preview = invoke(self.root, "prepare", "approve", *common, "--input", name)
                self.assertEqual(preview.returncode, 2 if when == 8000 else 0, preview.stderr)
                if when == 8000:
                    self.assertRegex(preview.stderr, r"entry 1, clause [1-9]")
                    self.assertIn("delivery response", preview.stderr)
                    self.assertNotIn("withdraw items", preview.stderr)

    def test_rollout_envelopes_distinguish_one_microsecond_after_the_reply(self):
        for thread, events in (
                ("A", [("01", dict(type="task_started", turn_id="one")),
                       ("01.5", dict(type="user_message", message="size=1 items=3")),
                       ("05.000001", dict(type="agent_message", phase="final_answer", message="Done")),
                       ("06", dict(type="task_complete", turn_id="one"))]),
                ("B", [("02", dict(type="task_started", turn_id="one")),
                       ("05.000002", dict(type="user_message", message="withdraw items")),
                       ("09", dict(type="task_complete", turn_id="one"))])):
            rows = [dict(type="session_meta", payload=dict(id=thread, cli_version="0.172.0-alpha.2"))]
            rows.extend(dict(timestamp=f"1970-01-01T00:00:{time}Z", type="event_msg", payload=body)
                        for time, body in events)
            (self.root / f"{thread}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        case = self.audit("jsonl")
        self.assertEqual(case["action"], "RECOVER")
        self.assertEqual(case["pending"], ["items"])
