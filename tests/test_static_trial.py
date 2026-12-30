"""Synthetic contrasts for the study-only static projection."""
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


class StaticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "tools/static_trial.py"
        spec = importlib.util.spec_from_file_location("static_trial", path)
        cls.tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.tool)

    def test_missing_artifact_is_not_a_negative_observation(self):
        observation = self.tool.contract("c", "d", "a" * 40, {"complete": True}, None)
        snapshot = observation["cases"][0]["snapshots"]["N"]
        self.assertNotIn("output_json", snapshot)
        negative = self.tool.contract("c", "d", "b" * 40, {"complete": True}, {"complete": False})
        obj = negative["cases"][0]["snapshots"]["N"]
        self.assertIs(json.loads(obj["output_json"])["complete"], False)

    def test_exact_version_controls(self):
        for version in ("1.0", "latest", "1.0.0-beta", "24.x", "~1.0.0", "1.2.3\n", 1):
            self.assertFalse(self.tool.release(version))
        self.assertTrue(self.tool.release("0.14.337"))

    def test_second_reading_is_never_copied_onto_the_original(self):
        for earlier, later in ((None, {"v": True}), ({"v": False}, {"v": True}),
                               ({"v": True}, None), ({"v": True}, {"v": False})):
            with self.subTest(earlier=earlier, later=later):
                item = self.tool.contract("scope", "source", "a"*40, {"v": True},
                                          earlier, followup=("b"*40, later))
                stages = item["cases"][0]["snapshots"]
                for stage, sha, value in (("D", "a"*40, earlier), ("N", "b"*40, later)):
                    self.assertEqual(stages[stage]["commit"], sha)
                    if value is None:
                        self.assertNotIn("output_json", stages[stage])
                    else:
                        self.assertEqual(json.loads(stages[stage]["output_json"]), value)

    def test_changed_git_object_identity_rejects_even_matching_sha256(self):
        from hashlib import sha256
        with TemporaryDirectory() as temp:
            path = Path(temp) / "demo"
            path.write_bytes(b"public")
            with self.assertRaisesRegex(ValueError, "object"):
                self.tool.read_blob(path, sha256(b"public").hexdigest(), "1"*40)

    def test_resolved_version_needs_an_application_dependency(self):
        manifest = {"package": {"name": "demo", "version": "3.0.0"},
                    "dependencies": {"tauri": {"version": "=1.0.0"}}}
        app = dict(name="demo", version="3.0.0", dependencies=["tauri"])
        lib = dict(name="tauri", version="1.0.0")
        self.assertEqual(self.tool.desktop(manifest, [app, lib]), {"major": 1})
        self.assertIsNone(self.tool.desktop(manifest, [app, lib, lib]))
        self.assertIsNone(self.tool.desktop(manifest, [app, dict(lib, version="2.3.0")]))
        self.assertIsNone(self.tool.desktop(manifest, [dict(app, dependencies=["tauri-cli"]), lib]))

    def test_reject_different_bytes_and_indirect_sources(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "demo"
            path.write_bytes(b"file")
            with self.assertRaisesRegex(ValueError, "digest"):
                self.tool.read_blob(path, "0" * 64)
            alias = path.with_name("other")
            alias.symlink_to(path)
            with self.assertRaisesRegex(ValueError, "regular"):
                self.tool.read_blob(alias, "0" * 64)
