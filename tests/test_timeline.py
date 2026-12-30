import json
from pathlib import Path
import shutil
import tempfile
import unittest

from test_command import ROOT, invoke


class TimelineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for folder in ("first", "second"):
            shutil.copytree(ROOT / "acceptance/synthetic/codex", self.root / folder)
        index = self.root / "second/index.json"
        data = json.loads(index.read_text())
        for page in data["pages"]:
            self.thread = page["params"]["threadId"]
            page["params"]["threadId"] = "rework"
        index.write_text(json.dumps(data))
        self.old = json.loads((self.root / "first/page-2.json").read_text())["data"][0]["id"]
        self.latest = json.loads((self.root / "first/page-1.json").read_text())["data"][0]["id"]
        turns = [{"id": "ask", "thread": self.thread, "turn": self.old},
                 {"id": "send", "thread": self.thread, "turn": self.latest}]
        more = turns + [{"id": "again", "thread": "rework", "turn": self.latest}]
        self.entries = [
            dict(task="export", id="one", turns=turns, source="send", kind="delivery",
                 at="2026-12-29T00:01:10+08:00"),
            dict(task="export", id="two", turns=more, source="again", kind="delivery",
                 at="2026-12-30T00:00:00+08:00"),
            dict(task="other", id="near", turns=turns, source="send", kind="candidate",
                 at="2026-12-29T00:02:00+08:00"),
        ]

    def history(self, *args, fmt="json"):
        (self.root / "links.json").write_text(json.dumps({"format": "review-1", "entries": self.entries}))
        return invoke(self.root, "history", "--index", "first/index.json", "--index",
                      "second/index.json", "--index", "first/index.json",
                      "--links", "links.json", "--format", fmt, *args)

    def test_window_is_half_open_on_explicit_delivery_in_local_time(self):
        cmd = ("--since", "2026-12-29", "--until", "2026-12-30")
        local = self.history(*cmd, "--timezone", "Asia/Taipei")
        self.assertEqual(local.returncode, 0, local.stderr)
        data = json.loads(local.stdout)
        self.assertEqual([v["id"] for v in data["links"]], ["one"])
        self.assertEqual([v["id"] for v in data["candidates"]], ["near"])
        self.assertEqual(data["links"][0]["related"], ["two"])
        self.assertEqual(len(data["turns"]), 4)
        self.assertNotIn("python3 -m", local.stdout)
        utc = json.loads(self.history(*cmd).stdout)
        self.assertEqual([v["id"] for v in utc["links"]], ["two"])
        self.assertEqual(len(utc["links"][0]["turns"]), 3)

    def test_invalid_dates_and_ambiguous_inputs(self):
        for args in [("--since", "yesterday"), ("--timezone", "no-such-zone"),
                     ("--since", "2026-12-30", "--until", "2026-12-30")]:
            self.assertEqual(self.history(*args).returncode, 2)
        self.entries[0]["at"] = "2026-12-29T00:01:10"
        self.assertEqual(self.history().returncode, 2)

    def test_offsets_cannot_roll_over_or_lose_a_fraction_before_a_cutoff(self):
        for suffix in ("+00:60", "-01:75", "+24:00", "+05:00:60", ".1234567Z"):
            with self.subTest(suffix=suffix):
                self.entries[0]["at"] = "2026-12-29T00:01:10" + suffix
                self.assertEqual(self.history().returncode, 2)
        for suffix in ("-03:30", "+0545", ".123456000Z", "+00:00"):
            with self.subTest(suffix=suffix):
                self.entries[0]["at"] = "2026-12-29T00:01:10" + suffix
                self.assertEqual(self.history().returncode, 0)

    def test_same_time_rules_for_receipts_and_rollout_lines(self):
        from stillonpar.prepare_rollout import _recorded_us
        from stillonpar import timeline
        for stamp in ("1970-01-01T00:00:00+01:60", "1970-01-01T00:00:00.0000009Z",
                      "1970-01-01T00:00:00-0080", "1970-01-01?00:00:00Z"):
            with self.subTest(stamp=stamp):
                with self.assertRaises(ValueError):
                    _recorded_us({"timestamp": stamp})
                with self.assertRaises(ValueError):
                    timeline.strict_instant(stamp)
        self.assertEqual(_recorded_us({"timestamp": "1970-01-01T08:00:00.0000010+08:00"}), 1)
        self.assertIsNone(_recorded_us({}))

    def test_no_guessing_and_display_opt_in(self):
        bare = invoke(self.root, "history", "--index", "first/index.json", "--format", "json")
        self.assertEqual(json.loads(bare.stdout)["links"], [])
        view = self.history("--include-text", fmt="text")
        self.assertIn("python3 -m unittest", view.stdout)
        self.assertIn("exit=0", view.stdout)
        self.assertIn("fileChange", view.stdout)
        self.assertIn("delivery", view.stdout)
        self.assertIn("edit after command", view.stdout)
        self.assertNotIn("test_export", self.history(fmt="text").stdout)

    def test_unresolved_links_are_distinct_from_completed_or_cancelled(self):
        self.entries[0]["turns"][0]["turn"] = "missing"
        result = json.loads(self.history().stdout)
        self.assertTrue(result["links"][0]["gaps"])
        self.assertIsNone(result["links"][0]["turns"][0]["revision"])

    def test_retains_supplied_turn_pins_separately_when_unresolved(self):
        ref = self.entries[0]["turns"][0]
        ref.update(source_version="codex-cli 0.172.0-alpha.2", note="omit-this")
        resolved = json.loads(self.history().stdout)["links"][0]["turns"][0]
        self.assertEqual(resolved.get("source_version"), ref["source_version"])
        ref.update(revision=resolved["revision"], branch="other-branch")
        result = self.history()
        missing = json.loads(result.stdout)["links"][0]["turns"][0]
        self.assertIsNone(missing["revision"])
        self.assertIsNone(missing["branch"])
        keys = ("branch", "revision", "source_version")
        self.assertEqual(missing.get("supplied"), {k: ref[k] for k in keys})
        self.assertNotIn("omit-this", result.stdout)
        ref.update(branch=None, source_version="codex-cli 1.0.0")
        stale = json.loads(self.history().stdout)["links"][0]["turns"][0]
        self.assertEqual(stale.get("supplied"), {k: ref[k] for k in keys})
        ref.update(revision="omit-this", branch="/omit-this", source_version="omit-this/example")
        self.assertNotIn("omit-this", self.history().stdout)

    def test_bound_turns_flag_later_edit_and_display_failures(self):
        first = self.root / "first"
        old, new = (json.loads((first / f"page-{i}.json").read_text()) for i in (2, 1))
        test = new["data"][0]["items"].pop(1)
        test["status"] = "failed"
        old["data"][0]["items"].insert(1, test)
        for i, content in enumerate((new, old), start=1):
            (first / f"page-{i}.json").write_text(json.dumps(content))
        result = self.history()
        self.assertTrue(json.loads(result.stdout)["links"][0]["edit_after_command"])
        view = self.history(fmt="text")
        self.assertIn("status=failed", view.stdout)
        self.assertIn("edit after command", view.stdout)

    def test_crossing_turn_evidence_is_scoped_per_declaration(self):
        self.entries[0]["at"] = "2026-12-28T23:59:45+08:00"
        data = json.loads(self.history().stdout)
        early, later = data["links"]
        self.assertFalse(early["edit_after_command"])
        self.assertTrue(early["gaps"])
        self.assertTrue(later["edit_after_command"])
        self.assertTrue(any(t["edit_after_command"] for t in data["turns"]))

    def test_different_revisions_do_not_count_as_different_turns(self):
        second = self.root / "second"
        index = json.loads((self.root / "first/index.json").read_text())
        (second / "index.json").write_text(json.dumps(index))
        page = json.loads((second / "page-1.json").read_text())
        page["data"][0]["items"][0]["content"][0]["text"] = "Revised instruction"
        (second / "page-1.json").write_text(json.dumps(page))
        self.entries = self.entries[:1]
        turns = [t for t in json.loads(self.history().stdout)["turns"] if t["id"] == self.latest]
        self.entries[0]["turns"] = [
            dict(id=alias, thread=t["thread"], turn=t["id"], revision=t["revision"])
            for alias, t in zip(("ask", "send"), turns, strict=True)
        ]
        self.assertEqual(self.history().returncode, 2)
