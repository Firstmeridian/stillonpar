"""Bounded subprocess handoff with a local, offline reader."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from stillonpar import integrations, process
from test_command import ROOT, invoke


class ProcessInput(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))

    def execute(self, code, data):
        command = [sys.executable, "-IB", "-c", code]
        return process._execute(command, self.root, {"PATH": ""}, data, time.monotonic() + 10)

    def short_pipe(self):
        """A known 4 KiB write followed by early close, independent of pipe capacity."""
        write = os.write
        def once(fd, data):
            if once.sent:
                raise BrokenPipeError
            once.sent = True
            return write(fd, data[:4096])
        once.sent = False
        return patch.object(process.os, "write", side_effect=once)

    def test_full_transfer_and_failed_process_are_distinct(self):
        data = b"A" * 400000
        reader = "import sys; print(len(sys.stdin.buffer.read()))"
        self.assertEqual(self.execute(reader, data), (0, "400000\n", ""))
        with self.short_pipe():
            rc, out, _ = self.execute(reader + "; sys.exit(3)", data)
        self.assertEqual((rc, out), (3, "4096\n"))
        with self.short_pipe(), self.assertRaises(process.Stopped) as stop:
            self.execute(reader, data)
        self.assertEqual(stop.exception.status, "protocol_error")

    def test_partial_input_cannot_certify_even_a_correctly_bound_group2_response(self):
        store = self.root / "round"
        case = json.loads((ROOT / "acceptance/panel_case.json").read_text())
        case["limitations"] = ["Public synthetic limitation. " * 10000]
        source = self.root / "case.json"
        source.write_text(json.dumps(case))

        def review(step, *args):
            result = invoke(self.root, "review", step, "--store", store, "--format", "json", *args)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

        review("init", "--input", source)
        packet = review("preview", "--role", "G2")
        review("export", "--role", "G2", "--confirm", packet["id"], "--out", self.root / "packet")
        response = packet["response"]
        response["reviewer"].update(session="local-proxy", provider="synthetic",
                                    model="unknown", tools="none")
        response["summary"] = "Synthetic response to a fixed packet."
        reader = "import sys; sys.stdin.buffer.read(); print(" + repr(json.dumps(response)) + ")"

        def adapter(data):
            rc, output, _ = self.execute(reader, data)
            self.assertEqual(rc, 0)
            return json.loads(output)

        result = integrations.exchange(store, packet["id"], adapter)
        self.assertEqual(result["status"], "complete")
        with self.short_pipe(), self.assertRaises(process.Stopped) as stop:
            integrations.exchange(store, packet["id"], adapter)
        self.assertEqual(stop.exception.status, "protocol_error")
        self.assertEqual(review("report")["roles"]["G2"]["status"], "missing")
