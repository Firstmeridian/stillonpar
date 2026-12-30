"""Synthetic CLI streams exercise evidence collection separately from trial success."""
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from uuid import UUID

from stillonpar.cli import parser, run
from stillonpar.probe import analysis, records
from test_probe_windows import run_record, scored

SESSION = "f18350c4-ee3a-4bea-96b0-a33dad560a04"
OTHER = "deb30618-5d02-47d8-97db-3de260a6477b"
STUB = r'''#!/usr/bin/env python3
import json, sys, time
from pathlib import Path
args = sys.argv[1:]
if args == ["--version"]:
    print("codex-cli 0.172.0-alpha.2")
elif args == ["login", "status"]:
    print("Logged in using ChatGPT")
else:
    assert args[:2] == ["exec", "--json"]
    steps = json.loads(Path(__file__).with_name("steps.json").read_text())
    step = steps[int("resume" in args)]
    receipt = json.load(sys.stdin)["receipt"]
    for event in step["events"]:
        line = event if isinstance(event, str) else json.dumps(event)
        sys.stdout.buffer.write(line.replace("$receipt", receipt).encode("latin1") + b"\n")
    sys.stdout.flush()
    print("PRIVATE_DIAGNOSTIC", step.get("diagnostic", ""), file=sys.stderr)
    if step.get("hang"):
        time.sleep(20)
    sys.exit(step.get("exit", 0))
'''


def stream(session=SESSION, task="P01", index=0, **options):
    answer = run_record(task, "worker", 0)["turns"][index]["answer"]
    text = json.dumps(dict(receipt="$receipt", answer=answer))
    return dict(events=[
        dict(type="thread.started", thread_id=session),
        dict(type="turn.started"),
        dict(type="item.completed", item=dict(type="agent_message", id="i1",
                                              phase="final_answer", text=text)),
        dict(type="turn.completed", usage=dict(input_tokens=15, output_tokens=7)),
    ], **options)


class RunnerEvidence(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.store = self.root / "records"
        (self.root / "python3").symlink_to(sys.executable)
        cli = self.root / "codex"
        cli.write_text(STUB)
        cli.chmod(0o700)
        env = patch.dict(os.environ, clear=True, PATH=str(self.root),
                         CODEX_HOME=str(self.root / "unused"))
        env.start()
        self.addCleanup(env.stop)

    def attempt(self, *steps, task="P01", seconds=10, model="test"):
        (self.root / "steps.json").write_text(json.dumps(steps))
        args = parser().parse_args(["probe", "run", "--store", str(self.store), "--period", "past",
                                    "--task", task, "--model", model, "--environment", "test",
                                    "--seconds", str(seconds)])
        args.confirm = run(args)[0]["id"]
        result = run(args)[0]
        with records.ledger(self.store) as log:
            trial = log.runs[result["trial"]]
        saved = "".join(p.read_text() for p in self.store.iterdir())
        for private in (SESSION, OTHER, "PRIVATE_DIAGNOSTIC", "PRIVATE_EVENT"):
            self.assertNotIn(private, saved)
        return result, trial

    def test_nonzero_exit_retains_verified_delivery_but_cannot_pass_or_resume(self):
        result, trial = self.attempt(stream(task="P02", exit=3), task="P02")
        self.assertEqual(result["outcome"], "process_error")
        self.assertNotIn("turns", result)
        first, = trial["turns"]
        self.assertEqual(first["process_exit"], 3)
        self.assertEqual(first["session"], records.digest(SESSION))
        self.assertTrue(first["delivered"])
        self.assertTrue(first["receipt"].startswith("sha256:"))
        self.assertEqual(first["answer"], run_record("P02", "worker", 0)["turns"][0]["answer"])
        self.assertEqual(result["telemetry"], dict(expected_turns=2, usage_turns=1,
                                                   input_tokens=15, output_tokens=7))

    def test_cache_writes_are_observed_only_when_reported(self):
        step = stream(exit=7, diagnostic="HTTP 429")
        step["events"][-1]["usage"].update(cache_write_input_tokens=3, cached_input_tokens=9,
                                           reasoning_output_tokens=2, note="PRIVATE_EVENT")
        result, trial = self.attempt(step)
        self.assertEqual(result["outcome"], "quota")
        self.assertEqual(result["telemetry"], dict(expected_turns=1, usage_turns=1,
                                                   input_tokens=15, output_tokens=7,
                                                   cached_input_tokens=9, cache_write_input_tokens=3,
                                                   reasoning_output_tokens=2))
        self.assertEqual(result["telemetry"], trial["telemetry"])
        self.assertTrue(trial["turns"][0]["delivered"])

    def test_failed_session_blocks_an_otherwise_valid_recheck(self):
        _, failed = self.attempt(stream(exit=8))
        periods = [f"p{i}" for i in range(16)]
        runs = {p: scored(run_record("P01", "worker", i)) for i, p in enumerate(periods)}
        runs["past"] = failed
        log = SimpleNamespace(frozen=periods[:8], runs=runs)
        for session, status in ((OTHER, "RECHECK_DECLINE"), (SESSION, "INSUFFICIENT")):
            runs["p0"]["turns"][0]["session"] = records.digest(session)
            comparison = analysis.compare(log, periods[:8], periods[8:], None)
            self.assertEqual(comparison["signals"][0]["status"], status)

    def test_mismatched_resume_keeps_both_sessions_and_verified_first_step(self):
        result, trial = self.attempt(stream(task="P02"), stream(OTHER, "P02", 1), task="P02")
        self.assertEqual(result["outcome"], "protocol_error")
        self.assertEqual(result["turns"][0]["status"], "PASS")
        self.assertEqual([t["session"] for t in trial["turns"]],
                         [records.digest(SESSION), records.digest(OTHER)])
        self.assertFalse(trial["turns"][1]["delivered"])

    def test_observed_thread_survives_errors_and_incomplete_output(self):
        for tail, code, status in [
                ([], 0, "protocol_error"),
                (["PRIVATE_EVENT"], 1, "process_error"),
                (["\xff"], 0, "protocol_error"),
                ([dict(type="turn.failed", error=dict(message="PRIVATE_EVENT"))], 0, "turn_error"),
                ([dict(type="error", message="HTTP 429")], 1, "quota")]:
            with self.subTest(status=status, tail=tail):
                step = stream(exit=code)
                step["events"][2:] = tail
                result, trial = self.attempt(step)
                self.assertEqual(result["outcome"], status)
                turn, = trial["turns"]
                self.assertEqual(turn["session"], records.digest(SESSION))
                self.assertEqual(turn["process_exit"], code)
                self.assertFalse(turn["delivered"])
                self.assertIsNone(turn["answer"])

    def test_malformed_stream_does_not_hide_other_observed_threads(self):
        step = stream(SESSION.upper())
        step["events"].extend(["PRIVATE_EVENT", dict(type="thread.started", thread_id=OTHER)])
        result, trial = self.attempt(step)
        self.assertEqual(result["outcome"], "protocol_error")
        turn, = trial["turns"]
        self.assertEqual(turn["session"], records.digest(SESSION))
        self.assertEqual(turn["additional_sessions"], [records.digest(OTHER)])
        self.assertFalse(turn["delivered"])

    def test_invalid_utf8_inside_json_cannot_certify_a_reply(self):
        step = stream()
        step["events"].insert(2, '{"type":"item.completed","item":'
                                 '{"type":"reasoning","text":"\xed\xa0\x80"}}')
        result, trial = self.attempt(step)
        self.assertEqual(result["outcome"], "protocol_error")
        self.assertEqual(trial["turns"][0]["session"], records.digest(SESSION))

    def test_session_overflow_is_explicit_and_closes_the_attempt(self):
        step = stream()
        step["events"].extend(dict(type="thread.started", thread_id=str(UUID(int=i)))
                              for i in range(1, 14000))
        result, trial = self.attempt(step)
        self.assertEqual(result["outcome"], "protocol_error")
        turn, = trial["turns"]
        self.assertEqual(turn["session"], records.digest(SESSION))
        self.assertTrue(turn["sessions_incomplete"])
        self.assertFalse(turn["delivered"])

    def test_timeout_keeps_the_observed_prefix_without_assuming_an_exit(self):
        for complete in (False, True):
            with self.subTest(complete=complete):
                step = stream(task="P02", hang=True)
                if not complete:
                    del step["events"][2:]
                result, trial = self.attempt(step, task="P02", seconds=1)
                self.assertEqual(result["outcome"], "timeout")
                self.assertNotIn("turns", result)
                turn, = trial["turns"]
                self.assertEqual(turn["session"], records.digest(SESSION))
                self.assertIsNone(turn.get("process_exit"))
                self.assertEqual(turn["delivered"], complete)
                self.assertEqual(result["telemetry"]["usage_turns"], int(complete))

    def test_absent_invalid_and_nil_uuid_are_never_receipts(self):
        for value in (None, "missing", str(UUID(int=0)), 12345678901234567890123456789012):
            with self.subTest(value=value):
                result, trial = self.attempt(stream(value))
                self.assertEqual(result["outcome"], "protocol_error")
                turn, = trial["turns"]
                self.assertIsNone(turn["session"])
                self.assertFalse(turn.get("sessions_incomplete"))

    def test_contradictory_completion_cannot_pass(self):
        for where, conflict in [("item", dict(status="failed")), ("item", dict(incomplete=True)),
                                ("event", dict(truncated=True)), ("turn", dict(status="failed")),
                                ("turn", dict(error=dict(message="PRIVATE_EVENT")))]:
            with self.subTest(where=where, conflict=conflict):
                step = stream()
                event = step["events"][2]
                target = {"item": event["item"], "event": event, "turn": step["events"][3]}[where]
                target.update(conflict)
                result, trial = self.attempt(step)
                self.assertEqual(result["outcome"], "protocol_error")
                self.assertFalse(trial["turns"][0]["delivered"])
                self.assertEqual(trial["turns"][0]["session"], records.digest(SESSION))
        valid = stream()
        valid["events"][2]["item"].update(status="completed", incomplete=False)
        valid["events"][3].update(status="completed", error=None)
        self.assertEqual(self.attempt(valid)[0]["outcome"], "PASS")

    def test_missing_model_is_invalid_even_before_confirmation(self):
        for model in ("UnKnOwN", "missing", "unavailable", "null", str(UUID(int=0))):
            with self.subTest(model=model), self.assertRaises(ValueError):
                self.attempt(stream(), model=model)
        self.assertFalse(self.store.exists())
