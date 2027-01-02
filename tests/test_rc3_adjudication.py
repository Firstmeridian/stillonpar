"""Independent arithmetic and contract controls for the RC3 synthetic study."""
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "acceptance" / "rc3-adjudication"
DRIVER = ROOT / "tools" / "rc3_adjudication.py"


def read(name):
    return json.loads((SOURCE / (name + ".json")).read_bytes())


def run(*args, ok=True, raw=""):
    cmd = [sys.executable, "-I", "-B", DRIVER, *args]
    result = subprocess.run(cmd, input=raw, capture_output=True, text=True, timeout=30)
    if result.returncode != (0 if ok else 2):
        raise AssertionError(result.stderr)
    if ok:
        return json.loads(result.stdout)
    if result.stdout:
        raise AssertionError("a rejected trial printed results")
    return result.stderr


class SecondPilot(unittest.TestCase):
    def test_separate_preparation_pins_original_scorer_and_locks_first_reading(self):
        scorer = ROOT / "tools/adjudication_trial.py"
        self.assertEqual(sha256(scorer.read_bytes()).hexdigest(),
                         "d6dc71ae6abe50c3fffaf18edf1f86da27bd3f159696c383f2c19427c74c5eca")
        self.assertEqual(run("plan"), read("plan"))
        self.assertEqual(read("plan")["order"], ["A-G3", "A-S", "B-S", "B-G3"])
        with TemporaryDirectory() as tmp:
            where = Path(tmp) / "trial"
            run("prepare", where)
            for trial in read("plan")["order"]:
                packet = json.loads((where / "prompts" / f"{trial}-1.json").read_bytes())
                self.assertEqual("slate" in packet, trial.endswith("-S"))
                self.assertEqual("observations" in packet, trial.endswith("-S"))
                self.assertNotIn("reference", packet)
                self.assertFalse((where / "prompts" / f"{trial}-2.json").exists())
            run("record", where, "A-G3", "2", "--session", "one", ok=False)
            run("record", where, "A-G3", "1", "--session", "one", raw="misformatted")
            self.assertFalse((where / "prompts/A-G3-2.json").exists())
            run("record", where, "A-G3", "1", "--session", "one", raw="retry", ok=False)
            result = run("score", where)
            self.assertFalse(result["complete"])
            self.assertEqual(result["arms"]["G3"]["deliveries"]["A"]["status"], "invalid_notes")
            self.assertEqual(result["arms"]["S"]["deliveries"]["B"]["status"], "missing")
            program = result["arms"]["P"]["deliveries"]
            for case, item in read("subjects").items():
                for obs in read("checks")[case]:
                    ids = [r["id"] for r in item["slate"] if all(
                        obs[k] == r[k] for k in ("clause", "test", "field"))]
                    self.assertTrue(ids)
                    for ident in ids:
                        verdict = program[case]["rows"][ident]
                        if obs["version"] != item["subject"]["version"]:
                            self.assertEqual(verdict[:2], ["?", None])
                        else:
                            self.assertEqual(verdict[1], obs["id"])
            self.assertEqual(program["A"]["metrics"]["duplicate_conflicts"], 1)

    def test_oracle_was_given_no_candidates_and_maps_each_claim_once(self):
        packet = read("reference-input")
        for case, item in read("subjects").items():
            subject = packet["materials"][case].copy()
            tests = subject.pop("cases")
            self.assertEqual(subject, item["subject"])
            units = read("reference")[case]["units"]
            self.assertCountEqual((row["id"] for row in item["slate"]),
                                  (key for row in units for key in row["ids"]))
            for claim in item["slate"]:
                self.assertIn(claim["test"], tests)
                self.assertNotIn(claim["id"], json.dumps(packet))
                i = tests.index(claim["test"])
                record = read("reference-read")[case][i]
                if claim["field"] == "latency":
                    self.assertEqual(record["terminal_T_seconds"], "unknown")
                    truth = "U"
                elif claim["field"] == "rows":
                    truth = "T" if record["inputs_changed"] else "F"
                else:
                    expected = record["expected"]
                    actual = record["actual"]
                    if case == "A":
                        expected, actual = expected[claim["field"]], actual[claim["field"]]
                    truth = "T" if expected != actual else "F"
                unit, = [u for u in units if claim["id"] in u["ids"]]
                self.assertEqual(unit["truth"], truth)

    def test_fares_reference_against_decimal_and_literal_transcription(self):
        examples = [[(5, 1, False)], [(3, 2, False)], [(3, 1, False)], [(5, 3, True)],
                    [(5, 1, False)], [(9, 1, False), (4, 5, True)]]
        inputs = read("reference-input")["materials"]["A"]["cases"]
        for rows, text, ref in zip(examples, inputs, read("reference-read")["A"], strict=True):
            self.assertTrue(text.replace(" ", "").startswith(f"fares({rows})".replace(" ", "")))
            chargeable = [(Decimal(cents), count) for cents, count, waived in rows if not waived]
            total = sum((c / 2).quantize(Decimal(1), rounding=ROUND_HALF_UP) * n for c, n in chargeable)
            self.assertEqual(ref["expected"], {"due": total, "legs": len(chargeable)})
            actual = sum(round(cents * n / 2) for cents, n, waived in rows if not waived)
            self.assertEqual(ref["actual"], {"due": actual, "legs": len(rows)})
        missing, = read("reference")["A"]["missed"]
        self.assertEqual((missing["clause"], missing["severity"]), ("R2", "M"))

    def test_directory_reference_against_explicit_folds_and_tuple_order(self):
        folds = {"ß": "ss", "É": "é"}
        examples = [([("Straße", "Q")], "STRASSE"), ([("e\u0301", "Q")], "É"),
                    ([("a", "X"), ("A", "x"), ("a", "X")], "a"),
                    ([("n", "Z"), ("a", "A"), ("a", "Z"), ("a", "A")], "A"),
                    ([("a", "X"), ("a", "X")], "a")]

        def fold(text):
            return "".join(folds.get(ch, ch.lower()) for ch in text)

        for (rows, query), text, ref in zip(examples, read("reference-input")["materials"]["B"]["cases"],
                                           read("reference-read")["B"], strict=True):
            self.assertEqual(f"directory({rows}, {query!r})".replace(" ", ""),
                             text.replace("\\u0301", "\u0301").replace(" ", ""))
            expected = []
            for label, code in rows:
                if fold(label) == fold(query) and code not in expected:
                    expected.append(code)
            original = rows.copy()
            codes = [code for label, code in rows if label.casefold() == query.casefold()]
            observed = tuple(dict.fromkeys(codes))
            self.assertEqual(ref, dict(expected=expected, actual=list(observed), inputs_changed=rows != original))
            self.assertEqual(observed, tuple(expected))
        self.assertEqual(read("reference")["B"]["missed"], [])

    def test_replay_has_eight_receipts_and_preserves_transfer_and_metering_gaps(self):
        import importlib.util
        verifier = ROOT / "tools" / "verify_studies.py"
        spec = importlib.util.spec_from_file_location("studies", verifier)
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        result = run("score", SOURCE)
        self.assertTrue(result["complete"])
        cp = subprocess.run([sys.executable, "-I", "-B", verifier, "--check-metering", SOURCE],
                            text=True, capture_output=True, timeout=15)
        self.assertEqual(cp.returncode, 1, cp.stderr)
        self.assertIn("model", json.loads(cp.stdout)["gaps"])
        tool.check_replication(result, read("relay"))
        # Verify structural integrity as well as separate limits on the interpretation.
        from copy import deepcopy
        for field in ("known_deviations", "windows", "receipts"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                tool.check_replication(result, dict(read("relay"), **{field: []}))
        for field in ("false_confirmations", "serious_dismissals", "harmful_downgrades",
                      "missed_by_initial", "unknown", "unresolved", "missing_severity"):
            changed = deepcopy(result)
            changed["arms"]["G3"]["overall"][field] += 1
            with self.subTest(metric=field), self.assertRaises(ValueError):
                tool.check_replication(changed, read("relay"))
