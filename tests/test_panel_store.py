"""Real private review ledgers, including read-only copies and competing processes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from stillonpar import panel
from test_command import ROOT, invoke
from test_panel import answer, case


class PanelStore(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = self.root / "round"
        self.ledger = self.store / "ledger.jsonl"
        self.parser = argparse.ArgumentParser()
        panel.register(self.parser.add_subparsers(required=True))
        self.source = self.root / "input.json"
        self.source.write_text(json.dumps(case()))
        self.review("init", "--input", self.source)

    def review(self, command, *args):
        parsed = self.parser.parse_args(["review", command, "--store", str(self.store),
                                        *map(str, args)])
        return parsed.handler(parsed)[0]

    def seal(self):
        self.ledger.chmod(0o400)
        self.store.chmod(0o500)
        self.addCleanup(self.store.chmod, 0o700)

    def snapshot(self):
        return (self.ledger.read_bytes(), self.ledger.stat().st_mode, self.store.stat().st_mode,
                self.ledger.stat().st_mtime_ns, list(self.store.iterdir()))

    def test_installed_report_with_reference_on_read_only_ledger(self):
        linked = ROOT / "acceptance/linked"
        self.ledger.write_bytes((linked / "ledger.jsonl").read_bytes())
        args = ["report", "--store", self.store, "--reference", linked / "reference.json"]
        expected = self.review("report", "--reference", linked / "reference.json")
        self.seal()
        original = self.snapshot()
        for fmt in ("text", "json"):
            with self.subTest(fmt=fmt):
                result = invoke(self.root, "review", *args, "--format", fmt, no_tools=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                if fmt == "json":
                    self.assertEqual(json.loads(result.stdout), expected)
                else:
                    self.assertIn("First adjudication only", result.stdout)
        self.assertEqual(self.snapshot(), original)

    def test_read_only_queries_adapter_and_separate_draft(self):
        preview = self.review("preview", "--role", "G2")
        self.review("export", "--role", "G2", "--out", self.root / "g2",
                    "--confirm", preview["id"])
        reply = answer(preview)
        self.seal()
        original = self.snapshot()
        self.assertEqual(self.review("preview", "--role", "G2"), preview)
        self.assertEqual(panel.group2_preview(self.store), preview)
        panel.screen_group2(self.store, reply)
        self.assertEqual(panel.validate_group2(self.store, reply), reply)
        draft = self.root / "template"
        self.review("draft", "--kind", "reference", "--out", draft)
        report = self.review("report")
        self.assertEqual(json.loads(draft.read_bytes())["material"], report["material"])
        self.assertEqual(report["roles"]["G2"]["status"], "missing")
        if not os.access(self.ledger, os.W_OK):
            with self.assertRaises(PermissionError):
                self.review("revoke")
            with self.assertRaises(PermissionError):
                self.review("export", "--role", "G2", "--out", self.root / "another",
                            "--confirm", preview["id"])
            self.assertFalse((self.root / "another").exists())
        self.assertEqual(self.snapshot(), original)

    def test_readers_share_lock_and_only_writers_can_append(self):
        calls = []
        lock = fcntl.flock

        def observe(fd, operation):
            lock(fd, operation)
            flags = fcntl.fcntl(fd, fcntl.F_GETFL)
            calls.append((operation, flags & os.O_ACCMODE, bool(flags & os.O_APPEND)))

        with patch.object(fcntl, "flock", observe):
            with panel._session(self.store) as (_, stream):
                self.assertFalse(stream.writable())
                with self.ledger.open("rb") as second:
                    lock(second, fcntl.LOCK_SH | fcntl.LOCK_NB)
                    with self.assertRaises(BlockingIOError):
                        lock(second, fcntl.LOCK_EX | fcntl.LOCK_NB)
            view = self.review("preview", "--role", "G2")
            self.review("export", "--role", "G2", "--out", self.root / "issued",
                        "--confirm", view["id"])
            panel.group2_preview(self.store)
            panel.screen_group2(self.store, answer(view))
            panel.validate_group2(self.store, answer(view))
            self.review("report")
            self.review("draft", "--kind", "reference", "--out", self.root / "draft")
            self.review("revoke")
        read = (fcntl.LOCK_SH, os.O_RDONLY, False)
        write = (fcntl.LOCK_EX, os.O_RDWR, True)
        self.assertEqual(calls, [read, read, write, read, read, read, read, read, write])

    def test_read_errors_leave_ledger_intact_and_release_lock(self):
        original = self.ledger.read_bytes()
        for bad in (b"", original[:-1], original.replace(b'"index":0', b'"index":false'),
                    original.replace(b'"index":0', b'"index":0.0'), original + original):
            with self.subTest(size=len(bad)):
                self.ledger.write_bytes(bad)
                with self.assertRaises(ValueError):
                    self.review("report")
                with self.assertRaises(ValueError):
                    self.review("revoke")
                self.assertEqual(self.ledger.read_bytes(), bad)
        self.ledger.write_bytes(original)
        self.review("revoke")
        self.assertFalse(self.review("report")["allow_external"])

    def test_concurrent_readers_and_competing_writers_replay_one_history(self):
        def submit(role):
            args = (["absent", "--role", role, "--status", "declined", "--reason", "offline"]
                    if role else ["report"])
            return invoke(self.root, "review", *args, "--store", self.store,
                          "--format", "json", no_tools=True)

        with ThreadPoolExecutor(max_workers=5) as pool:
            a, r1, b, r2, c = pool.map(submit, ["G2", None, "G2", None, "G1B"])
        self.assertEqual(sorted([a.returncode, b.returncode]), [0, 2])
        self.assertEqual(c.returncode, 0, c.stderr)
        final = self.review("report")
        self.assertEqual(len(final["events"]), 3)
        for role in ("G2", "G1B"):
            self.assertEqual(final["roles"][role]["status"], "declined")
        for reader in (r1, r2):
            self.assertEqual(reader.returncode, 0, reader.stderr)
            events = json.loads(reader.stdout)["events"]
            self.assertEqual(events, final["events"][:len(events)])
