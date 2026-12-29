"""Build a new, disposable T04 demonstration from trusted synthetic programs."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

PAGES = Path(__file__).resolve().parent / "synthetic/codex"
TAGS = ["a", "a", "B"]
RULES = [
    {"id": "R1", "from": "U1", "check": "integer_equals", "field": "version", "value": 1},
    {"id": "R2", "from": "U1", "until": "U2", "check": "unique", "field": "tags"},
    {"id": "R3", "from": "U2", "check": "sequence_equals", "field": "tags", "value": TAGS},
]
# Each scenario is a separate exporter. All share the same four Git commits.
# A delivery of uncommitted inventory edits has no recoverable mapping.
PLANS = {"newsletter": "BTFF", "archive": "BTXF", "inventory": "BTTF", "catalog": "BTXX"}
DATES = {"B": "2026-12-28T23:50:00+08:00", "T": "2026-12-28T23:59:55+08:00",
         "D": "2026-12-29T00:01:10+08:00", "N": "2026-12-29T01:00:00+08:00"}
PYTHON = {
    "B": '{"tags": tags}',
    "T": '{"version": 1, "tags": tags}',
    "X": '{"version": 1, "tags": list(dict.fromkeys(tags))}',
    "F": '{"tags": tags, "version": 1}, indent=2',
}
JAVASCRIPT = {
    "B": "{tags}",
    "T": "{version: 1, tags}",
    "X": "{version: 1, tags: [...new Set(tags)]}",
    "F": "{tags, version: 1}, null, 2",
}


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def history(folder, language):
    folder.mkdir()
    index = json.loads((PAGES / "index.json").read_text(encoding="utf-8"))
    write_json(folder / "index.json", index)
    thread = index["pages"][0]["params"]["threadId"]
    turns = []
    for alias, file in (("U1", "page-2.json"), ("U2", "page-1.json")):
        page = json.loads((PAGES / file).read_text(encoding="utf-8"))
        turn = page["data"][0]
        turns.append({"id": alias, "thread": thread, "turn": turn["id"]})
        if alias == "U2":
            # These are historical events only. Never replay the transcript.
            _, test, edit, _ = turn["items"]
            edit["changes"][0]["path"] = "catalog.py"
            if language == "javascript":
                test["command"] = "node --test --test-name-pattern=version"
                test["aggregatedOutput"] = "1 passed\n"
                edit["changes"][0].update(
                    path="catalog.js", diff="@@ -1 +1 @@\n-return tags\n+return [...new Set(tags)]\n")
        write_json(folder / file, page)
    return turns


def repository(repo, language):
    repo.mkdir()
    env = {"PATH": os.environ.get("PATH", os.defpath), "HOME": str(repo.parent),
           "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_ATTR_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}
    for role in ("AUTHOR", "COMMITTER"):
        env[f"GIT_{role}_NAME"] = "Fixture"
        env[f"GIT_{role}_EMAIL"] = "fixture@example.invalid"

    def run(*args, data=None):
        return subprocess.run(args, cwd=repo, env=env, text=True, input=data,
                              stdout=subprocess.PIPE, timeout=10, check=True).stdout

    def git(*args):
        return run("git", "-c", f"core.hooksPath={os.devnull}", *args)

    if language == "python":
        command, extension = [sys.executable, "-I", "-S", "-B", "-c"], "py"
        template = "import json, sys\ntags = json.load(sys.stdin)\nprint(json.dumps(%s))\n"
        variants = PYTHON
    else:
        command, extension = ["node", "--eval"], "js"
        template = ("const tags = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
                    "console.log(JSON.stringify(%s));\n")
        variants = JAVASCRIPT
    runtime = run(command[0], "--version").strip()
    if language == "javascript":
        runtime = f"Node.js {runtime}"
    git("init", "--quiet", "--template=", "-b", "main")
    versions = {}
    observations = {name: {} for name in PLANS}
    for i, (stage, when) in enumerate(DATES.items()):
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = when
        programs = {name: template % variants[plan[i]] for name, plan in PLANS.items()}
        for name, source in programs.items():
            (repo / f"{name}.{extension}").write_text(source, encoding="utf-8")
        git("add", ".")
        git("commit", "--quiet", "-m", f"Synthetic {stage}")
        sha = git("rev-parse", "HEAD").strip()
        versions[stage] = {"kind": "commit", "id": sha}
        for name, source in programs.items():
            filename = f"{name}.{extension}"
            if git("show", f"{sha}:{filename}") != source:
                raise ValueError("synthetic program does not match commit")
            if stage == "B" or (stage == "D" and name == "inventory"):
                continue
            # Execute only in-memory constants from this driver, never Git or history data.
            raw = run(*command, source, data=json.dumps(TAGS))
            if stage == "T":
                value = json.loads(raw)["version"]
                if type(value) is not int or value != 1:
                    raise ValueError("synthetic version self-test failed")
                continue
            observations[name][stage] = {
                "version": sha, "output_json": raw, "checker": f"json-stdin-v1 {filename}",
                "environment": runtime,
            }
    return versions, observations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, metavar="NEW_DIRECTORY")
    parser.add_argument("--language", choices=("python", "javascript"), default="python")
    args = parser.parse_args()
    root = args.destination.absolute()
    try:
        root.mkdir(mode=0o700)
    except FileExistsError:
        parser.error("choose a new directory")
    turns = history(root / "codex", args.language)
    refs, observed = repository(root / "repo", args.language)
    # Reuse the same synthetic conversation as a template for independent scenarios.
    common = {"turns": turns, "source": "U2", "at": DATES["D"]}
    entries = [{"id": "draft", "task": "draft", "kind": "not_delivered", **common}]
    for name in PLANS:
        versions = refs.copy()
        corrections = []
        if name == "inventory":
            versions["D"] = {"kind": "unknown", "reason": "Uncommitted delivery edits were lost."}
        if name == "archive":
            versions["D"] = refs["T"]
            corrections.append({"stage": "D", "ref": refs["D"], "at": DATES["N"],
                                "reason": "The handoff named the later export commit."})
        entries.append({
            "id": name, "task": name, "kind": "delivery", **common,
            "test": {"source": "U2", "item": "check-version", "assertion": "version_equals_1"},
            "requirements": [dict(rule, approved=True) for rule in RULES],
            "versions": versions, "corrections": corrections, "observations": observed[name],
        })
    write_json(root / "review.json", {"format": "review-1", "entries": entries})


if __name__ == "__main__":
    main()
