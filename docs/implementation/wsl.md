# Verify StillOnPar in WSL Ubuntu

[简体中文](wsl_ZH.md) · [Usage](../usage.md) · [Optional Codex goal](goal.md) · [Development log](../records.md)

T01–T04 are implemented on `dev/audit-t01-t04`. Use a fresh checkout to reproduce the offline checks on your WSL installation. The earlier WSL ZIP is obsolete. Leave `main` and any existing checkout untouched. This guide makes no claim about results on your machine, live model behavior or a release.

## 1. Check the tools

Open Ubuntu in Windows Terminal. Run each block in WSL Bash and resolve errors before continuing. Use Python 3.11 or later with `venv`, system Git 2.28 or later and the system time zone database. The full suite also needs `node` for the JavaScript fixtures. The audit command itself does not need Node.js or Codex.

If tools are missing, install the Ubuntu packages.

```bash
sudo apt update
sudo apt install -y git python3 python3-venv nodejs tzdata
```

```bash
python3 --version
python3 -c 'import sys; assert sys.version_info >= (3, 11), "Use Python 3.11+"'
git --version
node --version
```

If the default interpreter is too old, use an installed Python 3.11+ with its matching venv package, such as `python3.12` and `python3.12-venv`. Use that executable for the version check and to create the environment. After activation, `python3` uses the environment's interpreter.

## 2. Clone the development branch

Use a new directory on the WSL filesystem. If `~/src/stillonpar-audit` exists, pick a different name in the clone and directory commands. Record the full commit ID and confirm the branch is `dev/audit-t01-t04` with a clean working tree.

```bash
mkdir -p "$HOME/src" &&
cd "$HOME/src" &&
git clone --branch dev/audit-t01-t04 https://github.com/Firstmeridian/stillonpar.git stillonpar-audit &&
cd stillonpar-audit &&
git status --short --branch &&
git rev-parse HEAD
```

From the repository root, prepare the build tools. Cloning and installing dependencies can require network access. For a local wheel directory, add `--no-index --find-links /path/to/wheels` to the pip command.

```bash
python3 -m venv .venv &&
source .venv/bin/activate &&
python3 -m pip install --upgrade 'pip>=23' 'setuptools>=77' wheel
```

## 3. Verify a clean installation

```bash
python3 tools/verify.py
```

The verifier checks paired documentation and synthetic fixtures, builds a fresh wheel, inspects its contents and installs it in a temporary environment. It runs both help commands and the standard-library `unittest` suite outside the checkout, including Python and JavaScript repositories. A final isolated audit reads a copy of the four-case input. These steps run offline.

Look for a zero exit status and the final message `Isolated audit matched all four cases.` The earlier message `4 synthetic cases matched. No product was tested.` covers only the fixture check. Record any failures or skips separately. See the [acceptance criteria](plan.md#t01).

## 4. Inspect the reports in a development install

This optional editable install gives your active environment a `stillonpar` command. The verifier uses its own wheel. The demo driver creates a new directory per language, commits synthetic files to temporary repositories and runs its own trusted sample programs to collect observations. The audit reads the resulting evidence without running code from the repositories or transcripts.

```bash
python3 -m pip install --no-index --no-build-isolation --no-deps -e . &&
(
  set -eu
  workspace="$(mktemp -d)"
  echo "$workspace"
  for language in python javascript
  do
    run="$workspace/$language"
    python3 acceptance/demo.py "$run" --language "$language"
    stillonpar audit --input "$run/review.json" --repo "$run/repo" \
      --index "$run/codex/index.json" --since 2026-12-29 --until 2026-12-30 \
      --timezone Asia/Taipei
  done
)
```

The printed temporary directory contains both runs. The window covers December 29 in Taipei and excludes December 30. Compare the actions with the [sample report](../../acceptance/example.txt). The two languages have different Git IDs. Both should lead with `FIX  catalog`, retain the historical failure for `archive` and show `inventory` as `D=UNKNOWN  N=PASS`. See [usage](../usage.md) for the input contracts and JSON output.

## 5. Resume or investigate a failure

In a new terminal, reopen the same checkout and inspect the local state.

```bash
cd "$HOME/src/stillonpar-audit" &&
source .venv/bin/activate &&
git status --short --branch &&
git diff --stat &&
git diff --check
```

For a reproducible T01–T04 defect, use `git switch -c local/verify-t01-t04` before editing. Keep the failing case, fix the cause and rerun `python3 tools/verify.py`. Inspect new files too. Keep changes local for review. Use only synthetic logs for this replay. Follow the candidate workflow for later tasks.

If you use Codex CLI, start `codex` at the repository root and paste the [one-line goal](goal.md) in the interactive session. Use `codex resume` to return to that session and check its progress against the working tree. Keep one writer per checkout. The offline checks can also be run directly without a Codex account.
