"""Independent controls for a synthetic, two-turn feasibility study."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "tools/adjudication_trial.py"


class AdjudicationStudy(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.dir = Path(root.name) / "trial"
        self.plan = self.call("prepare")
        self.api = runpy.run_path(str(SCRIPT))

    def call(self, command, *args, answer=None, failure=False):
        process = subprocess.run(
            [sys.executable, "-I", "-B", SCRIPT, command, self.dir, *map(str, args)],
            input=json.dumps(answer), capture_output=True, text=True, timeout=10)
        if failure:
            self.assertNotEqual(process.returncode, 0)
            self.assertNotIn("Traceback", process.stderr)
            return
        self.assertEqual(process.returncode, 0, process.stderr)
        return json.loads(process.stdout)

    def path(self, trial, phase, folder="prompts"):
        return self.dir / folder / f"{trial}-{phase}.json"

    def prompt(self, trial, phase):
        return json.loads(self.path(trial, phase).read_text())

    def submit(self, trial, phase, *args, answer=None, failure=False):
        return self.call("record", trial, phase, "--session", "session-" + trial,
                         "--model", "simulated", "--settings", "control", *args,
                         answer=answer, failure=failure)

    def begin(self, trial="A-G3", *args):
        answer = {"id": self.prompt(trial, 1)["id"], "notes": "L2 gives independent context."}
        self.submit(trial, 1, *args, answer=answer)
        return self.prompt(trial, 2)

    def test_sealed_notes_order_equal_caps_and_no_reference_leak(self):
        self.assertCountEqual(self.plan["order"], ["A-G3", "A-S", "B-G3", "B-S"])
        first = self.prompt("A-G3", 1)
        plain = self.prompt("A-S", 1)
        self.assertNotIn("slate", first)
        self.assertNotIn("observations", first)
        self.assertIn("slate", plain)
        self.assertEqual(first["subject"], plain["subject"])
        self.assertEqual(first["limits"], plain["limits"])
        self.assertFalse(self.path("A-G3", 2).exists())
        self.submit("A-G3", 2, answer={}, failure=True)
        staged = self.begin()
        direct = self.begin("A-S")
        self.assertEqual(staged["slate"], direct["slate"])
        self.assertEqual(staged["slate"], plain["slate"])
        self.assertEqual(staged["observations"], direct["observations"])
        for old in staged["slate"]:
            self.assertNotIn(old["id"], json.dumps(first))
        for packet in (first, plain, staged, direct):
            self.assertNotIn("reference", packet)
            self.assertNotIn("truth", packet)
        self.submit("A-G3", 1, answer={}, failure=True)
        self.call("prepare", failure=True)

    def test_program_rules_do_not_consult_reference_or_reuse_wrong_binding(self):
        subject = self.api["load"]("subjects")["A"]
        observations = self.api["load"]("checks")["A"]
        decide = self.api["program"]
        baseline = decide(subject, observations)
        self.assertEqual(sum(row[0] == "X" for row in baseline.values()), 2)
        self.assertEqual(sum(row[0] == "H" for row in baseline.values()), 1)
        for row in observations:
            row["version"] = "earlier"
        self.assertEqual({r[0] for r in decide(subject, observations).values()}, {"?"})

    def test_all_missing_keeps_denominators_and_cost_unknown(self):
        report = self.call("score")
        d, p, g, s = [report["arms"][arm] for arm in ("D", "P", "G3", "S")]
        self.assertEqual(d["overall"]["raw"], 7)
        self.assertEqual(d["overall"]["queue"], 6)
        self.assertEqual(d["overall"]["unresolved"], 6)
        self.assertEqual(d["overall"]["q"], 0)
        self.assertEqual(p["overall"]["q"], 3 / 5)
        self.assertEqual(p["overall"]["queue"], 7)
        self.assertEqual(p["overall"]["missed_by_initial"], 1)
        self.assertEqual(p["usage"]["calls"], 0)
        for model in (g, s):
            counts = model["overall"]
            self.assertEqual(counts["unresolved"], 6)
            self.assertEqual(counts["unresolved_known"], 5)
            self.assertEqual(counts["q"], 0)
            self.assertIsNone(counts["conditional_error"])
            self.assertIsNone(model["usage"]["charge_usd"])
        self.assertFalse(report["matched_metering"])

    def test_first_pass_needs_a_line_and_retains_failed_attempt(self):
        packet = self.prompt("A-G3", 1)
        self.submit("A-G3", 1, answer=dict(id=packet["id"], notes="ok"))
        self.assertFalse(self.path("A-G3", 2).exists())
        self.submit("B-G3", 1, "--status", "timeout", "--elapsed", 480)
        self.assertFalse(self.path("B-G3", 2).exists())
        result = self.call("score")["arms"]["G3"]
        self.assertEqual(result["deliveries"]["A"]["status"], "invalid_notes")
        self.assertEqual(result["deliveries"]["B"]["status"], "timeout")
        self.assertEqual(result["usage"]["calls"], 2)
        self.assertEqual(result["overall"]["q"], 0)

    def test_inherited_low_severity_is_separate_from_new_harmful_downgrade(self):
        view = self.begin("B-S")
        rows = [[c["id"], "M" if c["clause"] == "R1" else "X", "L2",
                 "The filter drops draft only."] for c in view["slate"]]
        self.submit("B-S", 2, answer=dict(id=view["id"], rows=rows))
        result = self.call("score")["arms"]["S"]["deliveries"]["B"]["metrics"]
        self.assertEqual(result["q"], 1)
        self.assertEqual(result["severity_undercalls"], 1)
        self.assertEqual(result["harmful_downgrades"], 0)
        self.assertEqual(result["serious_initially_at_level"], 0)

    def test_disjoint_sessions_and_known_token_caps(self):
        for trial in ["A-G3", "B-S"]:
            packet = self.prompt(trial, 1)
            self.call("record", trial, 1, "--session", "same",
                      answer=dict(id=packet["id"], notes="L2 selects records"))
        self.begin("A-S", "--output-tokens", 3999)
        self.submit("A-S", 2, "--output-tokens", 2, answer={})
        arms = self.call("score")["arms"]
        self.assertEqual(arms["G3"]["deliveries"]["A"]["status"], "session_reused")
        self.assertEqual(arms["S"]["deliveries"]["B"]["status"], "session_reused")
        self.assertEqual(arms["S"]["deliveries"]["A"]["status"], "over_budget")

    def test_first_errors_undercalls_unknown_and_disagreeing_duplicates(self):
        view = self.begin()
        choices = {"R1": "X", "R2": "M", "R3": "H"}
        rows = [[c["id"], choices[c["clause"]], "L2", "out does not alias units"]
                for c in view["slate"]]
        self.submit("A-G3", 2, answer={"id": view["id"], "rows": rows})
        metrics = self.call("score")["arms"]["G3"]["deliveries"]["A"]["metrics"]
        self.assertEqual(metrics["serious_dismissals"], 1)
        self.assertEqual(metrics["false_confirmations"], 1)
        self.assertEqual(metrics["missed"], 1)
        self.assertEqual(metrics["q_bounds"], [0, 1 / 3])
        self.assertEqual(metrics["false_dismissals"], 1)
        new = self.begin("A-S")
        seen = False
        for row, candidate in zip(rows, new["slate"]):
            if candidate["clause"] == "R2" and not seen:
                row[1] = "X"
                seen = True
            elif candidate["clause"] == "R1":
                row[1] = "L"
        self.submit("A-S", 2, answer={"id": new["id"], "rows": rows})
        counts = self.call("score")["arms"]["S"]["deliveries"]["A"]["metrics"]
        self.assertEqual(counts["duplicate_conflicts"], 1)
        self.assertEqual(counts["unresolved_known"], 1)
        self.assertEqual(counts["severity_undercalls"], 1)
        self.assertEqual(counts["harmful_downgrades"], 1)

    def test_bad_reason_budget_and_partial_answers_do_not_win(self):
        view = self.begin()
        rows = [[c["id"], "X", "bogus", ""] for c in view["slate"][:-1]]
        self.submit("A-G3", 2, answer={"id": view["id"], "rows": rows})
        answers = self.call("score")["arms"]["G3"]["deliveries"]["A"]
        self.assertEqual(answers["metrics"]["unresolved"], 3)
        self.assertEqual(answers["metrics"]["unsupported"], 3)
        late = self.begin("A-S", "--elapsed", "475")
        verdicts = [[c["id"], "X", "L2", "a copy is made"] for c in late["slate"]]
        self.submit("A-S", 2, "--elapsed", "126", answer={"id": late["id"], "rows": verdicts})
        result = self.call("score")["arms"]["S"]["deliveries"]["A"]
        self.assertIn("budget", result["status"])
        self.assertEqual(result["metrics"]["q"], 0)

    def test_wrong_packet_and_tampering(self):
        self.submit("A-G3", 1, answer={"id": "wrong", "notes": "Readable notes"})
        self.assertFalse(self.path("A-G3", 2).exists())
        result = self.call("score")["arms"]["G3"]["deliveries"]["A"]
        self.assertEqual(result["metrics"]["q"], 0)
        self.assertEqual(result["usage"]["calls"], 1)
        saved = self.path("A-G3", 1, "responses")
        saved.write_text(saved.read_text().replace("Readable", "Changed"))
        self.call("score", failure=True)
