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
        self.assertFalse(target.exists())
        self.cli(*cmd, "--confirm", "wrong", ok=False)
        approved = (*cmd, "--confirm", plan["id"])
        self.assertEqual(self.cli(*approved)["status"], "installed")
        self.assertEqual(self.cli(*approved)["status"], "unchanged")
        skill = target / "stillonpar/SKILL.md"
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

    def test_skill_preview_can_be_read_in_both_languages(self):
        result = invoke(self.root, "skill", "install", "--root", self.root / "skills")
        self.assertEqual(result.returncode, 0)
        self.assertIn("\n## 本地审计\n", result.stdout)
        self.assertIn("\n## Audit locally\n", result.stdout)
        self.assertIn("sha256:", result.stdout)
