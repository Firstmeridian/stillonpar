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
