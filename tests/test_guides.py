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

    def test_readme_introduces_the_same_product_in_both_languages(self):
        for path, text in guides("README"):
            with self.subTest(guide=path):
                self.assertTrue(text.startswith(
                    "# StillOnPar\n\n### Did Your Agent Regress?\n\n"
                    "StillOnPar is a tool for continuous evaluation and retrospective auditing of AI coding agents.\n"))
                for stem in ("getting-started", "examples", "configuration", "architecture"):
                    self.assertIn("](docs/" + stem + ("_ZH.md)" if "_ZH" in path.name else ".md)"), text)

    def test_review_branch_is_selected_before_installation(self):
        # Remove this gate at merge, when main itself carries the candidate.
        for stem in START:
            for path, text in guides(stem):
                with self.subTest(guide=path):
                    commands = "\n".join(block for _, block in SHELL.findall(text))
                    clone = commands.index("git clone ")
                    switch = commands.find("git switch dev/rc3-evidence-reliability", clone)
                    self.assertTrue(clone < switch < commands.index(" -m venv ", clone))
                    self.assertIn("0.1.0rc2", text)

    def test_reader_examples_match_and_figures_are_paired(self):
        fence = re.compile(r"^(\x60{3}|~{3})mermaid\n(.*?)^\1$", re.M | re.S)
        for stem, minimum in (("getting-started", 0), ("configuration", 1), ("architecture", 4), ("examples", 1)):
            with self.subTest(stem=stem):
                pair = list(guides("docs/" + stem))
                scripts = [[code for _, code in SHELL.findall(body)] for _, body in pair]
                self.assertEqual(*scripts)
                if stem in ("getting-started", "examples"):
                    self.assertTrue(scripts[0])
                figures = [[body.splitlines()[0] for _, body in fence.findall(text)] for _, text in pair]
                self.assertEqual(*figures)
                self.assertGreaterEqual(len(figures[0]), minimum)
                if stem == "architecture":
                    self.assertIn("sequenceDiagram", figures[0])
                    for _, text in pair:
                        for role in ("G1A", "G1B", "G2", "G3", "G3-check"):
                            self.assertIn(role, text)

    def test_shell_examples_across_the_documentation_stay_paired(self):
        paths = set(ROOT.glob("*.md"))
        for folder in ("docs", "acceptance", "src/stillonpar/skill"):
            paths.update((ROOT / folder).rglob("*.md"))
        for path in sorted(paths):
            if path.stem.endswith("_ZH"):
                continue
            with self.subTest(guide=path.relative_to(ROOT)):
                pair = list(guides(str(path.relative_to(ROOT).with_suffix(""))))
                # Translate whole-line explanatory comments, never commands.
                scripts = [[[line for line in block.splitlines() if not line.startswith("# ")]
                            for _, block in SHELL.findall(body)] for _, body in pair]
                self.assertEqual(*scripts)

    def test_candidate_handoff_and_changelog_link_the_review(self):
        # This check shares the pre-merge scope of the install instructions.
        review = re.search(re.escape(REPOSITORY) + r"/pull/[1-9]\d*", next(guides("CHANGELOG"))[1])
        self.assertIsNotNone(review)
        for stem in ("README", "CHANGELOG", "docs/handoff", "docs/page"):
            for path, text in guides(stem):
                with self.subTest(guide=path):
                    self.assertIn(PROJECT["version"], text)
                    self.assertIn(f"]({review.group()})", text)
                    self.assertIn("0.1.0rc2", text)
