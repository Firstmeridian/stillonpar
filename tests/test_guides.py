"""Check the current installation instructions without running shell snippets."""
import re
import shlex
import tomllib
import unittest

from test_command import ROOT


PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
REPOSITORY = PROJECT["urls"]["Repository"]
START = ("README", "docs/page", "docs/implementation/wsl")
SHELL = re.compile(r"^(\x60{3}|~{3})(?:bash|sh)\n(.*?)^\1$", re.M | re.S)


def guides(stem):
    for suffix in (".md", "_ZH.md"):
        path = ROOT / (stem + suffix)
        yield path.relative_to(ROOT), path.read_text(encoding="utf-8")


class CandidateGuides(unittest.TestCase):
    def test_current_status_identifies_main(self):
        for stem in ("README", "docs/implementation/wsl", "docs/implementation/plan", "docs/handoff"):
            for path, text in guides(stem):
                with self.subTest(guide=path):
                    intro = text.partition("\n## ")[0]
                    self.assertIn(PROJECT["version"], intro)
                    self.assertIn("`main`", intro)
        for path, text in guides("docs/page"):
            with self.subTest(guide=path):
                self.assertIn(f"]({REPOSITORY}/tree/main)", text)

    def test_install_examples_clone_the_default_branch(self):
        for stem in START:
            for path, text in guides(stem):
                with self.subTest(guide=path):
                    clones = [shlex.split(line) for _, block in SHELL.findall(text)
                              for line in block.splitlines()
                              if line.startswith("git clone ")]
                    self.assertTrue(clones)
                    for command in clones:
                        self.assertIn(REPOSITORY + ".git", command)
                        self.assertFalse(any(arg.startswith(("--branch", "-b")) for arg in command))

    def test_candidate_version_and_commands_agree_in_both_languages(self):
        for stem in (*START, "docs/handoff", "docs/implementation/upgrade"):
            with self.subTest(guide=stem):
                blocks = []
                for path, text in guides(stem):
                    self.assertTrue(PROJECT["version"] in text, f"Missing candidate version in {path}")
                    blocks.append([code for _, code in SHELL.findall(text)])
                self.assertTrue(blocks[0])
                self.assertEqual(*blocks)

    def test_page_links_open_files_on_main(self):
        prefix = re.escape(REPOSITORY + "/blob/")
        for guide, text in guides("docs/page"):
            links = re.findall(prefix + r"([^)\s]+)", text)
            self.assertTrue(links)
            for link in links:
                with self.subTest(guide=guide, link=link):
                    branch, path = link.split("/", 1)
                    self.assertEqual(branch, "main")
                    self.assertTrue((ROOT / path).is_file())
                    if path.endswith(".md"):
                        self.assertEqual(path.endswith("_ZH.md"), guide.name.endswith("_ZH.md"))
