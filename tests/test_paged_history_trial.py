"""Offline controls for the two-turn, loopback-only paginated history trial."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

from test_command import ROOT

TRANSPORT = ROOT / "tools/probe_transport_trial.py"
SERVER = ROOT / "tools/codex_trial.py"
VERSION = "codex-cli 0.180.0"


class PagedHistoryTrial(unittest.TestCase):
    def test_preview_does_not_start_a_client(self):
        with tempfile.TemporaryDirectory() as home:
            def attempt(*args):
                return subprocess.run([sys.executable, "-I", "-B", TRANSPORT, "--paged", *args],
                                      env={"HOME": home, "PATH": ""}, cwd=home, timeout=10,
                                      capture_output=True, text=True)
            result = attempt("--client", "0.180.0")
            self.assertEqual(result.returncode, 0, result.stderr)
            plan = json.loads(result.stdout)
            self.assertEqual(plan["mode"], "preview")
            self.assertFalse(plan["real_inference"])
            for part in ("/tmp", "127.0.0.1", "thread/read", "thread/items/list", "thread/turns/list",
                         "libseccomp", "--run", "0.180.0"):
                self.assertIn(part, str(plan))
            self.assertEqual(attempt("--skill").returncode, 2)
            self.assertEqual(attempt("--ru").returncode, 2)
            self.assertEqual(list(Path(home).iterdir()), [])

    def test_extra_environment_on_resume_cannot_silently_change_the_fixture(self):
        from stillonpar.probe.runner import ENVELOPE

        verify = runpy.run_path(str(TRANSPORT))["verify_request"]
        def message(role, text):
            return dict(role=role, content=[dict(text=text)])
        first, second = [json.dumps(dict(prompt=p, instructions=ENVELOPE, receipt=str(i)*32))
                         for i, p in enumerate(("one", "two"))]
        context = message("user", "<environment_context>test</environment_context>")
        items = [context, message("user", first), message("assistant", "answer"), message("user", second)]
        self.assertEqual(verify(items, ["one", "two"], [first, "answer"]), second)
        items.insert(-1, context)
        with self.assertRaises(ValueError):
            verify(items, ["one", "two"], [first, "answer"])

    def exercise(self, fault=None):
        check = runpy.run_path(str(SERVER))["check_paged"]
        thread = "private-thread"
        turns = [dict(thread=thread, id=f"private-{n}", status="completed",
                      started_at=7+n, completed_at=7+n,
                      items=[dict(id=f"{kind[0]}{n}", type=kind, text=f"private-{n}-{kind}",
                                  started_at_ms=7000+1000*n, completed_at_ms=7050+1000*n)
                             for kind in ("userMessage", "agentMessage")]) for n in range(2)]
        stored = {}
        for n, t in enumerate(turns):
            prompt, reply = t["items"]
            stored[t["id"]] = [
                dict(type="userMessage", id=f"u{n}", content=[dict(type="text", text=prompt["text"])]),
                dict(type="agentMessage", id=f"a{n}", text=reply["text"])]
            for item in stored[t["id"]]:
                item.update(startedAtMs=7000+1000*n, completedAtMs=7050+1000*n)
        if fault == "changed time":
            turns[1]["items"][0]["completed_at_ms"] += 1
        if fault == "changed id":
            turns[0]["items"][1]["id"] = "other"
        if fault == "interruption":
            turns[0]["status"] = "interrupted"

        def request(method, params):
            self.assertEqual(params["threadId"], thread)
            if method == "thread/read":
                self.assertIs(params["includeTurns"], False)
                return dict(result=dict(thread=dict(id=thread, source="exec", historyMode="paginated",
                                                    cliVersion="0.180.0", turns=[])))
            self.assertEqual(params["limit"], 1)
            cursor = params.get("cursor")
            token = "opaque-" + params.get("turnId", params.get("itemsView", "summary"))
            self.assertIn(cursor, (None, token))
            pos = int(cursor is not None)
            if method == "thread/items/list":
                self.assertEqual(params["sortDirection"], "asc")
                tid = params["turnId"]
                row = dict(turnId=tid, item=deepcopy(stored[tid][pos]))
                if fault == "wrong turn":
                    row["turnId"] = "other"
                if fault == "different item" and pos:
                    row["item"]["text"] = "different"
            else:
                self.assertEqual(method, "thread/turns/list")
                self.assertEqual(params.get("sortDirection", "desc"), "desc")
                view = params.get("itemsView", "summary")
                tid = turns[1-pos]["id"]
                row = dict(id=tid, itemsView=view, status="completed", startedAt=8-pos, completedAt=8-pos,
                           items=[] if view == "notLoaded" else deepcopy(stored[tid]))
                if fault == "different message" and row["items"]:
                    row["items"][1]["text"] = "different"
                if fault == "empty":
                    return dict(result=dict(data=[], nextCursor=None))
            next_cursor = token if not pos or fault == "cycle" else None
            return dict(result=dict(data=[row], nextCursor=next_cursor))

        with tempfile.TemporaryDirectory() as tmp:
            return check(request, Path(tmp), VERSION, turns)

    def test_full_export_and_independent_item_pages_retain_the_same_messages(self):
        result = self.exercise()
        self.assertNotIn("private", str(result))
        self.assertEqual(result["turn_pages"], 6)
        self.assertEqual(result["item_pages"], 4)
        self.assertTrue(result["page_bytes_unchanged"])
        for view, counts in (("full", (2, 4, 0, 0)), ("summary", (2, 4, 2, 4)),
                             ("notLoaded", (2, 0, 2, 6)), ("missing_older", (1, 2, 0, 1))):
            with self.subTest(view=view):
                row = result["projections"][view]
                self.assertEqual((row["turns"], row["messages"], row["incomplete_turns"], row["gaps"]),
                                 counts)

    def test_a_mismatched_or_missing_response_cannot_pass(self):
        for fault in ("wrong turn", "different item", "different message", "empty", "cycle",
                      "changed time", "changed id", "interruption"):
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                self.exercise(fault)
