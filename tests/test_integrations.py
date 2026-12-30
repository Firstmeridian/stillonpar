"""Exercise installed skill contents and restricted G2 handoff."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_command import invoke, ROOT


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def cli(self, *args, ok=True):
        result = invoke(self.root, *args, "--format", "json")
        self.assertEqual(result.returncode, 0 if ok else 2, result.stderr)
        if ok:
            return json.loads(result.stdout)
        self.assertFalse(result.stdout)
        return result.stderr

    def test_skill_installation_requires_preview_and_preserves_edits(self):
        target = self.root / ".agents/skills"
        cmd = ("skill", "install", "--root", target)
        plan = self.cli(*cmd)
        expected = {name: (ROOT / "src/stillonpar/skill" / name).read_bytes()
                    for name in ("SKILL.md", "SKILL_ZH.md")}
        self.assertEqual({name: text.encode() for name, text in plan["files"].items()}, expected)
        self.assertFalse(target.exists())
        self.cli(*cmd, "--confirm", "wrong", ok=False)
        approved = (*cmd, "--confirm", plan["id"])
        self.assertEqual(self.cli(*approved)["status"], "installed")
        self.assertEqual(self.cli(*approved)["status"], "unchanged")
        skill = target / "stillonpar/SKILL.md"
        self.assertEqual({p.name: p.read_bytes() for p in skill.parent.iterdir()}, expected)
        self.assertTrue(skill.read_text().startswith("---\nname: stillonpar\n"))
        self.assertIn("stillonpar probe", skill.read_text())
        self.assertIn("stillonpar audit", skill.read_text())
        self.assertTrue((skill.parent / "SKILL_ZH.md").is_file())
        skill.write_text("PRIVATE")
        self.cli(*approved, ok=False)
        self.assertEqual(skill.read_text(), "PRIVATE")

    def test_copilot_is_g2_only_and_requires_both_approvals(self):
        from stillonpar.cli import parser, run
        store = self.root / "round"
        packet = self.root / "packet"
        reply = self.root / "response"
        self.cli("review", "init", "--store", store, "--input", ROOT / "acceptance/panel_case.json")
        binary = self.root / "copilot"
        binary.write_text('''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
assert "GH_TOKEN" not in os.environ
assert "PRIVATE" not in os.environ
assert not list(Path.cwd().iterdir())
assert "--disable-builtin-mcps" in sys.argv
assert "--no-custom-instructions" in sys.argv
assert "--allow-all" not in sys.argv
if "--version" in sys.argv:
    assert "COPILOT_GITHUB_TOKEN" not in os.environ
    print("GitHub Copilot CLI 1.0.129.")
    sys.exit()
data = json.load(sys.stdin)
assert data["role"] == "G2"
assert sys.argv[sys.argv.index("--max-ai-credits") + 1] == "30"
assert os.environ["COPILOT_GITHUB_TOKEN"] == "synthetic-only"
assert "PRIVATE-CANARY" not in str(data)
r=data["response"]
r["summary"]="Only assessed the approved inventory."
r["reviewer"]={"session":"spoofed"}
print(json.dumps(r))
''')
        binary.chmod(0o700)
        def call(*extra, credits=30):
            cmd = ["copilot", "--store", str(store), "--out", str(reply), "--credits", str(credits),
                   "--model", "declared", *extra]
            return run(parser().parse_args(cmd))[0]
        env = {"PATH": str(self.root) + ":" + os.environ["PATH"], "GH_TOKEN": "not-for-copilot",
               "PRIVATE": "secret", "COPILOT_GITHUB_TOKEN": ""}
        with patch.dict(os.environ, env):
            with self.assertRaises(ValueError):
                call()
            common = ("--store", store, "--role", "G2")
            plan = self.cli("review", "preview", *common)
            self.cli("review", "export", *common, "--confirm", plan["id"], "--out", packet)
            for credits in (1, 29, 101):
                with self.assertRaises(ValueError):
                    call(credits=credits)
            outgoing = call()
            self.assertEqual(outgoing["credits"], 30)
            self.assertEqual(outgoing["cli_invocations"], 2)
            self.assertEqual(outgoing["version_checks"], 1)
            self.assertEqual(outgoing["review_requests"], 1)
            self.assertNotIn("PRIVATE-CANARY", str(outgoing))
            self.assertFalse(reply.exists())
            with self.assertRaises(ValueError):
                call("--confirm", outgoing["id"], "--isolated")
            os.environ["COPILOT_GITHUB_TOKEN"] = "synthetic-only"
            with self.assertRaises(ValueError):
                call("--confirm", outgoing["id"])
            with self.assertRaises(ValueError):
                call("--confirm", plan["id"], "--isolated")
            result = call("--confirm", outgoing["id"], "--isolated")
            self.assertEqual(result["status"], "saved")
            record = json.loads(reply.read_text())
            self.assertNotEqual(record["reviewer"]["session"], "spoofed")
            self.assertEqual(record["reviewer"]["isolation"]["permissions"], "unknown")
            self.assertEqual(reply.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(ValueError):
                call("--confirm", outgoing["id"], "--isolated")
            view = self.cli("review", "report", "--store", store)
            self.assertEqual(view["roles"]["G2"]["status"], "missing")
            self.cli("review", "import", "--store", store, "--input", reply)
            with self.assertRaises(ValueError):
                call()

    def test_local_skill_trial_is_explicit(self):
        import subprocess
        import sys
        cp = subprocess.run([sys.executable, "-I", ROOT / "tools/codex_trial.py"],
                            env={"PATH": ""}, text=True, capture_output=True, check=True)
        self.assertIn("skills/list", json.loads(cp.stdout)["requests"])

    def test_api_extension_validates_packet_and_result_before_import(self):
        from stillonpar.integrations import exchange
        store = self.root / "round"
        self.cli("review", "init", "--store", store, "--input", ROOT / "acceptance/panel_case.json")
        common = ("--store", store, "--role", "G2")
        plan = self.cli("review", "preview", *common)
        calls = []

        def external(data):
            calls.append(data)
            return {"format": "bogus"}

        with self.assertRaises(ValueError):
            exchange(store, plan["id"], external)
        self.cli("review", "export", *common, "--confirm", plan["id"], "--out", self.root / "packet")
        with self.assertRaises(ValueError):
            exchange(store, "wrong", external)
        self.assertEqual(calls, [])
        with self.assertRaises(ValueError):
            exchange(store, plan["id"], external)
        self.assertEqual(json.loads(calls[0]), plan)
        self.cli("review", "revoke", "--store", store)
        with self.assertRaises(ValueError):
            exchange(store, plan["id"], external)
        self.assertEqual(len(calls), 1)

    def test_revoke_during_preflight_and_screen_discarded_metadata(self):
        from types import SimpleNamespace
        from stillonpar.integrations import exchange, _send
        store = self.root / "round"
        self.cli("review", "init", "--store", store, "--input", ROOT / "acceptance/panel_case.json")
        common = ("--store", store, "--role", "G2")
        plan = self.cli("review", "preview", *common)
        self.cli("review", "export", *common, "--confirm", plan["id"], "--out", self.root / "packet")
        args = SimpleNamespace(store=store, model="requested", credits=30, seconds=5)
        dispatched = []

        def stub(command, cwd, env, data, deadline):
            if "--version" in command:
                if mode == "revoked":
                    self.cli("review", "revoke", "--store", store)
                return 0, "GitHub Copilot CLI 1.0.129.", ""
            dispatched.append(mode)
            result = json.loads(data)["response"]
            result["summary"] = "Counted the selected entries."
            if mode == "marker":
                result["reviewer"]["tools"] = "PRIVATE-CANARY"
            if mode == "shared":
                result["reviewer"]["isolation"]["context"] = "shared"
            if mode == "token":
                result["summary"] = "synthetic-only"
            return 0, json.dumps(result).replace("synthetic-", "synthetic\\u002d"), ""

        with patch.dict(os.environ, {"COPILOT_GITHUB_TOKEN": "synthetic-only"}), \
                patch("stillonpar.integrations._execute", side_effect=stub):
            for mode in ("normal", "marker", "shared", "token", "revoked"):
                with self.subTest(mode=mode):
                    def send():
                        return exchange(store, plan["id"], lambda b: _send(args, "stub", b))
                    if mode == "normal":
                        self.assertEqual(send()["reviewer"]["model"], "requested")
                    else:
                        with self.assertRaises(ValueError):
                            send()
            self.assertNotIn("revoked", dispatched)

    def test_manual_adapter_cannot_screen_away_a_shared_context(self):
        from stillonpar.integrations import exchange
        from stillonpar.panel import screen_group2
        store, _, reply = self._pending_external_review("internal")
        reply["reviewer"]["session"] = "external"
        ledger = store / "ledger.jsonl"
        before = ledger.read_bytes()

        def adapter(packet):
            raw = json.loads(packet)["response"]
            raw["summary"] = reply["summary"]
            raw["reviewer"]["isolation"]["context"] = context
            screen_group2(store, raw)
            raw["reviewer"] = reply["reviewer"]
            return raw

        for context in ("shared", " Shared ", None, []):
            with self.subTest(context=context), self.assertRaisesRegex(ValueError, "context"):
                exchange(store, reply["packet"], adapter)
        for context in ("unknown", "isolated"):
            with self.subTest(context=context):
                self.assertEqual(exchange(store, reply["packet"], adapter), reply)
        self.assertEqual(ledger.read_bytes(), before)

    def _pending_external_review(self, alias):
        store = self.root / "round"
        self.cli("review", "init", "--store", store, "--input", ROOT / "acceptance/panel_case.json")

        def packet(role):
            common = ("--store", store, "--role", role)
            view = self.cli("review", "preview", *common)
            self.cli("review", "export", *common, "--confirm", view["id"], "--out", self.root / role)
            answer = view["response"]
            answer["summary"] = "Inspected the selected file."
            answer["reviewer"].update(provider="github-copilot", model="requested", tools="unknown")
            return answer

        initial = packet("G1B")
        initial["reviewer"]["session"] = alias
        path = self.root / "reply.json"
        path.write_text(json.dumps(initial))
        self.cli("review", "import", "--store", store, "--input", path)
        return store, initial, packet("G2")

    def test_copilot_cannot_hide_a_reused_initial_session_behind_a_local_alias(self):
        from types import SimpleNamespace
        from stillonpar.integrations import exchange, _send
        alias = "5db48d21-0d28-49b7-8909-cf339b15cdf4"
        store, initial, reply = self._pending_external_review(alias)
        path = self.root / "reply.json"
        args = SimpleNamespace(store=store, model="requested", credits=30, seconds=5)

        def stub(command, cwd, env, data, deadline):
            if "--version" in command:
                return 0, "GitHub Copilot CLI 1.0.129.", ""
            return 0, json.dumps(reply), ""

        def send():
            return exchange(store, reply["packet"], lambda data: _send(args, "stub", data))

        with patch.dict(os.environ, {"COPILOT_GITHUB_TOKEN": "synthetic-only"}), \
                patch("stillonpar.integrations._execute", side_effect=stub):
            for session in (alias, alias.upper(), alias.replace("-", ""), "{" + alias + "}",
                            "urn:uuid:" + alias):
                with self.subTest(session=session):
                    reply["reviewer"]["session"] = session
                    with self.assertRaisesRegex(ValueError, "distinct sessions"):
                        send()
            for session in ("", "unknown", "0" * 32, "another-session", alias[:-1] + "5"):
                with self.subTest(session=session):
                    reply["reviewer"]["session"] = session
                    result = send()
                    self.assertTrue(result["reviewer"]["session"].startswith("copilot-"))
                    self.assertEqual(result["reviewer"]["isolation"]["context"], "unknown")
        for session in (alias, alias.upper(), alias.replace("-", "")):
            with self.subTest(session=session):
                reply["reviewer"]["session"] = session
                path.write_text(json.dumps(reply))
                error = self.cli("review", "import", "--store", store, "--input", path, ok=False)
                self.assertIn("distinct sessions", error)
        report = self.cli("review", "report", "--store", store)
        self.assertEqual(report["roles"]["G2"]["status"], "missing")
        self.assertEqual(report["roles"]["G1B"]["result"], initial)

    def test_uuid_spelling_in_manual_import_and_earlier_ledger(self):
        from stillonpar.panel import validate_group2
        from stillonpar.panel_material import digest, encoded
        alias = "f9749364-71b7-4810-8729-34df516ded81"
        store, initial, reply = self._pending_external_review(alias.replace("-", ""))
        ledger = store / "ledger.jsonl"
        original = ledger.read_bytes()
        for session in ("0" * 32, "00000000-0000-0000-0000-000000000000", alias):
            with self.subTest(session=session), self.assertRaises(ValueError):
                reply["reviewer"]["session"] = session
                validate_group2(store, reply)

        # Earlier protocol 3 stores could retain both UUID spellings.
        last = json.loads(original.splitlines()[-1])
        row = dict(index=last["index"] + 1, at=last["at"], previous=last["digest"],
                   event="import", data=reply)
        row["digest"] = digest(row)
        before = original + encoded(row) + b"\n"
        ledger.write_bytes(before)
        report = self.cli("review", "report", "--store", store)
        self.assertEqual(ledger.read_bytes(), before)
        self.assertEqual(report["roles"]["G1B"]["result"], initial)
        self.assertEqual(report["roles"]["G2"]["result"], reply)
        pair, = report["comparisons"]
        self.assertEqual(pair["labels"]["session"], "same")
        self.assertIn("G2", report["legacy_gaps"])
        self.assertIn("same session alias", report["legacy_gaps"]["G2"])
        self.assertFalse(pair["independence_verified"])

    def test_skill_preview_can_be_read_in_both_languages(self):
        result = invoke(self.root, "skill", "install", "--root", self.root / "skills")
        self.assertEqual(result.returncode, 0)
        self.assertIn("\n## 本地审计\n", result.stdout)
        self.assertIn("\n## Audit locally\n", result.stdout)
        self.assertIn("sha256:", result.stdout)
