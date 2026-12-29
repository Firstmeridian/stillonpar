# Start StillOnPar development in WSL Ubuntu

[简体中文](wsl_ZH.md) · [Paste the goal](goal.md) · [Four checks](plan.md#t01) · [Records](../records.md)

This guide uses the [initial commit](https://github.com/Firstmeridian/stillonpar/commit/dbcd804c85692234302fd6729982ab8e35450cba) observed on 2026-12-30. The repository already holds its Apache-2.0 `LICENSE`. The kit excludes that file and `.git`. No step pushes to the remote. If the repository already contains the kit, inspect the current documents and continue with environment setup.

## 1　Check your environment

Open Ubuntu in Windows Terminal. Run the blocks in **WSL Bash**, one section at a time. Resolve errors before moving on. Enter `/goal` only inside interactive Codex. Keep the project in `~/src` on the WSL filesystem for Linux tools.

```bash
git --version
python3 --version
type -a codex
codex --version
codex login status
codex features list | grep -w goals
```

- Development uses Python 3.11+ and Git 2.28+. The fixture check alone works with Python 3.9+ and Git. Reuse your WSL installation of Codex CLI. Run `codex login` if signed out. If Codex is missing, [install it in WSL](https://developers.openai.com/codex/cli/).
- Install the following tools if needed. Ubuntu defaults vary by release. If the default Python is below 3.11, use a suitable interpreter such as `python3.12` with its matching venv package in place of `python3` for environment creation. Existing uv users can instead create the environment with `uv venv --python 3.12 --seed .venv`.
- For T04, JavaScript or Bash can serve as the second language. The test driver can use available tools without adding a Node.js runtime dependency to the product. Docker, extra model accounts and private history exports are unnecessary.

```bash
sudo apt update
sudo apt install -y git unzip python3 python3-venv
```

## 2　Prepare the repository and bilingual kit

Run the following commands in WSL to open the Linux downloads directory. Copy `StillOnPar-WSL-Kit.zip` there unchanged. If Windows interop is unavailable, point `archive` below at the actual file path, such as your Windows downloads directory on a mounted drive.

```bash
mkdir -p "$HOME/Downloads"
cd "$HOME/Downloads"
explorer.exe .
```

**Fresh clone**　Run the entire block. The archive contains a `stillonpar/` top-level folder, so extract into its parent `~/src`. Cloning stops if the destination is already populated. If upstream contains additional files, the commands stop before unpacking. For either case, use the existing checkout instructions below.

```bash
(
  set -eu
  archive="$HOME/Downloads/StillOnPar-WSL-Kit.zip"
  test -r "$archive"
  mkdir -p "$HOME/src"
  cd "$HOME/src"
  git clone https://github.com/Firstmeridian/stillonpar.git stillonpar
  cd stillonpar
  git log -1 --oneline
  git status --short --branch
  test "$(git ls-files)" = "LICENSE" || { echo "Existing files detected. Compare before merging."; exit 1; }
  git switch -c dev/audit-t01-t04
  unzip -qn "$archive" -d "$HOME/src"
  python3 tools/check_docs.py
  python3 acceptance/check_example.py
  git diff --exit-code -- LICENSE
  git status --short --branch
)
```

**Existing checkout**　Preserve your checkout and edits. Run the following commands at the repository root to compare the files. For a clean initial checkout, use `git switch -c dev/audit-t01-t04` and then `cp -an "$stage/stillonpar/." .` to add only missing files. If you have an older kit, reconcile overlapping files individually, particularly the old instruction to stop after T01. Skip reimport if this bilingual kit is already in place. Preserve the existing license and local changes.

```bash
git status --short --branch
stage="$(mktemp -d)"
unzip -q "$HOME/Downloads/StillOnPar-WSL-Kit.zip" -d "$stage"
diff -qr --exclude=.git --exclude=.venv --exclude=LICENSE "$stage/stillonpar" .
```

`diff` returns 1 for differences. After integration run `python3 tools/check_docs.py` and `python3 acceptance/check_example.py` at the repository root. Expect 15 document pairs initially, then `4 synthetic cases matched. No product was tested.` The document check covers paired files, reciprocal links, ordinary inline Markdown paths and task anchors. Review translation accuracy separately. The fixture check leaves T01 pending.

## 3　Set up the environment and local baseline

Adjust the path for an existing checkout. Verify Python before installing build and test tools. Package installation may need network access. For offline preparation use a local wheel directory with `--no-index --find-links`. Product audits and offline checks should run without a network. The initial kit has no `pyproject.toml`. T01 creates and validates the local package.

```bash
cd "$HOME/src/stillonpar"
python3 -c 'import sys; assert sys.version_info >= (3, 11), "Use Python 3.11+"'
python3 -m venv .venv
source .venv/bin/activate
python -m pip install setuptools wheel build pytest
python -m pytest --version
```

Consider a local preparation commit to make subsequent product changes easy to inspect. Stage these paths together only on the new, clean development branch. Select individual files if other work exists. Inspect the staged changes and whitespace checks.

```bash
git add -- .gitignore README*.md AGENTS*.md CHANGELOG*.md docs acceptance tools/check_docs.py
git diff --cached --check
git diff --cached --stat
git status --short --branch
```

When the index contains only the setup files, run the following locally. If needed, configure `git config user.name` and `git config user.email` in this repository first with your name and intended public email.

```bash
git commit -m "docs: prepare bilingual development plan and offline fixtures"
git status --short --branch
```

## 4　Start, pause and resume

Run `codex` at the repository root with the virtual environment active. If `codex features list` shows `goals` set to `false`, use `codex --enable goals` for this invocation. If the feature is absent, type `/` to check available commands. When the command is unavailable, verify the version and update through your installation channel. Keep the sandbox settings in place.

Check the working directory and that workspace edits are allowed, then paste the single line from [the goal](goal.md). Use `/goal` for status, `/goal pause` to pause, `/goal edit` to revise and `/goal resume` to continue a paused goal. One goal can span several turns. Closing the terminal, usage limits or approval prompts may interrupt the work.

After closing the terminal, select the original conversation with the following commands and check its goal and progress. If you enabled the feature for one invocation, use `codex --enable goals resume` on return. Only a paused goal needs `/goal resume`. If the thread cannot be restored, use the same goal in a new session to reconcile the handoff with the working tree. Keep one active writer per working tree.

```bash
cd "$HOME/src/stillonpar"
source .venv/bin/activate
git status --short --branch
codex resume
```

At handoff inspect `git status --short`, `git diff --stat`, new files and both records. Reproduce one product report with the recorded commands. This goal leaves product changes uncommitted, unpushed and unpublished. Personal histories are out of scope.

[WSL filesystem](https://learn.microsoft.com/en-us/windows/wsl/filesystems) · [Codex CLI commands](https://developers.openai.com/codex/cli/slash-commands/) · [Codex goals](https://developers.openai.com/cookbook/examples/codex/using_goals_in_codex)
