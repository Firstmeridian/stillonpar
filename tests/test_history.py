"""Exercise only explicit copies of the synthetic Codex pages, offline."""

import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from stillonpar.history import load_histories, load_history

from test_command import copy_pages


class HistoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.pages = copy_pages(self.root / "export")
        self.index = self.pages / "index.json"
        self.manifest = json.loads(self.index.read_text(encoding="utf-8"))
        self.newer = self.pages / "page-1.json"
        self.older = self.pages / "page-2.json"
        self.page = json.loads(self.newer.read_text(encoding="utf-8"))
        self.turn = self.page["data"][0]

    @staticmethod
    def write(path, value):
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def test_read_only_export_can_be_edited_only_in_a_disposable_copy(self):
        original = self.index.read_bytes()
        self.index.chmod(0o444)
        self.pages.chmod(0o555)
        self.addCleanup(self.pages.chmod, 0o700)

        work = copy_pages(self.root / "work", source=self.pages)
        index = work / self.index.name
        self.assertEqual(index.read_bytes(), original)
        self.assertTrue(index.stat().st_mode & 0o200)
        self.assertTrue(work.stat().st_mode & 0o200)
        index.write_bytes(b"{}")
        (work / "added.json").write_bytes(b"[]")
        self.assertEqual(self.index.read_bytes(), original)
        self.assertFalse((self.pages / "added.json").exists())
        self.assertEqual(self.index.stat().st_mode & 0o777, 0o444)
        self.assertEqual(self.pages.stat().st_mode & 0o777, 0o555)

    def test_newest_first_keeps_item_order_locations_and_command_outcome(self):
        result = load_history(self.index)
        self.assertEqual(result["gaps"], [])
        first, second = result["turns"]
        self.assertEqual(first["source"], self.manifest["source"])
        self.assertEqual(first["thread"], self.manifest["pages"][0]["params"]["threadId"])
        self.assertEqual(first["items"][0]["id"], "u1")
        self.assertEqual(first["location"], {"index": 1, "page": 2, "turn": 1})
        self.assertEqual(second["location"]["page"], 1)
        self.assertEqual(second["id"], self.turn["id"])
        self.assertEqual(second["status"], "completed")
        self.assertEqual([i["id"] for i in second["items"]],
                         ["u2", "check-version", "edit-after-check", "a2"])
        _, command, edit, message = second["items"]
        self.assertEqual((command["type"], command["status"], command["exitCode"]),
                         ("commandExecution", "completed", 0))
        self.assertEqual((edit["position"], edit["type"]), (3, "fileChange"))
        self.assertEqual(message["type"], "agentMessage")
        self.assertTrue(second["edit_after_command"])
        self.assertFalse(first["edit_after_command"])
        zone = ZoneInfo("Asia/Taipei")
        self.assertEqual(datetime.fromtimestamp(second["started_at"], zone).day, 28)
        self.assertEqual(datetime.fromtimestamp(second["completed_at"], zone).day, 29)

    def test_omitted_manifest_page_and_absent_file_and_truncated_file(self):
        self.manifest["pages"].pop()
        short = self.write(self.pages / "short.json", self.manifest)
        self.older.unlink()
        for index in (short, self.index):
            result = load_history(index)
            self.assertTrue(result["gaps"])
            self.assertEqual([t["id"] for t in result["turns"]], [self.turn["id"]])
        self.older.write_text('{"data": [', encoding="utf-8")
        result = load_history(self.index)
        self.assertTrue(result["gaps"])
        self.assertEqual(len(result["turns"]), 1)

    def test_summary_in_request_or_response_item_cursor_or_unknown_content(self):
        params = self.manifest["pages"][0]["params"]
        for node, key, value in (
            (params, "itemsView", "summary"),
            (self.turn, "itemsView", "summary"),
            (self.turn, "nextItemsCursor", "opaque-value"),
            (self.turn, "truncated", True),
            (self.turn["items"][2], "type", "futureEvent"),
            (self.turn["items"][0]["content"][0], "type", "futureContent"),
            (self.manifest, "source", "codex-cli 99"),
        ):
            with self.subTest(key=key, value=value):
                old = node.get(key)
                node[key] = value
                self.write(self.index, self.manifest)
                self.write(self.newer, self.page)
                result = load_history(self.index)
                self.assertTrue(result["gaps"])
                self.assertEqual(len(result["turns"]), 2)
                self.assertEqual(result["turns"][1]["items"][0]["id"], "u2")
                node[key] = old

    def test_unrecognized_item_without_id_does_not_hide_known_events(self):
        self.turn["items"].insert(1, {"type": "futureEvent", "payload": "private-body"})
        self.write(self.newer, self.page)
        result = load_history(self.index)
        self.assertTrue(result["gaps"])
        self.assertNotIn("private-body", json.dumps(result))
        _, unknown, command, edit, claim = result["turns"][-1]["items"]
        self.assertEqual((unknown["position"], unknown["type"]), (2, "futureEvent"))
        self.assertEqual((command["exitCode"], edit["position"], claim["id"]), (0, 4, "a2"))

    def test_duplicate_item_ids_preserve_events_and_flag_ambiguity(self):
        self.turn["items"].append(self.turn["items"][0])
        self.write(self.newer, self.page)
        result = load_history(self.index)
        self.assertTrue(any("duplicate item" in gap for gap in result["gaps"]))
        self.assertEqual(len(result["turns"][-1]["items"]), 5)

    def test_cyclic_cursor_terminates_and_preserves_both_pages(self):
        old = json.loads(self.older.read_text(encoding="utf-8"))
        old["nextCursor"] = self.page["nextCursor"]
        self.write(self.older, old)
        result = load_history(self.index)
        self.assertTrue(result["gaps"])
        self.assertEqual(len(result["turns"]), 2)

    def test_cursor_order_preserves_undated_turn_even_if_index_pages_are_shuffled(self):
        old = json.loads(self.older.read_text(encoding="utf-8"))
        old["data"][0].pop("startedAt")
        old["data"][0].pop("completedAt")
        self.write(self.older, old)
        for old_page in (2, 1):
            with self.subTest(old_page=old_page):
                self.write(self.index, self.manifest)
                result = load_history(self.index)
                first, second = result["turns"]
                self.assertTrue(result["gaps"])
                self.assertEqual([first["items"][0]["id"], second["items"][0]["id"]], ["u1", "u2"])
                self.assertEqual(first["location"]["page"], old_page)
                self.assertIsNone(first["started_at"])
                self.assertIsNone(first["completed_at"])
                self.manifest["pages"].reverse()

        partial = self.write(self.pages / "partial.json",
                             dict(self.manifest, pages=self.manifest["pages"][:1]))
        result = load_histories([partial, self.index])
        self.assertEqual([t["items"][0]["id"] for t in result["turns"]], ["u1", "u2"])

    def test_same_cursor_with_conflicting_pages_preserves_events_and_flags_gap(self):
        extra = self.write(self.pages / "extra.json",
                           dict(self.page, data=[dict(self.turn, id="different")]))
        self.manifest["pages"].append(dict(self.manifest["pages"][0], file=extra.name))
        self.write(self.index, self.manifest)
        result = load_history(self.index)
        self.assertEqual(len(result["turns"]), 3)
        self.assertTrue(any("inconsistent pagination" in gap for gap in result["gaps"]))

    def test_archive_metadata_follows_each_occurrence_in_either_import_order(self):
        archived = self.write(self.pages / "archive.json", dict(self.manifest, archived=True))
        for order in ((archived, self.index), (self.index, archived)):
            with self.subTest(archive_first=order[0] == archived):
                result = load_histories(order)
                self.assertFalse(result["gaps"])
                self.assertEqual(len(result["turns"]), 2)
                for turn in result["turns"]:
                    self.assertFalse(turn["archived"])
                    self.assertEqual([loc["archived"] for loc in turn["locations"]],
                                     [index == archived for index in order])
        other = self.write(archived, dict(self.manifest, archived=True, source="codex-cli 99"))
        for order in ((other, self.index), (self.index, other)):
            result = load_histories(order)
            self.assertTrue(result["gaps"])
            for turn in result["turns"]:
                self.assertEqual(turn["sources"], [self.manifest["source"], "codex-cli 99"])
                self.assertEqual(turn["source"], self.manifest["source"])
                for loc in turn["locations"]:
                    expected = "codex-cli 99" if loc["archived"] else self.manifest["source"]
                    self.assertEqual(loc["source"], expected)

    def test_repeated_pages_and_exports_keep_sources_branches_and_revisions(self):
        self.manifest["pages"].append(self.manifest["pages"][0])
        self.write(self.index, self.manifest)
        result = load_histories([self.index, self.index])
        self.assertFalse(result["gaps"])
        self.assertEqual(len(result["turns"]), 2)
        self.assertEqual(len(result["turns"][1]["locations"]), 4)
        branch = self.write(self.pages / "fork.json", dict(self.manifest, branch="alternate"))
        self.assertEqual(len(load_histories([self.index, branch])["turns"]), 4)
        variant = copy_pages(self.root / "revised", source=self.pages)
        self.turn["items"][0]["content"][0]["text"] = "Revised requirement"
        self.write(variant / self.newer.name, self.page)
        result = load_histories([self.index, variant / self.index.name])
        original, revised = result["turns"][1:]
        self.assertEqual(original["id"], revised["id"])
        self.assertNotEqual(original["revision"], revised["revision"])
        self.assertTrue(result["gaps"])

    def test_archived_thread_cross_day_rework_interruption_and_cancellation(self):
        previous = copy_pages(self.root / "previous", source=self.pages)
        self.manifest["archived"] = True
        for page in self.manifest["pages"]:
            page["params"]["threadId"] = "different-session"
        self.write(self.index, self.manifest)
        self.turn["startedAt"] += 86400
        self.turn["completedAt"] += 86400
        self.turn["status"] = "interrupted"
        self.write(self.newer, self.page)
        old = json.loads(self.older.read_text(encoding="utf-8"))
        old["data"][0]["status"] = "cancelled"
        self.write(self.older, old)
        result = load_histories([self.index, previous / self.index.name])
        self.assertFalse(result["gaps"])
        self.assertEqual(len(result["turns"]), 4)
        archived = [t for t in result["turns"] if t["archived"]]
        self.assertEqual([t["status"] for t in archived], ["cancelled", "interrupted"])
        self.assertEqual(result["turns"][-1]["thread"], "different-session")

    def test_command_is_data_and_text_is_opt_in(self):
        marker = self.root / "should-not-exist"
        prompt, command, edit, message = self.turn["items"]
        command.update(command=f"touch {marker}", callId="tool-id", exitCode=7)
        self.turn["items"] = [prompt, edit, command, message]
        self.write(self.newer, self.page)
        result = load_history(self.index)
        newer = result["turns"][1]
        self.assertFalse(newer["edit_after_command"])
        self.assertEqual(newer["items"][2]["call_id"], "tool-id")
        self.assertEqual(newer["items"][2]["exitCode"], 7)
        serialized = json.dumps(result, ensure_ascii=False)
        for private in ("touch", str(marker), command["cwd"], command["aggregatedOutput"].strip(),
                        prompt["content"][0]["text"], message["text"], edit["changes"][0]["path"]):
            self.assertNotIn(private, serialized)
        visible = load_history(self.index, include_text=True)["turns"][1]["items"]
        self.assertIn("touch", visible[2]["command"])
        self.assertNotIn(str(marker), visible[2]["command"])
        self.assertEqual(visible[0]["text"], prompt["content"][0]["text"])
        self.assertEqual(visible[3]["text"], message["text"])
        self.assertEqual(visible[2]["command_sha256"], newer["items"][2]["command_sha256"])
        self.assertFalse(marker.exists())

    def test_missing_material_is_not_a_success(self):
        self.turn.pop("status")
        self.turn.pop("completedAt")
        self.turn["items"][1].pop("exitCode")
        self.write(self.newer, self.page)
        result = load_history(self.index)
        self.assertTrue(result["gaps"])
        later = result["turns"][-1]
        self.assertIsNone(later["completed_at"])
        self.assertIsNone(later["items"][1]["exitCode"])
        self.assertEqual(later["status"], "unknown")

    def test_reject_malformed_schema_or_pages_outside_selected_directory(self):
        params = self.manifest["pages"][0]["params"]
        reference = self.pages / "symlink.json"
        reference.symlink_to(self.newer)
        for bad in (
            dict(self.manifest, method="unsupported"),
            dict(self.manifest, pages={}),
            dict(self.manifest, pages=[{"file": "page-1.json", "params": {}}]),
            *(dict(self.manifest, pages=[{"file": file, "params": params}])
              for file in ("../outside.json", str(self.newer), reference.name)),
        ):
            self.write(self.index, bad)
            with self.assertRaises(ValueError):
                load_history(self.index)
        self.write(self.index, self.manifest)
        self.turn["startedAt"] = True
        self.write(self.newer, self.page)
        with self.assertRaises(ValueError):
            load_history(self.index)
        self.newer.write_text('{"data":[],"data":[],"nextCursor":null}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            load_history(self.index)
        self.newer.write_text('{"data":[],"value":NaN}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "non-finite"):
            load_history(self.index)

    def test_partial_page_cannot_supply_complete_turn_but_full_copy_can(self):
        full = copy_pages(self.root / "full", source=self.pages) / "index.json"
        self.write(self.newer, dict(self.page, truncated=True))
        partial = load_history(self.index)
        self.assertTrue(partial["gaps"])
        self.assertFalse(partial["turns"][-1]["complete"])
        for order in ((self.index, full), (full, self.index)):
            turn = load_histories(order)["turns"][-1]
            self.assertTrue(turn["complete"])
            self.assertEqual(len(turn["locations"]), 2)
