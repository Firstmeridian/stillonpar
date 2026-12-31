"""Pair counts describe observations. Inference needs one comparable window."""
import unittest

from test_probe_validity import window


class ComparisonConditions(unittest.TestCase):
    def assert_descriptive(self, result, matched, changes):
        for signal in result["signals"]:
            self.assertEqual(signal["changes"], changes)
            self.assertEqual((signal["matched"], signal["excluded"]), (matched, 8 - matched))
            self.assertEqual(signal["status"], "INSUFFICIENT")
            self.assertIsNone(signal["sign_p"])
            self.assertIs(signal.get("eligible"), False)

    def test_floating_engine_is_not_a_client_version_even_for_saved_grades(self):
        for engine in ("latest", "HEAD", "LaTeSt"):
            with self.subTest(engine=engine):
                result = window(lambda run, i: run.update(engine=engine), grader="checks-8")
                self.assert_descriptive(result, 0, {"INCOMPARABLE": 8})
                for pair in result["pairs"]:
                    self.assertEqual(pair["differences"], ["engine"])
                    self.assertEqual(pair["before"]["outcome"], "PASS")
                    self.assertEqual(pair["after"]["outcome"], "FAIL")

    def test_a_mismatch_excludes_the_same_pair_on_either_side(self):
        for index in (2, 10):
            with self.subTest(index=index):
                def edit(run, i):
                    if i == index:
                        run["environment"] = "other"

                result = window(edit, "P02")
                self.assertEqual(result["pairs"][2]["differences"], ["environment"])
                self.assert_descriptive(result, 7, {"INCOMPARABLE": 1, "PASS_TO_FAIL": 7})

    def test_different_matched_conditions_retain_counts_without_a_pooled_test(self):
        def edit(run, i):
            if i in (2, 10):
                run["engine"] = "client-2"

        result = window(edit, "P02")
        self.assertTrue(all(p["change"] == "PASS_TO_FAIL" for p in result["pairs"]))
        self.assertIn("mixes conditions", str(result["gaps"]))
        self.assert_descriptive(result, 8, {"PASS_TO_FAIL": 8})

    def test_one_known_client_preserves_eligibility_for_both_outcomes(self):
        result = window(lambda run, i: run.update(engine="client-2"), "P02")
        self.assertEqual(result["comparison"], "matched-9")
        self.assertEqual({s["dimension"] for s in result["signals"]}, {"change", "initial_request"})
        for signal in result["signals"]:
            self.assertIs(signal["eligible"], True)
            self.assertEqual(signal["status"], "RECHECK_DECLINE")
            self.assertEqual(signal["sign_p"], 2 / 256)
