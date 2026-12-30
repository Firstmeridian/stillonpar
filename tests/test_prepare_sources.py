"""Synthetic saved page and uncompressed rollout contracts."""
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from stillonpar.history import load_history
from stillonpar.timeline import select

from test_command import ROOT, invoke


class SourceTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.rollout = self.root / "chosen.jsonl"
        self.start = 1800000000
        self.records = [{"type": "session_meta", "payload": {
            "id": "thread", "cli_version": "0.172.0-alpha.2", "cwd": "/private-custom",
            "base_instructions": {"text": "private-custom"}}}]
        self.event("task_started", turn_id="turn", started_at=self.start)
        self.declarations = {
            "format": "review-1",
            "entries": [{"id": "e", "task": "t", "kind": "delivery", "source": "M",
                         "at": datetime.fromtimestamp(self.start + 5.25, timezone.utc).isoformat(),
                         "turns": [{"id": "M", "thread": "thread", "turn": "turn"}]}]}

    def event(self, kind, **values):
        self.records.append({"type": "event_msg", "payload": {"type": kind, **values}})

    def save(self, extra=""):
        text = "".join(json.dumps(row) + "\n" for row in self.records)
        self.rollout.write_text(text + extra, encoding="utf-8")

    def history(self, **kwargs):
        self.save()
        return load_history(self.rollout, **kwargs)

    def test_legacy_message_pair_preserves_turn_without_private_content(self):
        self.event("user_message", message="private-custom")
        self.records.append({"type": "response_item", "payload": {
            "type": "message", "role": "user", "content": [{"text": "do not duplicate"}]}})
        self.event("agent_message", message="private-custom", phase="final_answer")
        self.event("task_complete", turn_id="turn", completed_at=self.start + 1)
        history = self.history()
        self.assertNotIn("private-custom", json.dumps(history))
        turn, = history["turns"]
        self.assertEqual(turn["thread"], "thread")
        self.assertEqual([i["type"] for i in turn["items"]], ["userMessage", "agentMessage"])
        self.assertTrue(turn["complete"])
        self.assertEqual(turn["locations"][0]["line"], 2)
        self.assertIn("rollout", turn["source"])
        self.assertIn("0.172.0-alpha.2", turn["source"])
        self.assertTrue(history["gaps"])  # a disk projection does not prove full tool coverage
        visible = self.history(include_text=True)["turns"][0]["items"][0]
        self.assertEqual(visible["text"], "private-custom")

    def test_paginated_items_keep_millisecond_bounds_and_never_execute_command(self):
        marker = self.root / "must-not-run"
        typed = [
            ("UserMessage", dict(content=[{"type": "text", "text": "size=1"}])),
            ("CommandExecution", dict(command=["touch", str(marker)], status="completed",
                                      exit_code=0, aggregated_output="private-custom")),
            ("FileChange", dict(changes={"private-custom": {}}, status="completed")),
            ("AgentMessage", dict(content=[{"type": "Text", "text": "Done"}],
                                  phase="final_answer")),
        ]
        for pos, (kind, values) in enumerate(typed, 1):
            self.event("item_completed", turn_id="turn", thread_id="thread",
                       item=dict(type=kind, id=f"item-{pos}", **values),
                       completed_at_ms=(self.start + 5) * 1000 + pos * 100)
        self.event("task_complete", turn_id="turn", completed_at=self.start + 5)
        result = self.history()
        turn, = result["turns"]
        self.assertEqual([i["type"] for i in turn["items"]],
                         ["userMessage", "commandExecution", "fileChange", "agentMessage"])
        self.assertTrue(turn["edit_after_command"])
        self.assertNotIn("private-custom", json.dumps(result))
        self.assertNotIn(str(marker), json.dumps(result))
        self.assertFalse(marker.exists())
        link, = select(result, self.declarations)["links"]
        self.assertEqual(link["turns"][0]["excluded_positions"], [3, 4])
        self.assertFalse(link["edit_after_command"])
        self.declarations["entries"][0]["at"] = datetime.fromtimestamp(
            self.start + 5.4, timezone.utc).isoformat()
        link, = select(result, self.declarations)["links"]
        self.assertEqual(link["turns"][0]["excluded_positions"], [])
        self.assertTrue(link["edit_after_command"])

    def test_partial_turn_attachment_and_unmatched_turn_are_not_confirmed(self):
        self.event("user_message", message="size=1", images=["private-custom"])
        self.event("agent_message", message="Unfinished")
        turn, = self.history()["turns"]
        self.assertFalse(turn["complete"])
        self.assertFalse(turn["items"][0]["complete"])
        self.event("task_complete", turn_id="another", completed_at=self.start + 5)
        turn, = self.history()["turns"]
        self.assertFalse(turn["complete"])
        self.assertIsNone(turn["completed_at"])

    def test_incomplete_json_line_preserves_known_events_with_gap_and_rejects_history_log(self):
        self.event("user_message", message="text")
        self.save('{"type": "event_msg", "payload": ')
        result = load_history(self.rollout)
        self.assertFalse(result["turns"][0]["complete"])
        self.assertTrue(any("line 4" in gap for gap in result["gaps"]))
        self.rollout.write_text('{"session_id":"thread","ts":123,"text":"private-custom"}\n')
        with self.assertRaisesRegex(ValueError, "session_meta"):
            load_history(self.rollout)
        link = self.root / "symlink.jsonl"
        link.symlink_to(self.rollout)
        with self.assertRaisesRegex(ValueError, "regular"):
            load_history(link)

    def test_reverted_or_inherited_history_is_not_replayed_by_guessing(self):
        self.records[0]["payload"]["history_base"] = {"thread_id": "private-custom"}
        self.event("user_message", message="size=1")
        self.event("agent_message", message="Done")
        self.event("task_complete", turn_id="turn", completed_at=self.start + 5)
        self.event("thread_rolled_back", num_turns=1)
        result = self.history()
        self.assertTrue(any("revert" in gap.lower() or "rollback" in gap.lower()
                            for gap in result["gaps"]))
        self.assertFalse(result["turns"][0]["complete"])
        self.assertNotIn("private-custom", json.dumps(result))

    def test_production_manifest_and_deferred_output_and_millisecond_page_items(self):
        folder = shutil.copytree(ROOT / "acceptance/synthetic/codex", self.root / "pages")
        path = folder / "index.json"
        index = json.loads(path.read_text())
        index.pop("fixture")
        index["format"] = "stillonpar-codex-pages-1"
        for page in index["pages"]:
            page["params"].pop("sortDirection")  # documented API default
        path.write_text(json.dumps(index))
        path = folder / "page-1.json"
        page = json.loads(path.read_text())
        turn = page["data"][0]
        cmd = turn["items"][1]
        cmd.update(outputDeferred=True, completedAtMs=turn["completedAt"] * 1000 + 1)
        path.write_text(json.dumps(page))
        result = load_history(folder / "index.json")
        self.assertTrue(any("deferred" in gap for gap in result["gaps"]))
        self.assertFalse(result["turns"][-1]["items"][1]["complete"])
        self.assertEqual(result["turns"][-1]["items"][1]["completed_at_ms"],
                         cmd["completedAtMs"])
        proc = invoke(self.root, "prepare", "list", "--index", folder / "index.json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("test_export", proc.stdout)

    def test_paginated_rollout_requires_unbroken_ordinals(self):
        self.records[0]["payload"]["history_mode"] = "paginated"
        for i, kind in enumerate(("UserMessage", "AgentMessage")):
            self.event("item_completed", turn_id="turn", thread_id="thread",
                       item=dict(type=kind, id=f"x{i}",
                                 content=[dict(type="Text" if i else "text", text="ok")]),
                       completed_at_ms=(self.start + i) * 1000)
        self.event("task_complete", turn_id="turn", completed_at=self.start + 2)
        for n, row in enumerate(self.records):
            row["ordinal"] = n
        self.assertTrue(self.history()["turns"][0]["complete"])
        for ordinal in (None, True, 1, 8):
            with self.subTest(ordinal=ordinal):
                self.records[2]["ordinal"] = ordinal
                result = self.history()
                self.assertTrue(any("ordinal" in gap for gap in result["gaps"]))
                self.assertFalse(result["turns"][0]["complete"])

    def test_no_turns_in_an_api_response_is_an_evidence_gap(self):
        folder = shutil.copytree(ROOT / "acceptance/synthetic/codex", self.root / "pages")
        path = folder / "index.json"
        index = json.loads(path.read_text())
        index["pages"] = index["pages"][:1]
        path.write_text(json.dumps(index))
        (folder / "page-1.json").write_text('{"data":[],"nextCursor":null}')
        self.assertTrue(load_history(path)["gaps"])

    def test_corrupt_record_within_completed_turn_does_not_disappear(self):
        self.event("user_message", message="size=1")
        self.event("agent_message", message="Done")
        self.event("task_complete", turn_id="turn", completed_at=self.start + 5)
        self.save()
        path = self.rollout
        lines = path.read_text().splitlines()
        lines.insert(3, '{"bad":')
        path.write_text("\n".join(lines) + "\n")
        result = load_history(path)
        self.assertFalse(result["turns"][0]["complete"])
        self.assertEqual(len(result["turns"][0]["items"]), 2)
