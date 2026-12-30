"""Synthetic page and rollout times at, before and after one declared handoff."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from stillonpar.history import load_histories
from stillonpar.order import ordered_instructions
from test_command import invoke


BASE = 1798473580


def stamp(us, base=BASE):
    return (datetime.fromtimestamp(base, timezone.utc) + timedelta(microseconds=us)).isoformat()


class HistoryPrecision(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        git = ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.org"]
        env = {"PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
        for args in (["init", "-q", "-b", "sample", "repo"],
                     ["-C", "repo", "commit", "--allow-empty", "-qm", "fixture"],
                     ["-C", "repo", "rev-parse", "HEAD"]):
            result = subprocess.check_output(git + args, cwd=self.root, env=env)
        self.oid = result.decode().strip()

    def cli(self, *args):
        result = invoke(self.root, *args, "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def audit(self, path, at):
        entry = {
            "id": "delivery", "task": "sample", "kind": "delivery", "at": at,
            "source": "U1", "turns": [{"id": "U1", "thread": "sample", "turn": "one"}],
            "requirements": [{"id": "R", "from": "U1", "field": "version", "approved": True,
                              "check": "integer_equals", "value": 1}],
            "versions": {s: {"kind": "commit", "id": self.oid} for s in "DN"},
            "observations": {s: dict(version=self.oid, checker="fixture-1", environment="offline",
                                     output_json='{"version":1}') for s in "DN"},
        }
        (self.root / "review.json").write_text(json.dumps(dict(format="review-1", entries=[entry])))
        return self.cli("audit", "--repo", "repo", "--index", path,
                        "--input", "review.json")["cases"][0]

    def page(self, user, answer, *, thread="sample", base=BASE, end=10, **fields):
        items = [dict(type="userMessage", id="prompt", content=[dict(type="text", text="version=1")],
                      **user), dict(type="agentMessage", id="answer", text="Done", **answer)]
        turn = dict(id="one", itemsView="full", items=items, status="completed", startedAt=base,
                    completedAt=None if end is None else base + end, **fields)
        page = self.root / f"{thread}-page.json"
        page.write_text(json.dumps(dict(data=[turn], nextCursor=None)))
        index = self.root / f"{thread}.json"
        params = dict(threadId=thread, sortDirection="asc", itemsView="full")
        index.write_text(json.dumps(dict(format="stillonpar-codex-pages-1", source="codex-cli 0.172.0-alpha.2",
                                         method="thread/turns/list", pages=[dict(file=page.name, params=params)])))
        return index

    def rollout(self, *, start=100_000, user=200_000, reply=2_100_000, end=3_100_000, thread="sample"):
        rows = [dict(type="session_meta", payload=dict(id=thread, cli_version="0.172.0-alpha.2"))]
        for offset, event in (
                (start, dict(type="task_started", turn_id="one", started_at=BASE)),
                (user, dict(type="user_message", message="version=1")),
                (reply, dict(type="agent_message", message="Done", phase="final_answer")),
                (end, dict(type="task_complete", turn_id="one", completed_at=BASE + end // 1_000_000))):
            row = dict(type="event_msg", payload=event)
            if offset is not None:
                row["timestamp"] = stamp(offset)
            rows.append(row)
        path = self.root / f"{thread}.jsonl"
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        return path

    def test_rollout_last_fraction_does_not_cross_a_day_or_arrive_early(self):
        # BASE is twenty seconds before local midnight in Taipei.
        path = self.rollout(reply=None, end=19_999_900)
        listed = self.cli("prepare", "list", "--index", path, "--until", "2026-12-29",
                          "--timezone", "Asia/Taipei")
        self.assertEqual([t["candidate_at"] for t in listed["turns"]], [stamp(19_999_900)])
        self.assertEqual(self.audit(path, stamp(19_999_899))["verdicts"], {"D": "UNKNOWN", "N": "PASS"})
        self.assertEqual(self.audit(path, stamp(19_999_900))["action"], "PASS")

    def test_microsecond_response_and_instruction_are_inclusive_only_at_cutoff(self):
        path = self.rollout(user=200_001, reply=2_999_900)
        for at, delivery, now in ((200_000, "UNKNOWN", "UNKNOWN"), (200_001, "UNKNOWN", "PASS"),
                                  (2_999_899, "UNKNOWN", "PASS"), (2_999_900, "PASS", "PASS")):
            with self.subTest(at=at):
                cutoff = datetime.fromisoformat(stamp(at)).astimezone(timezone(timedelta(hours=8)))
                self.assertEqual(self.audit(path, cutoff.isoformat())["verdicts"], {"D": delivery, "N": now})

    def test_submicrosecond_reply_cannot_be_silently_rounded_down(self):
        path = self.rollout(reply=2_123_456)
        original = path.read_text()
        for suffix, expected in (("000", "PASS"), ("001", "UNKNOWN")):
            with self.subTest(suffix=suffix):
                path.write_text(original.replace(".123456+", f".123456{suffix}+"))
                case = self.audit(path, stamp(2_123_456))
                self.assertEqual(case["verdicts"], {"D": expected, "N": "PASS"})

    def test_only_start_and_undated_items_share_the_listed_turn_end(self):
        ms = BASE * 1000
        for user, answer, end in (
                (dict(startedAtMs=ms + 1200), dict(completedAtMs=ms + 10300), 10_300_000),
                (dict(startedAt=BASE + 1, startedAtMs=ms + 1000), dict(completedAtMs=ms + 10300), 10_300_000),
                ({}, dict(startedAtMs=ms + 9500, completedAtMs=None), 10_000_000),
                (dict(completedAtMs=ms + 1000), dict(startedAtMs=ms + 10100), 10_100_000)):
            with self.subTest(user=user, answer=answer):
                path = self.page(user, answer)
                row, = self.cli("prepare", "list", "--index", path)["turns"]
                self.assertEqual(row["candidate_at"], stamp(end))
                self.assertEqual(self.audit(path, stamp(end - 1))["verdicts"]["D"], "UNKNOWN")
                self.assertEqual(self.audit(path, row["candidate_at"])["action"], "PASS")

    def test_missing_end_cannot_bound_a_start_only_answer(self):
        path = self.page(dict(completedAtMs=BASE * 1000 + 100), dict(startedAtMs=BASE * 1000 + 200),
                         end=None)
        self.assertEqual(self.audit(path, stamp(12_000_000))["verdicts"], {"D": "UNKNOWN", "N": "PASS"})

    def test_precise_time_does_not_complete_a_partial_item(self):
        ms = BASE * 1000
        for index, now in ((0, "UNKNOWN"), (1, "PASS")):
            with self.subTest(index=index):
                items = [dict(completedAtMs=ms + 100), dict(startedAtMs=ms + 200)]
                items[index]["truncated"] = True
                path = self.page(*items)
                self.assertEqual(self.audit(path, stamp(11_000_000))["verdicts"], {"D": "UNKNOWN", "N": now})

    def test_approval_uses_the_candidate_end_but_rejects_a_premature_override(self):
        ms = BASE * 1000
        path = self.page(dict(startedAtMs=ms + 1200, completedAtMs=None), dict(completedAtMs=ms + 10300))
        common = ("--repo", "repo", "--index", path)
        draft = ("prepare", "draft", *common, "--all-turns", "--suggest")
        self.cli(*draft, "--at", stamp(10_299_999), "--out", "early.json")
        approve = ("prepare", "approve", *common, "--input")
        self.assertEqual(invoke(self.root, *approve, "early.json").returncode, 2)
        self.cli(*draft, "--out", "draft.json")
        preview = self.cli(*approve, "draft.json")
        self.assertEqual(preview["entries"][0]["at"], stamp(10_300_000))

    def test_precise_start_cannot_follow_an_instruction_or_declaration(self):
        ms = BASE * 1000
        for start, at, expected in ((100, 500_000, "PASS"), (900, 500_000, "RECOVER"),
                                    (900, 11_000_000, "RECOVER"), (1500, 11_000_000, "RECOVER")):
            with self.subTest(start=start, at=at):
                path = self.page(dict(completedAtMs=ms + 200), dict(completedAtMs=ms + 300),
                                 startedAtMs=ms + start)
                self.assertEqual(self.audit(path, stamp(at))["action"], expected)
        self.assertEqual(self.audit(self.rollout(start=200_001), stamp(5_000_000))["action"], "RECOVER")

    def test_precise_start_and_end_within_one_second_must_be_consistent(self):
        ms = BASE * 1000
        path = self.page({}, {}, startedAtMs=ms + 900, completedAtMs=ms + 100, end=0)
        self.assertEqual(self.audit(path, stamp(1_000_000))["action"], "RECOVER")
        row, = self.cli("prepare", "list", "--index", path)["turns"]
        self.assertIsNone(row["candidate_at"])
        path = self.page({}, {}, startedAtMs=ms + 900, end=0)
        row, = self.cli("prepare", "list", "--index", path)["turns"]
        self.assertEqual(row["candidate_at"], stamp(900_000))
        self.assertEqual(self.audit(path, row["candidate_at"])["action"], "PASS")

    def test_history_flags_conflicting_item_time_before_any_declaration(self):
        ms = BASE * 1000
        path = self.page(dict(completedAtMs=ms + 200), dict(startedAtMs=ms + 900, completedAtMs=ms + 800))
        data = self.cli("history", "--index", path)
        self.assertTrue(data["gaps"])
        self.assertEqual([i["complete"] for i in data["turns"][0]["items"]], [True, False])
        self.assertEqual(self.audit(path, stamp(11_000_000))["verdicts"], {"D": "UNKNOWN", "N": "PASS"})

    def test_coarse_start_does_not_reverse_a_page_within_one_second(self):
        path = self.page({}, {}, startedAtMs=BASE * 1000 + 200, end=0)
        page = self.root / "sample-page.json"
        data = json.loads(page.read_text())
        second = dict(data["data"][0], id="two", completedAt=BASE + 5)
        second.pop("startedAtMs")
        data["data"].append(second)
        page.write_text(json.dumps(data))
        draft = self.cli("prepare", "draft", "--index", path, "--repo", "repo", "--all-turns",
                         "--out", "draft.json")
        self.assertEqual(draft["candidate_at"], stamp(5_000_000))
        entry, = json.loads((self.root / "draft.json").read_text())["entries"]
        self.assertEqual([ref["turn"] for ref in entry["turns"]], ["one", "two"])

    def test_late_millisecond_is_not_available_at_a_float_rounded_cutoff(self):
        # One microsecond is below the resolution of POSIX float seconds here.
        base = 18000000000
        path = self.page(dict(completedAtMs=base * 1000 + 100), dict(completedAtMs=base * 1000 + 2000),
                         base=base)
        self.assertEqual(self.audit(path, stamp(1_999_999, base))["verdicts"], {"D": "UNKNOWN", "N": "PASS"})
        self.assertEqual(self.audit(path, stamp(2_000_000, base))["action"], "PASS")

    def test_overlapping_turns_compare_precise_instructions_and_keep_ties_uncertain(self):
        first = self.rollout(user=200_101)
        for when, ordered in ((200_100, False), (200_101, False), (200_102, True), (None, False)):
            with self.subTest(when=when):
                second = self.rollout(thread="other", user=when)
                left, right = load_histories([first, second])["turns"]
                self.assertIs(ordered_instructions(left, right), ordered)

    def test_undated_instruction_can_only_follow_an_earlier_nonoverlapping_bound(self):
        first = self.page(dict(completedAtMs=BASE * 1000 + 200), {})
        for ms, ordered in ((199, False), (200, False), (201, True)):
            with self.subTest(ms=ms):
                other = self.page({}, {}, thread="other", startedAtMs=BASE * 1000 + ms)
                left, right = load_histories([first, other])["turns"]
                self.assertIs(ordered_instructions(left, right), ordered)

    def test_whole_second_end_can_overlap_late_precise_source(self):
        first = self.page({}, {}, end=3)
        second = self.rollout(start=500_000, user=600_000, thread="other", end=3_999_900)
        result = invoke(self.root, "prepare", "draft", "--repo", "repo", "--index", first,
                        "--index", second, "--all-turns", "--out", "draft.json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--turn", result.stderr)

    def test_mixed_units_need_a_feasible_timeline(self):
        ms = BASE * 1000
        path = self.page(dict(startedAt=BASE, completedAtMs=ms + 400),
                         dict(startedAtMs=ms + 1500, completedAt=BASE + 1),
                         startedAtMs=ms + 300)
        self.assertFalse(self.cli("history", "--index", path)["gaps"])
        self.assertEqual(self.audit(path, stamp(1_499_999))["verdicts"], {"D": "UNKNOWN", "N": "PASS"})
        self.assertEqual(self.audit(path, stamp(2_000_000))["action"], "PASS")
        for bad in (dict(startedAtMs=ms + 2000, completedAt=BASE + 1),
                    dict(startedAtMs=ms + 1300, completedAt=BASE + 1, completedAtMs=ms + 1200)):
            path = self.page(dict(completedAtMs=ms + 400), bad, end=3)
            self.assertEqual(self.audit(path, stamp(3_000_000))["verdicts"]["D"], "UNKNOWN")

    def test_turn_milliseconds_are_usable_without_duplicate_whole_seconds(self):
        ms = BASE * 1000
        path = self.page(dict(completedAtMs=ms + 300), {}, startedAtMs=ms + 100,
                         completedAtMs=ms + 4500, end=None)
        src = self.root / "sample-page.json"
        page = json.loads(src.read_text())
        del page["data"][0]["startedAt"]
        src.write_text(json.dumps(page))
        row, = self.cli("prepare", "list", "--index", path)["turns"]
        self.assertEqual(row["candidate_at"], stamp(4_500_000))
        self.assertEqual(self.audit(path, stamp(4_499_999))["verdicts"], {"D": "UNKNOWN", "N": "PASS"})
        self.assertEqual(self.audit(path, stamp(4_500_000))["action"], "PASS")

    def test_turn_bound_narrows_a_coarse_withdrawal_interval(self):
        ms = BASE * 1000
        first = self.page(dict(completedAt=BASE + 1), {}, completedAtMs=ms + 1200, end=1)
        for delta in (1199, 1200, 1201, 1500):
            other = self.page(dict(completedAtMs=ms + delta), {}, thread="other")
            turns = {t["thread"]: t for t in load_histories([first, other])["turns"]}
            with self.subTest(delta=delta):
                self.assertEqual(ordered_instructions(turns["sample"], turns["other"]), delta > 1200)

    def test_explicit_overlap_takes_whole_range_of_coarse_source_end(self):
        from stillonpar.timeline import bind
        support = self.page({}, {}, base=BASE + 1, end=0, thread="other",
                            startedAtMs=BASE * 1000 + 1400, completedAtMs=BASE * 1000 + 1700)
        entry = dict(id="E", task="job", kind="delivery", at=stamp(1_900_000), source="reply",
                     turns=[dict(id="support", thread="other", turn="one"),
                            dict(id="reply", thread="sample", turn="one")])
        for explicit in (None, 1300, 1700):
            source = self.page(dict(completedAtMs=BASE * 1000 + 100), {}, end=1,
                               completedAtMs=None if explicit is None else BASE * 1000 + explicit)
            by_turn = {(t["thread"], t["id"]): [t] for t in load_histories([source, support])["turns"]}
            if explicit == 1300:
                with self.assertRaises(ValueError):
                    bind(entry, by_turn)
            else:
                self.assertFalse(bind(entry, by_turn)["gaps"])

    def test_proven_end_before_clarification_overrides_coarse_or_missing_start(self):
        from stillonpar.timeline import bind
        ms = BASE * 1000
        support = self.page(dict(completedAtMs=ms + 1500), {}, base=BASE + 1, end=0,
                            thread="other", startedAtMs=ms + 1400, completedAtMs=ms + 1600)
        entry = dict(id="E", task="job", kind="delivery", at=stamp(1_900_000), source="reply",
                     turns=[dict(id="support", thread="other", turn="one"),
                            dict(id="reply", thread="sample", turn="one")])
        for missing in (False, True):
            for end in (1200, 1700):
                with self.subTest(missing=missing, end=end):
                    src = self.page(dict(completedAtMs=ms + 1100), {}, base=BASE + 1, end=0,
                                    completedAtMs=ms + end)
                    if missing:
                        path = self.root / "sample-page.json"
                        page = json.loads(path.read_text())
                        del page["data"][0]["startedAt"]
                        path.write_text(json.dumps(page))
                    by_turn = {(t["thread"], t["id"]): [t] for t in load_histories([src, support])["turns"]}
                    if end == 1200:
                        with self.assertRaisesRegex(ValueError, "chronological"):
                            bind(entry, by_turn)
                    else:
                        self.assertFalse(bind(entry, by_turn)["gaps"])

    def test_rollout_line_timestamp_still_bounds_turn_without_payload_seconds(self):
        path = self.rollout(reply=None, end=3_123_456)
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        del rows[1]["payload"]["started_at"], rows[-1]["payload"]["completed_at"]
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        row, = self.cli("prepare", "list", "--index", path)["turns"]
        self.assertEqual(row["candidate_at"], stamp(3_123_456))
        self.assertEqual(self.audit(path, stamp(3_123_455))["verdicts"], {"D": "UNKNOWN", "N": "PASS"})
        self.assertEqual(self.audit(path, stamp(3_123_456))["action"], "PASS")
