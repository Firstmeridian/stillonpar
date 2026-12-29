import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_command import invoke


class MappingsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()

        def git(*args):
            return subprocess.check_output(["git", "-c", "user.name=Demo", "-c", "core.hooksPath=/dev/null",
                                            "-c", "user.email=test@example.invalid", *args],
                                           cwd=self.repo, text=True).strip()

        git("init", "-q", "-b", "main", "--template=")
        for version in ("a", "b"):
            (self.repo / "payload").write_text(version)
            git("add", "payload")
            git("commit", "-qm", "snapshot")
        self.a, self.b = git("rev-parse", "HEAD~1"), git("rev-parse", "HEAD")
        self.entry = dict(id="demo", versions={
            "D": {"kind": "commit", "id": self.a},
            "T": {"kind": "range", "start": self.a, "end": self.b},
            "N": {"kind": "commit", "id": self.b},
        })

    def mappings(self, *args):
        (self.root / "data").write_text(json.dumps({"format": "review-1", "entries": [self.entry]}))
        return invoke(self.root, "versions", "--repo", "repo", "--input", "data",
                      "--format", "json", *args)

    def test_corrections_are_additive(self):
        self.entry["corrections"] = [
            dict(stage="D", ref={"kind": "commit", "id": self.b},
                 at="2026-12-29T00:00:00Z", reason="confirmed by handoff")]
        p = self.mappings()
        self.assertEqual(p.returncode, 0, p.stderr)
        result = json.loads(p.stdout)["entries"][0]
        self.assertEqual(result["versions"]["D"], self.b)
        self.assertEqual(result["corrections"][0]["before"]["id"], self.a)
        self.assertEqual(result["corrections"][0]["after"]["id"], self.b)
        self.assertEqual(result["references"]["T"]["kind"], "range")
        self.assertIsNone(result["versions"]["T"])
        self.assertIsNone(result["versions"]["B"])
        self.entry["corrections"][0].pop("reason")
        self.assertEqual(self.mappings().returncode, 2)

    def test_snapshot_explicit_preview_and_selection(self):
        args = ["snapshot", "--repo", "repo", "--file", "payload", "--format", "json"]
        p = invoke(self.root, *args)
        self.assertEqual(p.returncode, 0, p.stderr)
        preview = json.loads(p.stdout)
        self.assertFalse(preview["captured"])
        self.assertEqual(invoke(self.root, *args, "--out", "box").returncode, 2)
        self.assertFalse((self.root / "box").exists())
        p = invoke(self.root, *args, "--out", "box", "--confirm", preview["id"])
        self.assertTrue(json.loads(p.stdout)["captured"])
        self.entry["versions"]["D"] = {"kind": "snapshot", "id": preview["id"], "path": "box"}
        self.assertIsNone(json.loads(self.mappings().stdout)["entries"][0]["versions"]["D"])
        result = self.mappings("--snapshot", "box")
        self.assertEqual(json.loads(result.stdout)["entries"][0]["versions"]["D"], preview["id"])
        self.assertNotIn(str(self.root), result.stdout)
        (self.root / "box").write_bytes(b"damaged")
        self.assertIsNone(json.loads(self.mappings("--snapshot", "box").stdout)["entries"][0]["versions"]["D"])
