"""Unknown evidence must not establish matching conditions or independence."""
import unittest


class EvidenceLabels(unittest.TestCase):
    def test_observer_markers_are_scoped_to_observation_provenance(self):
        from stillonpar.labels import missing_observer, unreported
        for alias in ("not_run", "未执行", "not tested", "N/A (未运行)", "not_run / not checked",
                      "not run — N/A", "未执行 + 未核验", "not_collected.TBD"):
            self.assertTrue(missing_observer(alias))
            self.assertFalse(unreported(alias))
        for alias in ("not-runner-2", "fixture-1", "none/host-2", "TBD checker v3", "未检查项-5"):
            self.assertFalse(missing_observer(alias))

    def test_mentions_of_omissions_can_describe_real_evidence(self):
        from stillonpar.labels import only_placeholders
        for value in ("Expected N/A (not collected), got 3", "字段应为未知（待定）",
                      "N/A or TBD is invalid", "Test output = null", "none (see check-3)", "not-runner",
                      "N/A + 2", "N/A — 3 returned", "unknown-7", "N.A.1", "Test N/A-TBD"):
            with self.subTest(value=value):
                self.assertFalse(only_placeholders(value))

    def test_missing_and_invisible_values(self):
        from stillonpar.labels import missing_label
        for alias in (None, 3, "", "?", " n/A ", "Ｎ．Ａ．", "None", "null", "UNKNOWN",
                      "  not  known ", "not-available", "not_provided", "N.A.", "缺失", "未知",
                      "TBD", "0" * 40, "sha256:" + "0" * 64,
                      "\ufe0f", " \u0300", "\u200b", "\u3164", "\u2800", "0" * 32,
                      "{00000000-0000-0000-0000-000000000000}",
                      "URN:UUID:00000000-0000-0000-0000-000000000000"):
            with self.subTest(alias=alias):
                self.assertTrue(missing_label(alias))

    def test_non_placeholder_evidence_remains_usable(self):
        from stillonpar.labels import missing_label
        for alias in ("Alice", "  模型一  ", "试用-2", "🦋", "N.A.1", "unknown-7", "0",
                      "sha256:" + "a" * 64, "00000000-0000-0000-0000-000000000001"):
            with self.subTest(alias=alias):
                self.assertFalse(missing_label(alias))
