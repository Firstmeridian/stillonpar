"""One issue may be observed at more than one file under the same clause."""
import copy
import unittest

from stillonpar import panel, panel_accuracy
from test_panel import case, finding


class LocationReference(unittest.TestCase):
    def setUp(self):
        config = case()
        config["files"][0]["delivered"] = "def output(): return [1]"
        config["files"].append(dict(name="entry.py", before=None, approved=True,
                                    delivered="from lib.x import output\nprint(output())"))
        self.material = panel.material(config)
        self.findings = {
            "one": dict(finding(), id="one", role="G1B"),
            "two": dict(finding(file="entry.py"), id="two", role="G2")}
        self.reference = panel.reference_template(panel.digest(self.material), self.findings)
        self.locations = [{"file": "lib/x.py", "evidence": "Returns one copy."},
                          {"file": "entry.py", "evidence": "Prints the result unchanged."}]
        self.reference.update(format="review-reference-2", independent=True,
                              source="Synthetic trace", version="oracle-2",
                              issues=[dict(id="count", clause="A", severity="high",
                                           locations=self.locations)])
        for row in self.reference["labels"]:
            row.update(match="count", basis="Same list flows to output.")
        self.replies = {r: dict(status="complete", inspected={}) for r in ("G1A", "G1B", "G2")}
        self.replies["G3-check"] = dict(decisions=[
            dict(id="one", outcome="confirm", severity="high"),
            dict(id="two", outcome="duplicate", severity=None, duplicate_of="one")])

    def score(self):
        return panel_accuracy.assess(self.reference, self.material, self.findings, self.replies)

    def test_an_explicit_cross_file_duplicate_is_one_issue(self):
        before = copy.deepcopy(self.reference)
        result = self.score()
        self.assertEqual(self.reference, before)
        self.assertEqual((result["grader"], result["issues"]), ("panel-accuracy-4", 1))
        self.assertEqual(result["initial"]["G1A"]["misses"], 1)
        for role in ("G1B", "G2"):
            self.assertEqual(result["initial"][role]["hits"], 1)
            self.assertEqual(result["initial"][role]["misses"], 0)
        counts = result["adjudication"]
        self.assertEqual(counts["candidates"], 2)
        for name in ("unresolved", "mistaken_duplicates", "serious_dismissals"):
            self.assertEqual(counts[name], 0)
        self.replies["G3-check"]["decisions"][0]["severity"] = "low"
        self.assertEqual(self.score()["adjudication"]["severity_reductions"], 2)

    def test_no_equivalence_from_a_shared_clause_alone(self):
        for fmt in ("review-reference-1", "review-reference-2"):
            with self.subTest(fmt=fmt):
                self.reference.update(format=fmt, issues=[])
                for label, loc in zip(self.reference["labels"], self.locations, strict=True):
                    ident = "issue-" + label["id"]
                    label["match"] = ident
                    sites = loc if fmt.endswith("-1") else dict(locations=[loc])
                    self.reference["issues"].append(dict(id=ident, clause="A", severity="critical",
                                                         **sites))
                result = self.score()
                self.assertEqual(result["issues"], 2)
                self.assertEqual(result["grader"], "panel-accuracy-3" if fmt.endswith("-1")
                                 else "panel-accuracy-4")
                counts = result["adjudication"]
                self.assertEqual(counts["serious_dismissals"], 1)
                self.assertEqual(counts["mistaken_duplicates"], 1)
                self.reference["labels"][1]["match"] = "unknown"
                self.assertEqual(self.score()["adjudication"]["unresolved"], 1)

    def test_partial_review_needs_all_locations_to_establish_a_miss(self):
        pairs = [dict(clause="A", file=loc["file"]) for loc in self.locations]
        for n in (0, 1, 2):
            self.replies["G1A"] = dict(status="partial", inspected=dict(pairs=pairs[:n]))
            role = self.score()["initial"]["G1A"]
            self.assertEqual((role["misses"], role["not_inspected"]), (1, 0) if n == 2 else (0, 1))
        self.replies["G1B"] = dict(status="partial", inspected={})
        role = self.score()["initial"]["G1B"]
        self.assertEqual((role["hits"], role["not_inspected"]), (1, 0))
        self.reference["labels"][1]["match"] = "unknown"
        role = self.score()["initial"]["G2"]
        self.assertEqual((role["uncertain_issues"], role["misses"]), (1, 0))

    def test_equivalence_requires_distinct_evidenced_locations_within_the_same_clause(self):
        issue = self.reference["issues"][0]
        for sites in ([], self.locations[:1], self.locations * 2,
                      [self.locations[0], {"file": "entry.py", "evidence": ""}],
                      [*self.locations, {"file": "other", "evidence": "Unrelated."}]):
            issue["locations"] = sites
            with self.subTest(sites=sites), self.assertRaises(ValueError):
                self.score()
        issue["locations"] = self.locations
        issue["clause"] = "B"
        with self.assertRaisesRegex(ValueError, "scope"):
            self.score()
        issue["clause"] = "A"
        self.reference["clean"] = [dict(clause="A", **self.locations[-1])]
        with self.assertRaisesRegex(ValueError, "clean"):
            self.score()
        self.reference["clean"][0]["clause"] = "B"
        self.assertEqual(self.score()["clean"], 1)
