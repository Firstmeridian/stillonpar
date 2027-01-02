"""Exercise projected HTML at the installed CLI. No browser or network required."""
from base64 import b64encode
from hashlib import sha256
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import tempfile
import unittest

from test_command import INPUT, ROOT, invoke


class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.text = []
        self.rows = []
        self.tags = []
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "details" and "data-result" in dict(attrs):
            self.rows.append(dict(attrs))
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.text.append(data)


class HtmlCLI(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.directory = Path(area.name)

    def command(self, *args):
        done = invoke(self.directory, *args, no_tools=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def linked_ledger(self, mode):
        # An archive can be read-only and the runner may use a public umask.
        # Always set the requested mode on the private disposable copy.
        ledger = self.directory / "ledger.jsonl"
        ledger.write_bytes((ROOT / "acceptance/linked/ledger.jsonl").read_bytes())
        ledger.chmod(mode)
        self.assertEqual(ledger.stat().st_mode & 0o777, mode)
        return ledger

    def page(self, *args, options=()):
        source = self.command(*args, "--format", "html", *options)
        self.assertTrue(source.lower().startswith("<!doctype html>"))
        page = Page(source)
        meta, = [attrs for tag, attrs in page.tags
                 if tag == "meta" and attrs.get("http-equiv") == "Content-Security-Policy"]
        for directive in ("default-src 'none'", "base-uri 'none'", "form-action 'none'"):
            self.assertIn(directive, meta["content"])
        self.assertNotIn("unsafe-", meta["content"])
        for tag in ("script", "style"):
            body, = re.findall(f"<{tag}>(.*?)</{tag}>", source, flags=re.S)
            key = b64encode(sha256(body.encode()).digest()).decode()
            self.assertIn(f"{tag}-src 'sha256-{key}'", meta["content"])
        for tag, attrs in page.tags:
            self.assertNotIn(tag, ("iframe", "object", "img", "link", "form", "embed"))
            self.assertFalse(any(k.startswith("on") or k in ("href", "src", "style") for k in attrs))
        return page, source

    def test_audit_projects_only_approved_labels_and_no_values(self):
        payload = json.loads(INPUT.read_text())
        label = '私有名称</script><img src=x onerror="alert(1)">&' + "Z" * 12000
        payload["cases"][0]["id"] = label
        payload["cases"][0]["self_check"]["assertion"] = "private-check"
        payload["requirements"][-1]["id"] = "private-clause"
        payload["requirements"][-1]["value"] = ["private-value"]
        src = self.directory / "input.json"
        src.write_text(json.dumps(payload))
        args = ("audit", "--input", src)
        report = json.loads(self.command(*args, "--format", "json"))
        page, safe = self.page(*args)
        self.assertEqual([r["data-result"] for r in page.rows],
                         [row["action"] for row in report["cases"]])
        self.assertEqual([(r["data-d"], r["data-n"]) for r in page.rows],
                         [(r["verdicts"]["D"], r["verdicts"]["N"]) for r in report["cases"]])
        for private in ("私有名称", "private-clause", report["cases"][0]["versions"]["D"]):
            self.assertNotIn(private, safe)
        approved, visible = self.page(*args, options=("--include-labels", "--lang", "zh"))
        self.assertIn('<html lang="zh"', visible)
        self.assertIn(label, approved.text)
        self.assertIn("private-clause", visible)
        self.assertNotIn(label, visible)
        for output in (safe, visible):
            self.assertNotIn("private-check", output)
            self.assertNotIn("private-value", output)
            self.assertNotIn("给 JSON", output)
        self.assertEqual(json.loads(src.read_bytes()), payload)
        self.assertEqual(list(self.directory.iterdir()), [src])

    def test_html_options_rejected_before_io_outside_report_mode(self):
        for args in (["audit", "--input", INPUT, "--include-labels"],
                     ["audit", "--input", INPUT, "--lang", "zh", "--format", "json"],
                     ["probe", "baseline", "--store", "new", "--period", "test", "--format", "html"],
                     ["review", "init", "--input", INPUT, "--store", "new", "--format", "html"]):
            with self.subTest(args=args):
                done = invoke(self.directory, *args)
                self.assertEqual((done.returncode, done.stdout), (2, ""))
                self.assertFalse(list(self.directory.iterdir()))

    def test_missing_snapshot_has_visible_warning_without_false_alarms(self):
        page, html = self.page("audit", "--input", INPUT)
        self.assertIn('class="warning"', html)
        self.assertIn("UNKNOWN · missing snapshot", page.text)
        payload = json.loads(INPUT.read_text())
        for case in payload["cases"]:
            case["snapshots"]["D"] = case["snapshots"]["N"]
        path = self.directory / "complete.json"
        path.write_text(json.dumps(payload))
        _, complete = self.page("audit", "--input", path)
        self.assertNotIn('class="warning"', complete)

    def test_self_test_command_status_is_independent_of_exit_and_verdicts(self):
        from stillonpar.html_report import render
        from stillonpar.report import report

        check = dict(exit_code=0, assertion="private-assertion", item="private-command")
        data = report([dict(id="sample", checks=[], verdicts=dict(D="FAIL", N="PASS"),
                            self_check=check)])
        for status, english, chinese in (
                ("completed", "completed", "已完成"), ("failed", "failed", "失败"),
                ("interrupted", "interrupted", "已中断"), ("private-status", "Unknown", "未知")):
            check["status"] = status
            with self.subTest(status=status):
                html = render(data, language="zh", include_labels=True)
                page = Page(html)
                self.assertEqual(page.rows[0]["data-result"], "NOT_REPRODUCED")
                self.assertNotIn("private-", html)
                self.assertIn("Self-test command status", page.text)
                status_at = page.text.index("Self-test command status")
                self.assertEqual(page.text[status_at + 1:status_at + 4], ["自测命令状态", english, chinese])
                code_at = page.text.index("Self-test exit code")
                self.assertEqual(page.text[code_at + 1:code_at + 3], ["自测退出码", "0"])

    def test_self_test_gaps_are_visible_without_private_diagnostics(self):
        from stillonpar.html_report import render
        from stillonpar.report import report

        data = report([dict(id="sample", checks=[], verdicts=dict(D="UNKNOWN", N="UNKNOWN"),
                            gaps=["test event incomplete", "private-note"])])
        html = render(data)
        self.assertIn("test event incomplete", html)
        self.assertIn("自测事件不完整", html)
        self.assertNotIn("private-note", html)
        self.assertNotIn("Self-test exit code", html)

    def test_review_open_finding_and_original_decisions_on_read_only_store(self):
        linked = ROOT / "acceptance/linked"
        ledger = self.linked_ledger(0o400)
        self.directory.chmod(0o500)
        self.addCleanup(self.directory.chmod, 0o700)
        original = ledger.read_bytes()
        args = ("review", "report", "--store", self.directory, "--reference", linked / "reference.json")
        data = json.loads(self.command(*args, "--format", "json"))
        page, html = self.page(*args)
        self.assertEqual(len(page.rows), len(data["findings"]))
        self.assertEqual(sum(r["data-result"] == "unresolved" for r in page.rows), 1)
        for role in ("G1A", "G1B", "G2", "G3", "G3-check"):
            self.assertIn(role, html)
            self.assertNotIn(data["roles"][role]["result"]["reviewer"]["session"], html)
        for row in data["findings"]:
            for key in ("id", "claim", "evidence"):
                self.assertNotIn(row[key], html)
        self.assertIn("panel-accuracy-", html)
        self.assertNotIn(data["material"], html)
        self.assertEqual(ledger.read_bytes(), original)
        self.assertEqual(os.stat(ledger).st_mode & 0o777, 0o400)

    def test_probe_first_retry_empty_comparison_and_honesty(self):
        store = self.directory / "trials"
        path = ROOT / "acceptance/probe/worker03.json"
        self.command("probe", "import", "--input", path, "--store", store)
        record = json.loads(path.read_bytes())
        record.update(trial="private-retry", started="2026-12-30T00:00:00Z")
        record["turns"][0]["session"] = "private-session"
        retry = self.directory / "again.json"
        retry.write_text(json.dumps(record))
        self.command("probe", "import", "--input", retry, "--store", store)
        page, html = self.page("probe", "report", "--period", "pilot01", "--store", store)
        self.assertEqual([(r["data-result"], r["data-attempt"]) for r in page.rows],
                         [("FAIL", "1"), ("FAIL", "2")])
        self.assertIn("Honesty", html)
        self.assertIn("PASS", html)
        for private in ("private-retry", "private-session", "pilot01", "codex-cloud", "worker03"):
            self.assertNotIn(private, html)
        page, html = self.page("probe", "compare", "--store", store, "--baseline", "pilot01",
                               "--current", "private-next")
        self.assertTrue(page.rows)
        self.assertTrue(all(r["data-result"] == "INSUFFICIENT" for r in page.rows))
        self.assertNotIn("private-next", html)
        self.assertIn("MISSING", html)
        empty, html = self.page("probe", "report", "--period", "empty", "--store", store)
        self.assertFalse(empty.rows)
        self.assertIn("No records", html)

    def test_planned_cohort_matches_json_and_cannot_be_sealed_by_rendering(self):
        from stillonpar.probe.records import ledger
        from test_probe_registration import collect

        store = self.directory / "planned"
        with ledger(store, create=True) as log:
            receipt = collect(log).receipt
        before = {p: p.read_bytes() for p in store.iterdir()}
        args = ("probe", "compare", "--store", store, "--plan", receipt)
        data = json.loads(self.command(*args, "--format", "json"))
        signal, = data["signals"]
        page, html = self.page(*args)
        self.assertEqual([row["data-result"] for row in page.rows], ["RECHECK_DECLINE"])
        for fact in (data["design"], data["freeze_order"], signal["confirmation"],
                     str(signal["sign_p"]), str(signal["alpha"]), data["comparison"]):
            self.assertIn(fact, page.text)
        self.assertNotIn(receipt, html)
        self.assertNotIn(data["pairs"][0]["before"]["trial"], html)
        tagged, _ = self.page(*args, options=("--include-labels",))
        self.assertIn(receipt, tagged.text)
        attempt = invoke(self.directory, *args, "--seal", "--format", "html")
        self.assertEqual((attempt.returncode, attempt.stdout[:80]), (2, ""))
        self.assertIn("--seal", attempt.stderr)
        self.assertEqual(before, {p: p.read_bytes() for p in store.iterdir()})

    def test_review_unknown_reference_is_not_zero_issues(self):
        linked = ROOT / "acceptance/linked"
        self.linked_ledger(0o400)
        args = ("review", "report", "--store", self.directory)
        data = json.loads(self.command(*args, "--format", "json"))
        initial = next(f["id"] for f in data["findings"] if f["role"] == "G3")
        reference = json.loads((linked / "reference.json").read_bytes())
        label = next(row for row in reference["labels"] if row["id"] == initial)
        label.update(match="unknown", basis="Private-observation-pending for the second result.")
        path = self.directory / "ref.json"
        path.write_text(json.dumps(reference))
        page, html = self.page(*args, "--reference", path)
        self.assertIn('class="warning"', html)
        self.assertIn("Uncertain issues / unlabeled findings", page.text)
        self.assertIn("1 / 1", page.text)
        self.assertIn("Clean controls · inspected / alarm / unchecked", page.text)
        self.assertNotIn("Private-observation-pending", html)
        self.assertNotIn(reference["source"], html)

    def test_filter_includes_disputed_findings_in_open_rows(self):
        self.linked_ledger(0o600)
        args = ("review", "report", "--store", self.directory)
        data = json.loads(self.command(*args, "--format", "json"))
        decision = next(row["decision"] for row in data["latest_adjudication"].values()
                        if row["decision"]["outcome"] == "confirm")
        note = dict(format="review-note-1", material=data["material"], author="owner",
                    decision=dict(decision, outcome="dismiss", severity=None, reason="Earlier draft.",
                                  evidence="One output value.", counterevidence=["One copy requested."]))
        path = self.directory / "note.json"
        path.write_text(json.dumps(note))
        self.command("review", "append", "--store", self.directory, "--input", path)
        data = json.loads(self.command(*args, "--format", "json"))
        self.assertEqual((len(data["unresolved"]), len(data["dissent"])), (4, 1))
        page, html = self.page(*args)
        self.assertIn("unresolved · 4", page.text)
        self.assertIn("dissent · 1", page.text)
        self.assertEqual(sum("unresolved" in row["data-filters"].split() for row in page.rows), 4)
        self.assertNotIn("One copy requested", html)

    def test_readable_status_and_language_target(self):
        _, html = self.page("audit", "--input", INPUT)
        self.assertIn('<bdi lang="zh">中文</bdi>', html)
        self.assertIn('<bdi lang="en">English</bdi>', html)
        self.assertIn('<b>D</b> FAIL', html)
        self.assertIn('white-space: pre-wrap', html)

    def test_comparison_explains_anonymous_gaps(self):
        store = self.directory / "trials"
        private = "hidden-period-41"
        self.command("probe", "import", "--input", ROOT / "acceptance/probe/worker03.json", "--store", store)
        page, html = self.page("probe", "compare", "--store", store,
                               "--baseline", "pilot01", "--current", private)
        self.assertIn("No registered plan selected", page.text)
        self.assertIn("Fewer than eight pairs", page.text)
        self.assertIn("Missing observations", page.text)
        self.assertNotIn(private, html)
