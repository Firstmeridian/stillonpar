"""Merge cursor order across explicitly selected, synthetic Codex exports."""

from itertools import product
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from stillonpar.history import load_histories
from stillonpar.order import ordered_instructions
from test_command import invoke


class SelectionOrderTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def index(self, name, ids, direction="asc", *, thread="same", branch=None,
              fields=None, repeat=False):
        turns = []
        for identifier in ids:
            prompt = dict(type="userMessage", id="request",
                          content=[dict(type="text", text="version=1")])
            turn = dict(id=identifier, items=[prompt], itemsView="full", status="completed",
                        startedAt=10, completedAt=10)
            turn.update((fields or {}).get(identifier, {}))
            turns.append(turn)
        if direction == "desc":
            turns.reverse()
        page = self.root / f"{name}-page.json"
        page.write_text(json.dumps(dict(data=turns, nextCursor=None)))
        params = dict(threadId=thread, sortDirection=direction, itemsView="full")
        pages = [dict(file=page.name, params=params)] * (2 if repeat else 1)
        index = self.root / f"{name}.json"
        index.write_text(json.dumps(dict(format="stillonpar-codex-pages-1",
                                         source="codex-cli 0.172.0-alpha.2",
                                         method="thread/turns/list", branch=branch, pages=pages)))
        return index

    def test_shared_turn_respects_both_cursors_and_keeps_each_location(self):
        for first, second in product(("asc", "desc"), repeat=2):
            left = self.index("left", "AB", first)
            right = self.index("right", "BCD", second)
            positions = {left: 2 if first == "asc" else 1, right: 1 if second == "asc" else 3}
            for order in ((left, right), (right, left)):
                with self.subTest(first=first, second=second, selected=order[0].stem):
                    result = load_histories(order)
                    self.assertFalse(result["gaps"])
                    turns = result["turns"]
                    self.assertEqual([t["id"] for t in turns], list("ABCD"))
                    self.assertEqual([(loc["index"], loc["turn"]) for loc in turns[1]["locations"]],
                                     [(1, positions[order[0]]), (2, positions[order[1]])])
                    self.assertFalse(ordered_instructions(turns[0], turns[1]))

    def test_nested_and_repeated_pages_allow_an_intermediate_turn(self):
        partial = self.index("partial", "AC")
        full = self.index("full", "ABC", "desc", repeat=True)
        rest = self.index("rest", "CDE")
        result = load_histories([rest, partial, full, partial])
        self.assertFalse(result["gaps"])
        self.assertEqual([t["id"] for t in result["turns"]], list("ABCDE"))
        self.assertEqual([len(t["locations"]) for t in result["turns"]], [4, 2, 5, 1, 1])

    def test_undated_and_coarse_turns_between_precise_starts(self):
        fields = {"A": dict(startedAtMs=10_300), "B": dict(startedAt=None, completedAt=None),
                  "D": dict(startedAtMs=10_700)}
        parts = [self.index(name, name, fields=fields) for name in ("CD", "BC", "AB")]
        other = self.index("other", "XY", thread="other",
                           fields={"X": dict(startedAtMs=10_100), "Y": dict(startedAtMs=10_800)})
        result = load_histories([*parts, other])
        self.assertEqual([t["id"] for t in result["turns"]], list("XABCDY"))
        self.assertTrue(result["gaps"])
        self.assertFalse(any("order" in gap for gap in result["gaps"]))
        self.assertIsNone(result["turns"][2]["started_at"])
        self.assertIsNone(result["turns"][3].get("started_at_ms"))

    def test_other_threads_and_branches_can_observe_opposite_orders(self):
        one = self.index("one", "AB")
        two = self.index("two", "BA", thread="other")
        fork = self.index("fork", "BA", branch="fork")
        result = load_histories([one, two, fork])
        self.assertFalse(result["gaps"])
        self.assertEqual([(t["thread"], t["branch"], t["id"]) for t in result["turns"]],
                         [("same", None, "A"), ("other", None, "B"), ("same", "fork", "B"),
                          ("same", None, "B"), ("other", None, "A"), ("same", "fork", "A")])

    def test_revisions_share_a_cursor_position_without_sharing_provenance(self):
        left = self.index("left", "AB")
        right = self.index("right", "BCD", fields={"B": dict(status="interrupted")})
        result = load_histories([right, left])
        self.assertTrue(any("multiple revisions" in gap for gap in result["gaps"]))
        self.assertEqual([t["id"] for t in result["turns"]], list("ABBCD"))
        revised, original = result["turns"][1:3]
        self.assertNotEqual(revised["revision"], original["revision"])
        self.assertEqual([(t["status"], [loc["index"] for loc in t["locations"]])
                          for t in (revised, original)], [("interrupted", [1]), ("completed", [2])])

    def test_conflicting_cursors_keep_every_turn_and_report_an_order_gap(self):
        indexes = [self.index(name, name) for name in ("AB", "BC", "CA")]
        result = load_histories(indexes)
        self.assertCountEqual([t["id"] for t in result["turns"]], list("ABC"))
        self.assertTrue(all(len(t["locations"]) == 2 for t in result["turns"]))
        self.assertTrue(any("order" in gap for gap in result["gaps"]))

    def test_conflicting_cursor_cannot_reverse_known_times(self):
        fields = {"A": dict(startedAtMs=10_900), "C": dict(startedAtMs=10_100)}
        result = load_histories([self.index(name, name, fields=fields) for name in ("AB", "BC")])
        ids = [t["id"] for t in result["turns"]]
        self.assertLess(ids.index("C"), ids.index("A"))
        self.assertTrue(any("order" in gap for gap in result["gaps"]))

    def test_bulk_source_needs_an_uncontested_chain_or_a_definite_end_order(self):
        subprocess.run(["git", "init", "-q", "repo"], cwd=self.root, check=True)
        left = self.index("left", "AB")
        later = self.index("later", "C", fields={"C": dict(startedAt=11, completedAt=11)})
        disconnected = self.index("separate", "C")
        right = self.index("right", "BC")
        reverse = self.index("conflict", "BA")
        duplicate = self.index("duplicate", "BA")
        self._merge_pages(duplicate, left)
        listed = invoke(self.root, "prepare", "list", "--index", left, "--format", "json")
        first, second = [row["token"] for row in json.loads(listed.stdout)["turns"]]
        cases = (([left, reverse], False), ([duplicate], False), ([left, disconnected], False),
                 ([disconnected, left], False), ([right, left], True), ([later, left], True))
        for n, (paths, allowed) in enumerate(cases):
            with self.subTest(paths=[p.stem for p in paths]):
                out = self.root / f"draft-{n}.json"
                inputs = [s for p in paths for s in ("--index", p)]
                args = ["prepare", "draft", "--repo", "repo", *inputs, "--out", out]
                result = invoke(self.root, *args, "--all-turns")
                if not allowed:
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertIn("--turn", result.stderr)
                    self.assertFalse(out.exists())
                    result = invoke(self.root, *args, "--turn", first, "--turn", second)
                self.assertEqual(result.returncode, 0, result.stderr)
                entry, = json.loads(out.read_text())["entries"]
                self.assertEqual(entry["turns"][-1]["turn"], "C" if allowed else "B")

    def _merge_pages(self, index, other):
        manifest = json.loads(index.read_text())
        manifest["pages"].extend(json.loads(other.read_text())["pages"])
        index.write_text(json.dumps(manifest))

    def test_cursor_pages_must_agree_on_the_position_of_a_shared_turn(self):
        subprocess.run(["git", "init", "-q", "repo"], cwd=self.root, check=True)
        for left, right, legal in (("AB", "BC", True), ("ABC", "BCD", True),
                                   ("AB", "CD", True), ("AB", "AB", True),
                                   ("AC", "BC", False), ("AB", "BA", False), ("AB", "CA", False)):
            for order in ("asc", "desc"):
                with self.subTest(parts=(left, right), order=order):
                    pages = (left, right) if order == "asc" else (right, left)
                    first, last = (self.index(f"page{i}", ids, order) for i, ids in enumerate(pages))
                    self._merge_pages(first, last)
                    index = json.loads(first.read_text())
                    page = self.root / index["pages"][0]["file"]
                    page.write_text(json.dumps(dict(json.loads(page.read_text()), nextCursor="next")))
                    index["pages"][1]["params"]["cursor"] = "next"
                    first.write_text(json.dumps(index))
                    result = load_histories([first])
                    self.assertCountEqual([t["id"] for t in result["turns"]], set(left + right))
                    self.assertEqual(sum(len(t["locations"]) for t in result["turns"]), len(left + right))
                    path = self.root / f"{order}-{left}-{right}.json"
                    draft = invoke(self.root, "prepare", "draft", "--repo", "repo", "--index", first,
                                   "--all-turns", "--out", path)
                    if legal:
                        self.assertFalse(result["gaps"])
                        self.assertEqual(draft.returncode, 0, draft.stderr)
                        turns = json.loads(path.read_text())["entries"][0]["turns"]
                        self.assertEqual([t["turn"] for t in turns], sorted(set(left + right)))
                    else:
                        self.assertTrue(result["gaps"])
                        self.assertEqual(draft.returncode, 2, draft.stderr)
                        self.assertIn("--turn", draft.stderr)
                        self.assertFalse(path.exists())
