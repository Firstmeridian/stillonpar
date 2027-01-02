# Verify StillOnPar in WSL Ubuntu

[简体中文](wsl_ZH.md) · [Usage](../usage.md) · [Optional Codex goal](goal.md) · [Development log](../records.md)

The default branch `main` carries the unreleased Linux candidate 0.1.0rc2. These instructions target 0.1.0rc3 on `dev/rc3-evidence-reliability`, a development candidate awaiting merge. Keep the exact commit ID with local results. The helper has passed synthetic checks on Linux. Native WSL remains unverified.

**One-command WSL check** · From the RC3 checkout in WSL Ubuntu, with Python 3.11+ and Git, run the following command. Add `--preview` first to see the scope without opening evidence.

~~~bash
python3 -I tools/wsl_trial.py --require-wsl
~~~

Expect `stillonpar-field-2`, `mode=synthetic`, `runtime=source`, four deliveries and a missing version fraction of 0.125. A missing Microsoft Linux kernel marker stops the run. On other Linux hosts omit `--require-wsl` for a Linux-only exercise. Neither the marker nor selecting local files establishes a real user trial. See section 3 for a clean installed check and [local measurements](../prepare.md) for selected copies and the aggregate return. Never submit paths, terminal logs, transcripts, tokens or project contents.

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

## 2. Clone the repository and select RC3

Use a new directory on the WSL filesystem. If `~/src/stillonpar-audit` exists, pick a different name in the clone and directory commands. Record the full commit ID and confirm the active branch is `dev/rc3-evidence-reliability` with a clean tree. If the candidate branch is unavailable, use a supplied RC3 checkout and confirm the revision before continuing.

```bash
mkdir -p "$HOME/src" &&
cd "$HOME/src" &&
git clone https://github.com/Firstmeridian/stillonpar.git stillonpar-audit &&
cd stillonpar-audit &&
git switch dev/rc3-evidence-reliability &&
git status --short --branch &&
git rev-parse HEAD
```

Prepare the build tools from the repository root. Upgrade pip to a version compatible with the interpreter. For example, `pip list` fails with pip 23.0.1 on Python 3.12. Cloning and installing dependencies can require network access. For a local wheel directory, add `--no-index --find-links /path/to/wheels` to the pip command.

```bash
python3 -m venv .venv &&
source .venv/bin/activate &&
python3 -m pip install --upgrade 'pip>=23' 'setuptools>=77' wheel
```

## 3. Verify a clean installation

```bash
python3 tools/verify.py
```

The verifier checks paired documentation and synthetic fixtures and installs a fresh wheel in a temporary environment. A separate control build adds a file to the source manifest. Both wheels must contain the bilingual Skill and exclude undeclared data. The verifier runs the CLI help commands and the standard-library `unittest` suite outside the checkout, including Python and JavaScript repositories. It also reproduces the [public studies](../../acceptance/holdout/README.md) from retained inputs. A final isolated audit reads a copy of the four-case input. These steps run offline.

Look for a zero exit status and the final message `Isolated audit matched all four cases.` The earlier message `4 synthetic cases matched. No product was tested.` covers only the fixture check. Record any failures or skips separately. See the [acceptance criteria](plan.md#t01).

### Check a particular installed build

Stay in the build environment. The block below exports the recorded commit, builds one wheel offline and installs it into a new environment without editable sources. Pending changes in the checkout are excluded. Keep the revision and wheel digest locally. The last line is the single command for repeating the installed WSL check.

```bash
umask 077
field="$(mktemp -d)" &&
mkdir "$field/source" &&
revision="$(git rev-parse HEAD)" &&
SOURCE_DATE_EPOCH="$(git show -s --format=%ct "$revision")" &&
export SOURCE_DATE_EPOCH &&
git archive "$revision" -o "$field/source.tar" &&
tar -xf "$field/source.tar" -C "$field/source" &&
python3 -m pip wheel --no-index --no-deps --no-build-isolation --no-cache-dir \
  --wheel-dir "$field" "$field/source" &&
sha256sum "$field"/stillonpar-*.whl &&
python3 -m venv --without-pip "$field/venv" &&
python3 -m pip --python "$field/venv" install --no-index --no-deps --no-cache-dir \
  "$field"/stillonpar-*.whl &&
"$field/venv/bin/python" -I "$field/source/tools/wsl_trial.py" --installed --require-wsl
```

Check `runtime=installed`, the product version, `wsl_detected=true` and the same synthetic counts. The helper checks Python files against local wheel metadata. If it fails, keep the first diagnostic and confirm the environment and artifact before retrying. The optional rehearsal below compares two ways of preparing identical synthetic inputs. Review its preview before using `--run`.

For a selected return, run `python3 -I tools/wsl_trial.py --check aggregate.json` locally. Compare the counts with [the D/N rules](../prepare.md). `validation=schema_only` includes arithmetic and necessary paired-verdict checks. A successful check does not attest to WSL or a person's measurements. Use the [rebuild recipe](../workflow.md) to compare artifact hashes.

```bash
"$field/venv/bin/python" -I "$field/source/tools/prepare_trial.py"
"$field/venv/bin/python" -I "$field/source/tools/prepare_trial.py" --run
```

For [selected files](../prepare.md), use the interpreter above or activate `source "$field/venv/bin/activate"` in a separate terminal with the same `field` value. Keep private inputs out of Codex and run the commands in WSL Bash yourself. Use `--preview` before reading approved copies. Review the aggregate locally before any authorized return.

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

Before editing an independently reproduced defect, preserve the failed input and arrange an appropriate branch for the current assignment. Rerun `python3 tools/verify.py` and inspect the diff, including new files. Run [upgrade checks](upgrade.md) in a trusted full clone. Keep raw outputs local.

If you use Codex CLI, start `codex` at the repository root and paste the [one-line goal](goal.md) in the interactive session. Use `codex resume` to return to that session and check its progress against the working tree. Keep one writer per checkout. The offline checks can also be run directly without a Codex account.
