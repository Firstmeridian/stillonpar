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
