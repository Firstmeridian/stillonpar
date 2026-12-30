"""Only synthetic repositories. Never run their code or replay transcript commands."""

import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from stillonpar import revisions


class RevisionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.output = self.root / "capture.json"
        self.git("init", "-q", "-b", "sample")
        (self.repo / "src").mkdir()
        self.file = self.repo / "src/tracked"
        self.file.write_bytes(b"initial")
        self.git("add", ".")
        self.git("commit", "-qm", "before")
        self.before = self.git("rev-parse", "HEAD")
        self.file.write_bytes(b"committed")
        self.git("commit", "-qam", "later")
        self.now = self.git("rev-parse", "HEAD")
        self.file.write_bytes(b"staged")
        self.git("add", "src/tracked")
        self.file.write_bytes(b"unstaged")
        self.new = self.repo / "src/new"
        self.new.write_bytes(b"new\x00bytes")
        (self.repo / "src/unselected").write_bytes(b"out of scope")
        self.scope = ["src/tracked", "src/new"]

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Example", "-c", "user.email=local@example.org", *args],
            cwd=self.repo, env={"PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1",
                                "GIT_CONFIG_GLOBAL": os.devnull},
        ).decode().strip()

    def state(self):
        # Includes the index bytes, refs, reflogs, objects and all untracked paths.
        files = {p.relative_to(self.repo): (p.stat().st_mtime_ns, p.read_bytes())
                 for p in self.repo.rglob("*") if p.is_file()}
        return self.git("branch", "--show-current"), self.git("rev-parse", "HEAD"), files

    def test_independent_versions_ranges_and_lost_delivery(self):
        original = self.state()
        exact = {"kind": "commit", "id": self.before}
        self.assertEqual(revisions.resolve(self.repo, exact), exact)
        interval = {"kind": "range", "start": self.before, "end": self.now}
        result = revisions.resolve(self.repo, interval)
        self.assertEqual({k: result[k] for k in interval}, interval)
        self.assertIsNone(result["id"])
        self.assertTrue(result["reason"])
        lost = {"kind": "unknown", "reason": "lost workspace"}
        self.assertEqual(revisions.resolve(self.repo, lost)["reason"], lost["reason"])
        for ref in [None, dict(exact, dirty=True), dict(interval, dirty=True),
                    dict(exact, id="HEAD"), dict(exact, id=self.before[:10]),
                    dict(exact, id=self.git("rev-parse", "HEAD:src/tracked")),
                    dict(exact, id="0" * len(self.now)), dict(interval, end="HEAD")]:
            with self.subTest(ref=ref):
                result = revisions.resolve(self.repo, ref)
                self.assertEqual(result["kind"], "unknown")
                self.assertIsNone(result["id"])
                self.assertTrue(result["reason"])
        current = {"kind": "commit", "id": self.now}
        self.assertEqual(revisions.resolve(self.repo, current), current)
        self.assertEqual(self.state(), original)
        self.assertFalse(self.output.exists())

    def test_private_selected_capture_readonly_and_recoverable(self):
        original = self.state()
        preview = revisions.preview(self.repo, self.scope)
        self.assertEqual(preview["base"], self.now)
        self.assertEqual(preview["scope"], sorted(self.scope))
        self.assertFalse(preview["captured"])
        self.assertFalse(self.output.exists())
        self.assertNotIn("unstaged", json.dumps(preview))
        capture = revisions.capture(self.repo, self.scope, preview["id"], self.output)
        self.assertTrue(capture["captured"])
        self.assertEqual(capture["id"], preview["id"])
        self.assertRegex(capture["id"], "^sha256:[0-9a-f]{64}$")
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o600)
        data = json.loads(self.output.read_text())
        files = {f["path"]: f for f in data["files"]}
        self.assertEqual(set(files), set(self.scope))
        self.assertNotIn("unselected", self.output.read_text())
        self.assertNotIn(str(self.repo), self.output.read_text())
        tracked, new = files["src/tracked"], files["src/new"]
        self.assertEqual(base64.b64decode(tracked["index"]["data"]), b"staged")
        self.assertEqual(base64.b64decode(tracked["working"]["data"]), b"unstaged")
        self.assertIsNone(new["index"])
        self.assertEqual(base64.b64decode(new["working"]["data"]), b"new\x00bytes")
        self.assertEqual(self.state(), original)
        # Later work cannot reconstruct or invalidate the captured workspace.
        self.new.unlink()
        ref = {"kind": "snapshot", "id": capture["id"], "path": self.output}
        resolved = revisions.resolve(self.repo, ref)
        self.assertEqual(resolved["id"], capture["id"])
        self.assertEqual(resolved["kind"], "snapshot")
        self.assertEqual(resolved["scope"], sorted(self.scope))
        self.assertNotIn("path", resolved)
        tracked["index"] = None
        self.output.write_text(json.dumps(data))
        self.assertEqual(revisions.resolve(self.repo, ref)["kind"], "unknown")
        self.output.unlink()
        self.assertEqual(revisions.resolve(self.repo, ref)["kind"], "unknown")

    def test_dirty_layers_change_id_and_invalidate_preview(self):
        first = revisions.preview(self.repo, self.scope)["id"]
        self.git("add", "src/tracked")
        second = revisions.preview(self.repo, self.scope)["id"]
        self.file.write_bytes(b"new work")
        third = revisions.preview(self.repo, self.scope)["id"]
        self.new.write_bytes(b"new untracked")
        last = revisions.preview(self.repo, self.scope)["id"]
        self.assertEqual(len({first, second, third, last}), 4)
        for token in (None, "", first, second, third):
            with self.assertRaises(ValueError):
                revisions.capture(self.repo, self.scope, token, self.output)
        self.assertFalse(self.output.exists())

    def test_inherited_git_paths_and_replacement_objects_do_not_change_evidence(self):
        first = revisions.preview(self.repo, self.scope)
        self.git("replace", self.git("rev-parse", ":src/tracked"),
                 self.git("rev-parse", "HEAD:src/tracked"))
        original = self.state()
        with patch.dict(os.environ, GIT_DIR="other", GIT_INDEX_FILE="empty", GIT_WORK_TREE="."):
            self.assertEqual(revisions.preview(self.repo, self.scope), first)
        self.assertEqual(self.state(), original)

    def test_local_graft_does_not_rewrite_range_ancestry(self):
        unrelated = self.git("commit-tree", "HEAD^{tree}", "-m", "separate root")
        interval = {"kind": "range", "start": self.before, "end": unrelated}
        self.assertEqual(revisions.resolve(self.repo, interval)["kind"], "unknown")
        graft = self.repo / ".git/info/grafts"
        graft.parent.mkdir(exist_ok=True)
        graft.write_text(f"{unrelated} {self.before}\n")
        original = self.state()
        self.assertEqual(revisions.resolve(self.repo, interval)["kind"], "unknown")
        self.assertEqual(self.state(), original)

    def test_intent_to_add_cannot_stand_in_for_a_staged_empty_file(self):
        self.new.write_bytes(b"")
        self.git("add", "src/new")
        self.new.write_bytes(b"unstaged")
        token = revisions.preview(self.repo, ["src/new"])["id"]
        self.git("rm", "-q", "--cached", "-f", "src/new")
        self.git("add", "-N", "src/new")
        original = self.state()
        with self.assertRaisesRegex(ValueError, "intent-to-add"):
            revisions.capture(self.repo, ["src/new"], token, self.output)
        self.assertFalse(self.output.exists())
        self.assertEqual(self.state(), original)

    def test_sparse_omission_is_not_an_unstaged_deletion(self):
        self.file.unlink()
        deletion = revisions.preview(self.repo, self.scope)
        self.assertIsNone(deletion["files"][1]["working"])
        self.git("update-index", "--skip-worktree", "src/tracked")
        original = self.state()
        with self.assertRaisesRegex(ValueError, "skip-worktree"):
            revisions.capture(self.repo, self.scope, deletion["id"], self.output)
        self.assertEqual(self.state(), original)
        self.assertFalse(self.output.exists())
        self.git("update-index", "--no-skip-worktree", "src/tracked")
        self.assertEqual(revisions.preview(self.repo, self.scope), deletion)

    def test_assume_unchanged_is_limited_to_selected_entries(self):
        other = revisions.preview(self.repo, ["src/new"])
        self.git("update-index", "--assume-unchanged", "src/tracked")
        original = self.state()
        self.assertEqual(revisions.preview(self.repo, ["src/new"]), other)
        with self.assertRaisesRegex(ValueError, "assume-unchanged"):
            revisions.preview(self.repo, ["src/tracked"])
        self.assertEqual(self.state(), original)

    def test_gitlink_ancestor_rejected_without_a_nested_git_directory(self):
        self.git("update-index", "--add", "--cacheinfo", f"160000,{self.now},src/mod")
        child = self.repo / "src/mod/dir/file"
        child.parent.mkdir(parents=True)
        child.write_bytes(b"local")
        self.assertEqual(revisions.preview(self.repo, self.scope)["scope"], sorted(self.scope))
        with self.subTest(layer="index"), self.assertRaisesRegex(ValueError, "submodule"):
            revisions.preview(self.repo, ["src/mod/dir/file"])
        self.git("commit", "-qm", "gitlink")
        self.git("update-index", "--force-remove", "src/mod")
        original = self.state()
        with self.subTest(layer="base"), self.assertRaisesRegex(ValueError, "submodule"):
            revisions.preview(self.repo, ["src/mod/dir/file"])
        # Captures produced before the scope check still need validation.
        old = {"format": "stillonpar-snapshot-1", "base": self.git("rev-parse", "HEAD"),
               "files": [{"path": "src/mod/dir/file", "base": None, "index": None,
                          "working": {"mode": "100644", "data": "bG9jYWw="}}]}
        raw = json.dumps(old, sort_keys=True, separators=(",", ":")).encode()
        self.output.write_bytes(raw)
        ref = {"kind": "snapshot", "id": "sha256:" + hashlib.sha256(raw).hexdigest(),
               "path": self.output}
        self.assertEqual(revisions.resolve(self.repo, ref)["kind"], "unknown")
        self.assertEqual(self.state(), original)

    def test_invalid_root_never_falls_back_to_enclosing_repository(self):
        nested = self.repo / "src"
        (nested / ".git").mkdir()
        ref = {"kind": "commit", "id": self.now}
        self.assertEqual(revisions.resolve(nested, ref)["kind"], "unknown")
        with self.assertRaises(ValueError):
            revisions.preview(nested, ["tracked"])

    def test_split_index_preview_cannot_refresh_shared_index_timestamp(self):
        self.git("update-index", "--split-index")
        original = self.state()
        with self.assertRaisesRegex(ValueError, "split index"):
            revisions.preview(self.repo, self.scope)
        self.assertEqual(self.state(), original)

    def test_inconsistent_or_malformed_file_is_not_evidence_even_if_hash_matches(self):
        token = revisions.preview(self.repo, self.scope)["id"]
        revisions.capture(self.repo, self.scope, token, self.output)
        data = json.loads(self.output.read_text())
        for bad in (dict(data, consistent=False), dict(data, files=[]), dict(data, files=[{}])):
            raw = json.dumps(bad, sort_keys=True, separators=(",", ":")).encode()
            self.output.write_bytes(raw)
            ref = {"kind": "snapshot", "id": "sha256:" + hashlib.sha256(raw).hexdigest(),
                   "path": self.output}
            with self.subTest(fields=bad.keys()):
                self.assertEqual(revisions.resolve(self.repo, ref)["kind"], "unknown")

    def test_change_during_capture_is_not_published(self):
        token = revisions.preview(self.repo, self.scope)["id"]
        scan = revisions._scan

        def changing_source(*args):
            snapshot = scan(*args)
            self.new.write_bytes(b"concurrent edit")
            return snapshot

        with patch.object(revisions, "_scan", side_effect=changing_source):
            with self.assertRaisesRegex(ValueError, "changed"):
                revisions.capture(self.repo, self.scope, token, self.output)
        self.assertEqual(list(self.root.iterdir()), [self.repo])

    def test_scope_is_literal_and_deletions_are_explicit(self):
        wildcard = self.repo / "src/*"
        wildcard.write_bytes(b"selected")
        self.file.unlink()
        token = revisions.preview(self.repo, ["src/*", "src/tracked"])["id"]
        revisions.capture(self.repo, ["src/tracked", "src/*"], token, self.output)
        files = json.loads(self.output.read_text())["files"]
        self.assertEqual([f["path"] for f in files], ["src/*", "src/tracked"])
        self.assertIsNone(files[1]["working"])
        self.assertIsNotNone(files[1]["index"])
        self.git("add", "-u")
        changed = revisions.preview(self.repo, ["src/*", "src/tracked"])
        self.assertNotEqual(token, changed["id"])

    def test_unsafe_scope_and_destinations_rejected(self):
        (self.repo / "link").symlink_to(self.new)
        (self.repo / "linked").symlink_to(self.root)
        (self.repo / "subrepo/.git").mkdir(parents=True)
        (self.repo / "subrepo/private").write_text("outside project")
        (self.root / "alias").symlink_to(self.repo)
        for scope in ([], ["."], [""], [".git/config"], ["src"], ["link"],
                      ["../private"], ["linked/repo/src/tracked"], [str(self.new)], ["subrepo/private"],
                      ["missing"], ["src/new", "src/new"]):
            with self.subTest(scope=scope), self.assertRaises(ValueError):
                revisions.preview(self.repo, scope)
        self.output.write_text("do not overwrite")
        token = revisions.preview(self.repo, self.scope)["id"]
        for output in (self.output, self.repo / "new", self.root / "alias/new"):
            with self.assertRaises(ValueError):
                revisions.capture(self.repo, self.scope, token, output)
        self.assertEqual(self.output.read_text(), "do not overwrite")
        self.assertFalse((self.repo / "new").exists())


if __name__ == "__main__":
    unittest.main()
