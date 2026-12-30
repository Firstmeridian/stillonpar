"""Read only the named historical version in a disposable Git repository."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from stillonpar import revisions
from stillonpar.mappings import snapshot_paths


class SelectedTextTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name) / "example"
        self.repo.mkdir()
        self.snapshot = self.repo.parent / "selected.json"
        self.git("init", "-q", "-b", "sample")
        (self.repo / "src").mkdir()
        self.file = self.repo / "src/tracked"
        self.file.write_bytes("before\t別\r\n".encode())
        self.file.chmod(0o755)
        (self.repo / "empty").touch()
        (self.repo / "src/*").write_bytes(b"literal")
        self.base = self.commit()

    def git(self, *args, data=None):
        return subprocess.check_output(
            ["git", "-c", "user.name=Example", "-c", "user.email=local@example.org", *args],
            cwd=self.repo, input=data, env={"PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1",
                                           "GIT_CONFIG_GLOBAL": os.devnull},
        ).decode().strip()

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "synthetic")
        return self.git("rev-parse", "HEAD")

    def capture(self, paths):
        ident = revisions.preview(self.repo, paths)["id"]
        revisions.capture(self.repo, paths, ident, self.snapshot)
        return ident, snapshot_paths([self.snapshot])

    def state(self):
        return {p.relative_to(self.repo): (p.stat().st_mtime_ns, p.read_bytes())
                for p in self.repo.rglob("*") if p.is_file()}

    def read(self, paths, version=None, snapshots=None):
        return revisions.selected_text(self.repo, self.base if version is None else version,
                                       paths, {} if snapshots is None else snapshots)

    def test_commit_distinguishes_missing_and_empty_without_working_tree_or_index(self):
        self.file.write_bytes(b"new commit")
        (self.repo / "new").write_bytes(b"added")
        now = self.commit()
        self.file.write_bytes(b"index")
        self.git("add", ".")
        self.file.write_bytes(b"working")
        state = self.state()
        with patch.object(revisions, "_working", side_effect=AssertionError):
            self.assertEqual(self.read(["new", "src/*", "src/tracked", "empty"]),
                             {"new": None, "src/*": "literal", "src/tracked": "before\t別\r\n",
                              "empty": ""})
            self.assertEqual(self.read(["new", "src/tracked"], now),
                             {"new": "added", "src/tracked": "new commit"})
        self.assertEqual(self.state(), state)

    def test_unavailable_blob_is_not_a_deletion(self):
        missing = "f" * len(self.base)
        tree = self.git("mktree", "--missing", data=f"100644 blob {missing}\tfile\n".encode())
        commit = self.git("commit-tree", tree, "-m", "incomplete local objects")
        with self.assertRaises(ValueError):
            self.read(["file"], commit)

    def test_exact_versions_and_literal_selection_required(self):
        for version in ("HEAD", self.base[:8], "0" * len(self.base), self.base + "..HEAD",
                        self.git("rev-parse", "HEAD:src/tracked"), "sha256:" + "a" * 64):
            with self.subTest(version=version), self.assertRaises(ValueError):
                self.read(["src/tracked"], version)
        for paths in ([], ["src/tracked", "src/tracked"], ["."], ["../other"], [".git/HEAD"],
                      ["/outside"], ["src//tracked"], ["bad\x00name"], ["bad\nname"]):
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                self.read(paths)

    def test_directories_links_and_gitlink_descendants_are_not_missing_files(self):
        (self.repo / "src/link").symlink_to("tracked")
        self.git("add", "src/link")
        self.git("update-index", "--add", "--cacheinfo", f"160000,{self.base},src/module")
        self.git("commit", "-qm", "non-regular entries")
        version = self.git("rev-parse", "HEAD")
        for name in ("src", "src/link", "src/link/sub", "src/module", "src/module/sub/file"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.read([name], version)

    def test_snapshot_uses_only_captured_working_layer_or_explicit_deletion(self):
        self.file.write_bytes(b"index")
        self.git("add", ".")
        self.file.write_bytes(b"captured")
        (self.repo / "empty").unlink()
        (self.repo / "new").write_bytes(b"")
        (self.repo / "other").write_bytes(b"\x00")
        version, selected = self.capture(["src/tracked", "empty", "new", "other"])
        self.file.write_bytes(b"much later")
        (self.repo / "empty").write_bytes(b"back again")
        self.commit()
        state = self.state()
        with patch.object(revisions, "_working", side_effect=AssertionError):
            self.assertEqual(self.read(["empty", "new", "src/tracked"], version, selected),
                             {"empty": None, "new": "", "src/tracked": "captured"})
            for path in ("src/*", "never-captured"):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    self.read([path], version, selected)
        self.assertEqual(self.state(), state)

    def test_absent_changed_or_unverified_snapshot_never_falls_back(self):
        version, selected = self.capture(["src/tracked"])
        with self.assertRaises(ValueError):
            self.read(["src/tracked"], version)
        original = self.snapshot.read_bytes()
        self.snapshot.write_bytes(original + b"\n")
        with self.assertRaises(ValueError):
            self.read(["src/tracked"], version, selected)
        for field in ("base", "working"):
            data = json.loads(original)
            if field == "base":
                data["files"][0]["base"]["id"] = "f" * len(self.base)
            else:
                data["files"][0]["working"]["mode"] = "120000"
            self.snapshot.write_text(json.dumps(data, sort_keys=True, separators=(",", ":")))
            invalid = snapshot_paths([self.snapshot])
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.read(["src/tracked"], next(iter(invalid)), invalid)
        self.snapshot.unlink()
        with self.assertRaises(ValueError):
            self.read(["src/tracked"], version, selected)

    def test_binary_invalid_utf8_and_nonprintable_text_are_refused(self):
        for name, content in (("binary", b"a\0b"), ("bytes", b"\xff"), ("escape", b"\x1b"),
                              ("format", "\u202e".encode())):
            (self.repo / name).write_bytes(content)
        paths = ["binary", "bytes", "escape", "format"]
        versions = ((self.commit(), {}), self.capture(paths))
        for version, selected in versions:
            for name in paths:
                with self.subTest(version=version, name=name), self.assertRaises(ValueError):
                    self.read([name], version, selected)

    def test_count_and_per_side_byte_limits_include_the_boundary(self):
        names = [f"file-{n}" for n in range(33)]
        block = "é" * (128 * 1024)
        for name in names[:4]:
            (self.repo / name).write_bytes(block.encode())
        (self.repo / names[4]).write_bytes(b"x")
        (self.repo / "large").write_bytes(block.encode() + b"x")
        version = self.commit()
        self.assertEqual(len(self.read(names[1:33], version)), 32)
        with self.assertRaises(ValueError):
            self.read(names, version)
        for version, selected in ((version, {}), self.capture(names[:5] + ["large"])):
            with self.subTest(version=version):
                self.assertEqual(self.read(names[:4], version, selected),
                                 dict.fromkeys(names[:4], block))
                for paths in (names[:5], ["large"]):
                    with self.assertRaises(ValueError):
                        self.read(paths, version, selected)


if __name__ == "__main__":
    unittest.main()
